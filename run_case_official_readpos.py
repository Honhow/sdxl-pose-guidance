"""Generate one official-pose depth read-position shard."""

import argparse
from contextlib import nullcontext
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from common import digest, read_json, write_json
from depth_readout import grid_targets
from geometry import PARENTS
from kp25dF_direct import D0Controller, advance_three, load_direct_teacher, observe_passes
from kp25d_readpos import ReadPositionLoss
from model import fixed_rgb_target, load_head, spatial_loss
from occluded_teacher import load_teacher
from official_depth_order import Target, update
from official_readpos import RECIPES, SceneBands
from run_case_kp25dF_guidance import ef_step, ef_target
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import evaluator, oracle_target, output_folder, package_client
from run_case_seq_depth import build_controller
from seq_depth import relative_depth


def weight_paths(root):
    return dict(official=Path(read_json(root / 'host.json')['paths']['spatial_head']),
                kp25d_v2=root / 'kp25d_v2_best.pt', scene=root / 'readout_sdxl_spatial_depth.pt')


def verify_weights(root, names):
    expected = read_json(root / 'weight_sha256.json')
    paths = {key: value for key, value in weight_paths(root).items() if key in names}
    actual = {key: digest(path) for key, path in paths.items()}
    if actual != {key: expected[key] for key in names}:
        raise ValueError('Official pose, kp25d v2 or scene checkpoint differs from its archive')
    return paths, actual


def load_inputs(root, case, input_dir, historical):
    black, source, mask = load_teacher(root / 'teachers' / case, input_dir)
    if (black['input_sha256'] != historical['input_sha256']
            or digest(input_dir / 'mask.png') != digest(root / 'cases' / case / 'inputs/mask.png')):
        raise ValueError('Black teacher input differs from archived SDXL conditions')
    return black, source, mask


def fixed_target(root, case, recipe, black, mask, historical, device):
    """Keep archived E1/Y1 targets and use the exact archived P/P* for Direct recipes."""
    inputs = root / 'cases' / case / 'inputs'
    original = root / 'targets' / case
    oc = root / 'teachers' / case / 'seed100'
    source_sha = black['input_sha256'] if recipe.teacher == 'oc' else historical['teacher']['source_sha256']
    identity = dict(teacher_source_sha256=source_sha)
    teacher, bands = None, None
    if recipe.direct:
        teacher = load_direct_teacher(root, case, recipe.teacher)
        if teacher.record['source_sha256'] != source_sha:
            raise ValueError('Direct teacher source hash differs from the case')
        target = teacher.target(device)
        pose_xy = teacher.P['openpose18_px']
        identity.update({key: teacher.record[key] for key in ('P_sha256', 'P_star_sha256', 'P_star_qtarget_sha256')})
    elif recipe.head == 'kp25d_v2':
        raster, points, hidden, target_sha, fixed = ef_target(root, case, recipe.teacher, black, historical)
        target = Target(0, fixed_rgb_target(raster).to(device), digest(raster), points, hidden,
                        np.asarray(fixed['relative_depth']), np.asarray(fixed['joints3d_m']))
        identity['fixed_depth_sha256'] = target_sha
    else:
        if recipe.teacher == 'oc':
            raster = oc / 'target_input.png'
            points, hidden, xyz = (np.asarray(black[key]) for key in ('points', 'hidden', 'joints3d_m'))
            pose_xy = black['openpose18_px']
            geometry = oc / 'teacher_input.npz'
        else:
            oracle, raster, arrays = oracle_target(original, inputs, historical)
            points, hidden, xyz = (arrays[key] for key in ('kp25d', 'hidden', 'joints3d_m'))
            pose_xy = arrays['openpose18_px']
            geometry = original / 'render_geometry.npz'
            provenance = dict(oracle_sha256=digest(original / 'teacher.json'), joints_sha256=oracle['target_sha256'],
                              geometry_sha256=digest(geometry))
            if provenance != read_json(geometry.with_suffix('.json')):
                raise ValueError('Original scene geometry differs from the archive')
        with np.load(geometry, allow_pickle=False) as arrays:
            qtarget = arrays['qtarget']
        target = Target(0, fixed_rgb_target(raster).to(device), digest(raster), points, hidden,
                        relative_depth(points[:, 2], np.flatnonzero(hidden)), xyz, qtarget)
        identity['fixed_geometry_sha256'] = digest(geometry)

    identity['fixed_target_sha256'] = target.pose_sha256
    if recipe.head == 'scene':
        archive = root / 'references' / recipe.control / case.replace('/', '_')
        with np.load(archive / 'scene_target.npz', allow_pickle=False) as mesh:
            grid = grid_targets(mesh['inverse_depth'], mesh['limb'], np.asarray(mask) > 127)
        target.scene = {key: torch.as_tensor(grid[key], device=device)
                        for key in ('body_depth', 'fit', 'limb_depth', 'support')}
        identity['fixed_depth_sha256'] = target.depth_sha256('official')
        keys = set(identity) if recipe.direct else set(identity) - {'teacher_source_sha256'}
        for seed in SEEDS:
            control = read_json(archive / 'runs' / f'{recipe.control}_seed{seed}' / 'complete.json')
            if any(control.get(key) != identity[key] for key in keys):
                raise ValueError(f'Archived {recipe.control} pose or scene geometry changed: {case}, seed {seed}')
        bones = read_json(oc / 'target_input.json')['masked_bones']
        bands = SceneBands(target.scene, mask, bones, np.asarray(pose_xy) / 1024)
    elif recipe.direct:
        identity['fixed_depth_sha256'] = target.depth_sha256('kp25d')
    return target, teacher, bands, identity


