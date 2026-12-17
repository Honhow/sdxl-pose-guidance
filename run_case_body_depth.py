"""Run one two-seed body-depth guidance shard with the archived F1 update."""

import argparse
from contextlib import nullcontext
from dataclasses import dataclass
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT / 'runtime'))

import numpy as np
import torch

from body_depth import BoneBands, MAP_STEPS, band_losses, band_metrics, depth_image, load_body_head, probability_image
from common import digest, read_json, write_json
from kp25dF_direct import D0Controller, advance_three, direct_protocol, load_direct_teacher, observe_passes
from model import fixed_rgb_target, load_head
from occluded_teacher import load_teacher
from readout_nocontext import load_head as load_s25bf
from run_case_kp25dF_guidance import ef_target
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import output_folder, package_client
from run_case_seq_depth import build_controller
from seq_depth import RGB, guided_update
from seq_depth_1to1 import RECIPES as F1_RECIPES, rgb_readout


@dataclass(frozen=True)
class Recipe:
    teacher: str
    depth: bool
    mask: bool
    direct: bool

    def protocol(self):
        base = F1_RECIPES['F1p' if self.direct else 'F1'].protocol()
        return dict(base, teacher=self.teacher, steps=list(RGB.steps), step_size='1/s',
                    rgb_target=('P' if self.direct or self.teacher == 'or' else 'archived F1_oc NRDF P*'),
                    bd_target='P', body_depth=self.depth, body_mask=self.mask, sampling='R',
                    direct=direct_protocol(f'F1pkFD_{self.teacher}')['direct'] if self.direct else None)


RECIPES = {f'{name}_{teacher}': Recipe(teacher, depth, mask, direct)
           for teacher in ('or', 'oc')
           for name, depth, mask, direct in (('BDd', True, False, False), ('BDm', False, True, False),
                                             ('BDdm', True, True, False), ('BDdmD', True, True, True))}


def weights(root):
    expect = read_json(root / 'weight_sha256.json')
    paths = dict(official=Path(read_json(root / 'host.json')['paths']['spatial_head']),
                 S25bF=root / 'S25bF/best.pt', kp25d_v2=root / 'kp25d_v2_best.pt')
    hashes = {key: digest(path) for key, path in paths.items()}
    if any(value != expect[key] for key, value in hashes.items()):
        raise ValueError('Archived Spatial, S25bF or kp25d v2 checkpoint changed')
    return paths, hashes


def fixed_targets(root, case, recipe, black, historical, mask, device):
    teacher = load_direct_teacher(root, case, recipe.teacher)
    expected = black['input_sha256'] if recipe.teacher == 'oc' else historical['teacher']['source_sha256']
    if teacher.record['source_sha256'] != expected:
        raise ValueError('P was recovered from a different image')
    raster = teacher.folder / 'P.png'
    if not recipe.direct:
        raster, _, _, _, _ = ef_target(root, case, recipe.teacher, black, historical)
    oc = root / 'teachers' / case / 'seed100/target_input.json'
    bones = read_json(oc)['masked_bones']
    bands = BoneBands(mask, bones, teacher.P['openpose18_px'], teacher.P['joints3d_m'])
    identity = dict(teacher_input_sha256=expected, black_input_sha256=black['input_sha256'],
                    fixed_target_sha256=digest(raster), P_sha256=teacher.record['P_sha256'])
    if recipe.direct:
        identity.update({key: teacher.record[key] for key in ('P_star_sha256', 'P_star_qtarget_sha256')})
    return fixed_rgb_target(raster).to(device), teacher, bands, identity


def save_maps(observations, step, before, spatial, after, support, goal):
    folder = observations / 'body_maps'
    folder.mkdir(exist_ok=True)
    path = folder / f'step_{step:03d}.npz'
    arrays = {key: value.detach().cpu().numpy() for key, value in
              dict(before=before[0], after_spatial=spatial[0], after=after[0], support=support, target=goal).items()}
    np.savez_compressed(path, **arrays)
    hashes = {path.name: digest(path)}
    for label, maps in (('before', before), ('after', after)):
        depth_path = folder / f'step_{step:03d}_{label}_depth.png'
        mask_path = folder / f'step_{step:03d}_{label}_mask.png'
        depth_image(maps[0, 0].cpu().numpy()).save(depth_path)
        probability_image(maps[0, 1].sigmoid().cpu().numpy()).save(mask_path)
        hashes.update({file.name: digest(file) for file in (depth_path, mask_path)})
    return hashes