class SceneTarget(Target):
    def __init__(self, fixed, bands, sampling, observations):
        super().__init__(**vars(fixed))
        self.bands = bands
        self.sampling = sampling
        self.observations = observations

    def depth_objective(self, head, prediction):
        return self.bands.objective(prediction, self.readout, self.sampling, self.observations, self.step)


def bind_step(recipe, pipe, common, heads, target, source, mask, observations, identity, *,
              teacher=None, client=None, bands=None):
    official, hooks, spec, _, _, kp = heads
    is_scene = recipe.head == 'scene'
    if is_scene:
        evaluate = evaluator(pipe, common, heads, 'official')
        fixed = SceneTarget(target, bands, recipe.sampling, observations)
    else:
        controller, evaluate = build_controller(pipe, common, (official, hooks, spec, kp), target.pose,
                                                source, mask, observations)
        loss = ReadPositionLoss(target.points, target.hidden, mask, target.pose.device, recipe.sampling)
        fixed = SimpleNamespace(fixed=dict(relative_depth=target.relative_depth))
        # ef_step accepts legacy labels. F1p and E1p have the same update recipe with the
        # official pose head supplied here by build_controller.
        legacy = f'{"F1p" if recipe.direct else "E1"}kF_{recipe.teacher}'

    if recipe.direct:
        available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].to(target.pose) / 255
        pixelmask = torch.from_numpy(np.array(mask) > 127)[None, None].to(target.pose)
        d0 = D0Controller(pipe, official, hooks, spec, common, available, pixelmask, target.pose,
                          client, 'direct_nrdf', observations)
        d0.set_input_teacher(teacher.folder / 'P_star.npz', teacher.record,
                             rotation_indices=recipe.protocol()['direct']['rotation_indices'])

    def apply(origin, t, sigma, step):
        gradients, losses = [], []
        readings = None
        if is_scene:
            fixed.step = step

            def forward(value, *, depth):
                result = evaluate(value, t, depth=depth)
                if depth and value.requires_grad:
                    fixed.readout = result[1].detach()
                return result

            observed = observe_passes(forward, gradients, losses,
                                      lambda result: spatial_loss(result[1], target.pose)) if recipe.direct else forward
            moved, details, eps, pose, maps = update(origin, common['mask'][:1], step, recipe.scene_base,
                                                    observed, fixed, None)
            maps = maps[:2] if maps is not None else None

            def reevaluate(value):
                return forward(value, depth=False)[:2]
        else:
            def forward(value, timestep, scale, *, depth):
                nonlocal readings
                result = evaluate(value, timestep, scale, depth=depth)
                if depth and readings is None:
                    readings = loss.diagnostics(result[2], result[3], observations, step)
                    goal = np.asarray(target.relative_depth)
                    readings['relative_depth_error'] = {
                        key: (np.asarray(values) - goal).tolist() for key, values in readings['relative_depth'].items()}
                    distances = dict(zip(readings['joints'], readings['rgb_to_teacher_px']))
                    readings['rgb_bones'] = [[int(PARENTS[child]), child] for child in readings['hidden_children']]
                    readings['rgb_bone_to_teacher_px'] = [
                        None if distances[parent] is None or distances[child] is None
                        else (distances[parent] + distances[child]) / 2
                        for parent, child in readings['rgb_bones']]
                elif depth and recipe.sampling == 'R':
                    _, _, loss.r_grid = loss.positions(result[3])
                return result

            observed = observe_passes(forward, gradients, losses, lambda result: result[1]) if recipe.direct else forward
            moved, details, eps, pose, maps, _ = ef_step(legacy, origin, t, sigma, step, controller, observed,
                                                       fixed, loss, None, identity)
            if readings is not None:
                details['read_positions'] = readings

            def reevaluate(value):
                updated_eps, _, _, readout = evaluate(value, t, sigma, depth=False)
                hooks.clear()
                return updated_eps, readout

        hooks.clear()
        if not recipe.direct:
            return moved, details, eps, pose, maps
        return advance_three(moved, details, eps, pose, maps,
                             direct=lambda value, grads: d0.advance(value, t, sigma, teacher, grads),
                             reevaluate=reevaluate, gradients=gradients, losses=losses, teacher=teacher)

    return apply