def bind_step(recipe, pipe, common, heads, target, bands, source, mask, observations, teacher, client):
    rgb, hooks, spec, _ = heads
    controller, evaluate = build_controller(pipe, common, heads, target, source, mask, observations)
    protocol = recipe.protocol()
    if recipe.direct:
        d0 = D0Controller(pipe, rgb, hooks, spec, common, controller.available, controller.pixelmask,
                          target, client, 'direct_nrdf', observations)
        d0.set_input_teacher(teacher.folder / 'P_star.npz', teacher.record,
                             rotation_indices=protocol['direct']['rotation_indices'])

    def apply(origin, timestep, sigma, step):
        if step not in RGB.steps:
            eps, _, _, pose = evaluate(origin, timestep, sigma, depth=False)
            return origin, dict(depth_active=False), eps, pose
        gradients, losses, maps = [], [], []
        readings = {}

        def capture(value, *, depth):
            result = evaluate(value, timestep, sigma, depth=depth)
            if depth:
                maps.append(result[2].detach())
                if len(maps) == 1:
                    support, goal, info = bands.support(result[3])
                    readings.update(info, support=support, goal=goal)
            return result

        def objective(_value, _eps):
            support, goal = readings['support'], readings['goal']

            def loss(value):
                depth, mask_bce = band_losses(value, support, goal)
                return int(recipe.depth) * depth + int(recipe.mask) * mask_bce

            return loss, {}

        observed = observe_passes(capture, gradients, losses, lambda result: result[1]) if recipe.direct else capture
        lr = RGB.step_size(step)
        moved, details, (eps, pose) = guided_update(origin, common['mask'][:1], lr, lr,
                                                   protocol, observed, objective)
        before, spatial = maps
        after = spatial
        if recipe.direct:
            def reevaluate(value):
                nonlocal after
                updated, _, after, readout = evaluate(value, timestep, sigma, depth=True)
                return updated, readout

            moved, details, eps, pose, _ = advance_three(
                moved, details, eps, pose, maps,
                direct=lambda value, grads: d0.advance(value, timestep, sigma, teacher, grads),
                reevaluate=reevaluate, gradients=gradients, losses=losses, teacher=teacher)
        support, goal = readings.pop('support'), readings.pop('goal')
        details['body_band'] = dict(readings, before=band_metrics(before, support, goal),
                                    after_spatial=band_metrics(spatial, support, goal),
                                    after=band_metrics(after, support, goal))
        if step in MAP_STEPS:
            details['body_band']['files_sha256'] = save_maps(observations, step, before, spatial, after, support, goal)
        hooks.clear()
        return moved, details, eps, pose

    return apply


def generate(root, case, label, work):
    from body_depth_trajectory import run_trajectory

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = RECIPES[label]
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    inputs = root / 'cases' / case
    host = read_json(root / 'host.json')
    archive = root / 'references/T4o_off' / output.name
    historical = read_json(archive / 'protocol.json')
    black, source, mask = load_teacher(root / 'teachers' / case, package / 'inputs')
    if (black['input_sha256'] != historical['input_sha256']
            or digest(package / 'inputs/mask.png') != digest(inputs / 'inputs/mask.png')):
        raise ValueError('Black input or mask differs from the frozen conditions')
    paths, hashes = weights(root)
    target, teacher, bands, identity = fixed_targets(root, case, recipe, black, historical, mask, 'cuda')
    service = package_client(package, work, host) if recipe.direct else nullcontext()
    with service as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(inputs, historical)
        _, hooks, spec = load_head(paths['official'], pipe)
        try:
            bd, sha = load_body_head(root, pipe, hooks, paths['official'])
            identity['head_sha256'] = dict(hashes, BD=sha)
            learned = load_s25bf(paths['S25bF'], 'S25bF', pipe, hooks, paths['official'],
                                 read_json(root / 'depth_config.json'))
            heads = rgb_readout(learned, 'S25bF'), hooks, spec, bd

            def setup(observations):
                return bind_step(recipe, pipe, common, heads, target, bands, source, mask, observations,
                                 teacher, client)

            records = [run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed], source, mask,
                                      read_json(archive / f'runs/T4o_off_seed{seed}/complete.json'), identity, setup)
                       for seed in SEEDS]
        finally:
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