def generate(root, case, label, work):
    from official_readpos_trajectory import run_trajectory
    from readout_kp25d_v2 import load_kp25d_v2_head

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = RECIPES[label]
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    host = read_json(root / 'host.json')
    inputs = root / 'cases' / case
    archive = root / 'references/T4o_off' / output.name
    historical = read_json(archive / 'protocol.json')
    old = {seed: read_json(archive / f'runs/T4o_off_seed{seed}/complete.json') for seed in SEEDS}
    black, source, mask = load_inputs(root, case, package / 'inputs', historical)
    weights, hashes = verify_weights(root, ('official', recipe.head))
    target, teacher, bands, identity = fixed_target(root, case, recipe, black, mask, historical, 'cuda')
    identity['head_sha256'] = hashes
    service = package_client(package, work, host) if recipe.direct else nullcontext()
    with service as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(inputs, historical)
        official, hooks, spec = load_head(weights['official'], pipe)
        scene, kp = None, None
        try:
            if recipe.head == 'scene':
                scene = load_head(weights['scene'], pipe, shared_hooks=hooks, depth=True)
            else:
                kp, _, _, _ = load_kp25d_v2_head(weights[recipe.head], pipe, shared_hooks=hooks,
                                                 spatial_path=weights['official'])
            heads = official, hooks, spec, scene, None, kp

            def setup(observations):
                return bind_step(recipe, pipe, common, heads, target, source, mask, observations, identity,
                                 teacher=teacher, client=client, bands=bands)

            records = [run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed], source, mask,
                                      old[seed], identity, setup) for seed in SEEDS]
        finally:
            if scene is not None and scene[1] is not hooks:
                scene[1].close()
            hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records)))


if __name__ == '__main__':
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('label', choices=RECIPES)
    args = parser.parse_args()
    root = args.root.resolve()
    work = output_folder(root, args.case) / 'workers' / args.label
    work.mkdir(parents=True, exist_ok=True)
    try:
        with (work / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            generate(root, args.case, args.label, work)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
