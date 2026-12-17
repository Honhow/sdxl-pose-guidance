"""Official Y1pR with sequential or joint BD mask guidance."""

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

from body_depth import BoneBands, MAP_STEPS, band_metrics, interpolate_depth, load_body_head
from common import read_json, write_json
from kp25dF_direct import D0Controller
from moving_teacher import RECIPES as MOVING
from moving_teacher_steps import MovingSceneBands
from model import forward, load_head, spatial_loss
from official_readpos import RECIPES as OFFICIAL, SceneBands
from readout_kp25d_v2 import captured_features
from run_case_bd_sequential import band_objective
from run_case_body_depth import save_maps
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import output_folder, package_client
from run_case_official_readpos import fixed_target, load_inputs, verify_weights
from seq_depth import RGB, project_depth
from spatial_update import mask_rms, rms_candidate


@dataclass(frozen=True)
class Recipe:
    teacher: str
    joint_mask: bool
    direct: bool
    moving: bool = False

    @property
    def base(self):
        return OFFICIAL[f'Y1pRD_{self.teacher}']

    def protocol(self):
        base = self.base.protocol()
        steps = ['rgb+depth+mask'] if self.joint_mask else ['rgb+depth', 'mask']
        if self.direct:
            steps.append('direct')
        else:
            base['direct'] = None
            base['target_pose'].pop('direct')
        if self.moving:
            base['moving_teacher'] = M1B.protocol()
            base['target_pose'] = dict(rgb='P then q', depth='P then q', mask='P then q', direct='projection of theta')
            base['rgb_depth']['target'] = 'P then q'
        return dict(base, substeps=steps, mask_head='BD', mask_loss='softplus(-logit)',
                    support='shared official R segments before update', normalization='independent masked RMS')


# The two Direct labels differ only by case. Preserve both on Windows downloads.
def storage_label(label):
    # Idempotent: the launcher already passes storage labels (12-12 fix: was doubled to Y1pRMD_joint_joint_*).
    if 'Y1pRMD_joint_' in label:
        return label
    return label.replace('Y1pRMD_', 'Y1pRMD_joint_')


def display_label(label):
    return label.replace('Y1pRMD_joint_', 'Y1pRMD_')


RECIPES = {storage_label(f'{name}_{kind}'): Recipe(kind, name == 'Y1pRMD', name.endswith('D'))
           for kind in ('or', 'oc') for name in ('Y1pRm', 'Y1pRmD', 'Y1pRMD')}


M1B = MOVING['Y1pRD_m1b_oc']
for name in ('Y1pRmD', 'Y1pRMD'):
    RECIPES[storage_label(f'{name}_m1b_oc')] = Recipe('oc', name == 'Y1pRMD', True, moving=True)


def weights(root):
    return verify_weights(root, ('official', 'scene'))


class SharedBands(SceneBands):
    """Reuse the scene transport decision, then rasterize the BD strip at its native width."""

    def transport(self, detected):
        support, depth, fallback = super().transport(detected)
        body = self.body
        counts = np.zeros(body.grid**2, dtype=np.int64)
        totals = np.zeros_like(counts, dtype=float)
        for i, failed in enumerate(fallback):
            cells, t = body.raster(self.reference[i] if failed else detected[i])
            counts += np.bincount(cells, minlength=len(counts))
            totals += np.bincount(cells, weights=interpolate_depth(t, body.depths[i]), minlength=len(counts))
        shape = (body.grid, body.grid)
        self.strip = (torch.as_tensor(counts.reshape(shape) > 0, device=depth.device),
                      depth.new_tensor((totals / counts.clip(min=1)).reshape(shape)))
        return support, depth, fallback


def targets(root, case, recipe, black, historical, mask, device):
    fixed, teacher, scene, identity = fixed_target(root, case, recipe.base, black, mask, historical, device)
    identity.update(teacher_input_sha256=identity['teacher_source_sha256'], black_input_sha256=black['input_sha256'])
    ref = f'Y1pRD_{recipe.teacher}'
    archive = root / 'references' / ref / case.replace('/', '_')
    for seed in SEEDS:
        saved = read_json(archive / f'runs/{ref}_seed{seed}/complete.json')
        for key in ('teacher_source_sha256', 'P_sha256', 'P_star_sha256', 'P_star_qtarget_sha256',
                    'fixed_target_sha256', 'fixed_depth_sha256'):
            if saved[key] != identity[key]:
                raise ValueError(f'Changed {ref} target: {key}')
    if recipe.moving:
        identity['teacher_free_rotations'] = black['moving_free_rotations']
    xy = teacher.P['openpose18_px']
    bands = SharedBands(fixed.scene, mask, scene.bones, np.asarray(xy) / 1024)
    bands.body = BoneBands(mask, scene.bones, xy, teacher.P['joints3d_m'])
    return fixed, teacher, bands, identity


def guidance(recipe, origin, mask, step, evaluate, target, bands, observations, *, mask_weight=1.):
    lr = RGB.step_size(step)
    stats = {}

    def record(name, start, end, loss, after, gradient, scale):
        stats[name] = dict(loss_before=float(loss.detach()), loss_after=float(after.detach()),
                           gradient_mask_rms=float(mask_rms(gradient.double() * mask, mask)),
                           projected_gradient_mask_rms=float(scale), update_mask_rms=float(mask_rms(end - start, mask)))

    def projected_step(start, direction):
        scale = mask_rms(direction, mask)
        unit = (direction / torch.where(scale > 0, scale, 1.)).to(origin.dtype)
        return torch.where(mask.bool(), start - lr * unit, origin), scale

    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
        value = origin.detach().clone().requires_grad_(True)
        _, pose, scene, before = evaluate(value)
        rgb_loss = spatial_loss(pose, target.pose)
        rgb, = torch.autograd.grad(rgb_loss, value, retain_graph=True)
        rgb_only, rgb_scale = rms_candidate(origin, rgb, mask, lr)
        objective, info = bands.objective(scene.detach(), pose.detach(), 'R', observations, step)
        support, goal = bands.strip
        depth_loss = objective(scene)
        depth, = torch.autograd.grad(depth_loss, value, retain_graph=recipe.joint_mask)
        direction, projection = project_depth(depth, rgb, mask, True)
        joint, depth_scale = projected_step(rgb_only, direction)
        if recipe.joint_mask:
            mask_start, maps = joint, before
        else:
            mask_start = joint
            value = joint.detach().clone().requires_grad_(True)
            _, pose, scene, maps = evaluate(value)
        mask_loss = band_objective(maps, support, goal, 1)
        body, = torch.autograd.grad(mask_loss, value)
        corrected, vs_rgb = project_depth(body, rgb, mask, recipe.joint_mask)
        _, raw = project_depth(body, depth, mask, False)
        corrected, vs_depth = project_depth(corrected, direction, mask, recipe.joint_mask)
        if recipe.joint_mask:
            moved, body_scale = projected_step(joint, corrected)
        else:
            moved, body_scale = rms_candidate(joint, body, mask, lr)

        if mask_weight == 0.:
            moved = joint
        elif mask_weight != 1.:
            moved = joint + mask_weight * (moved - joint)

    if not torch.isfinite(moved).all():
        raise ValueError('Nonfinite Y1 mask update')
    with torch.no_grad():
        eps, final_pose, final_scene, spatial = evaluate(moved)
        if recipe.joint_mask:
            pose, scene, maps = final_pose, final_scene, spatial
        record('rgb', origin, rgb_only, rgb_loss, spatial_loss(pose, target.pose), rgb, rgb_scale)
        record('depth', rgb_only, joint, depth_loss, objective(scene), depth, depth_scale)
        record('mask', mask_start, moved, mask_loss, band_objective(spatial, support, goal, 1), body, body_scale)
        positions = info['read_positions']
        band = dict(band_pixels=int(support.sum()), rgb_fallback_fraction=positions['rgb_fallback_fraction'],
                    before=band_metrics(before, support, goal), after_joint=band_metrics(maps, support, goal))
        if not recipe.joint_mask:
            band['after_mask'] = band_metrics(spatial, support, goal)
        info.update(projection, depth_active=True, mask_active=True, substeps=stats, substep_size=lr,
                    body_band=band, rgb_mask_cosine=vs_rgb['rgb_depth_cosine'],
                    depth_mask_cosine=raw['rgb_depth_cosine'],
                    rgb_mask_projected_fraction=vs_rgb['projected_fraction'],
                    depth_mask_projected_fraction=vs_depth['projected_fraction'],
                    pcgrad_triggered=any(item['projected_fraction'] > 0 for item in (projection, vs_rgb, vs_depth)),
                    joint_update_mask_rms=float(mask_rms((moved if recipe.joint_mask else joint) - origin, mask)))
    return moved, info, eps, final_pose, [rgb, depth], (before.detach(), spatial, support, goal)


def evaluator(pipe, common, heads, timestep, active):
    rgb, hooks, spec, scene, bd = heads
    extra = {key: common[key] for key in ('text_embeds', 'time_ids')}

    def evaluate(value):
        body = []

        def capture():
            body.append(bd(*captured_features(pipe, hooks, timestep)))

        result = forward(pipe, value, timestep, common['mask'], common['masked_image_latent'],
                         common['context'], extra, hooks, rgb, use_emb=spec['use_emb'],
                         depth=scene if active else None, feature_sink=capture if active and bd is not None else None)
        hooks.clear()
        return (*result, *body)

    return evaluate


class MovingSharedBands(SharedBands, MovingSceneBands):
    def __init__(self, scene, mask, bones, xy):
        super().__init__(scene, mask, bones, xy)
        self.xy = xy

    def objective(self, prediction, readout, sampling, dest, step):
        objective, info = super().objective(prediction, readout, sampling, dest, step)
        if info['read_positions'].get('empty_support'):
            # No depth transport in this case. Still locate the mask from the current teacher.
            from official_readpos import read_segments
            found = read_segments(readout, self.missing, self.bones, self.reference)
            _, _, fallback = self.transport(found)
            info['read_positions']['rgb_fallback_fraction'] = sum(fallback) / len(fallback)
        return objective, info


def bind_moving(recipe, pipe, common, heads, target, bands, source, mask, observations, teacher,
                client, anchors, bones, free, *, mask_weight=1.):
    from types import FunctionType
    import moving_teacher_steps as moving

    rgb, hooks, spec, scene, _ = heads
    evaluate = None

    def spatial(origin, hole, step, _base, gradients, current, _preview):
        shared = current.bands
        if current.source_step:
            # updated_target builds its scene bands from openposetarget, not stitched RGB.
            shared.body = BoneBands(mask, bones, shared.xy * 1024, current.joints3d)
        moved, info, eps, pose, pair, maps = guidance(
            recipe, origin, hole, step, evaluate, current, shared, observations, mask_weight=mask_weight)
        gradients.extend(pair)
        info.update(pose_target_step=current.source_step, depth_target_step=current.source_step,
                    pose_target_sha256=current.pose_sha256, depth_target_sha256=current.depth_sha256('official'))
        # The scene driver retains two map entries for downstream diagnostics.
        before, spatial_maps, support, goal = maps
        return moved, info, eps, pose, ((before, spatial_maps), (support, goal))

    # Bind only the spatial callbacks in a per-trajectory namespace. The original
    # driver owns Direct, both reads, projection, snapshots and target refresh.
    # guidance already computes the two gradients that observe_passes would collect.
    scope = dict(vars(moving), MovingSceneBands=MovingSharedBands)
    scope['updated_target'] = FunctionType(moving.updated_target.__code__, scope)
    scope.update(update=spatial, observe_passes=lambda forward, gradients, *_: gradients)
    bind = FunctionType(moving.bind_step.__code__, scope)
    driver = bind(M1B, pipe, common, (rgb, hooks, spec, scene, None, None), target, source, mask,
                  observations, {}, teacher=teacher, client=client, bands=bands, anchors=anchors,
                  bones=bones, free=free)

    def apply(origin, timestep, sigma, step):
        nonlocal evaluate
        evaluate = evaluator(pipe, common, heads, timestep, True)
        moved, info, eps, pose, maps = driver(origin, timestep, sigma, step)
        if maps is not None:
            (before, spatial_maps), (support, goal) = maps
            after = evaluate(moved)[3] if info['direct_accepted'] else spatial_maps
            info['body_band']['after'] = band_metrics(after, support, goal)
            if step in MAP_STEPS:
                info['body_band']['files_sha256'] = save_maps(
                    observations, step, before, spatial_maps, after, support, goal)
        else:
            info['mask_active'] = False
        return moved, info, eps, pose

    return apply


def bind_step(recipe, pipe, common, heads, target, bands, source, mask, observations, teacher, client):
    rgb, hooks, spec, _, _ = heads
    d0 = None
    if recipe.direct:
        available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].to(target.pose) / 255
        pixelmask = torch.from_numpy(np.array(mask) > 127)[None, None].to(target.pose)
        d0 = D0Controller(pipe, rgb, hooks, spec, common, available, pixelmask,
                          target.pose, client, 'direct_nrdf', observations)
        d0.set_input_teacher(teacher.folder / 'P_star.npz', teacher.record,
                             rotation_indices=recipe.protocol()['direct']['rotation_indices'])

    def apply(origin, timestep, sigma, step):
        active = step in RGB.steps

        evaluate = evaluator(pipe, common, heads, timestep, active)

        if not active:
            eps, pose = evaluate(origin)
            return origin, dict(depth_active=False, mask_active=False), eps, pose

        moved, details, eps, pose, gradients, maps = guidance(
            recipe, origin, common['mask'][:1], step, evaluate, target, bands, observations)
        before, spatial, support, goal = maps
        after = spatial
        if d0 is not None:
            moved, direct_info = d0.advance(moved, timestep, sigma, teacher, gradients)
            details.update({key: value for key, value in direct_info.items() if key.startswith('direct_')})
            if direct_info['direct_accepted']:
                eps, pose, _, after = evaluate(moved)
        details['body_band']['after'] = band_metrics(after, support, goal)
        if step in MAP_STEPS:
            details['body_band']['files_sha256'] = save_maps(observations, step, before, spatial, after, support, goal)
        hooks.clear()
        return moved, details, eps, pose

    return apply


def generate(root, case, label, work):
    from y1_mask_trajectory import run_trajectory

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = RECIPES[label]
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / ('moving_package' if recipe.moving else 'package')
    inputs = root / 'cases' / case
    host = read_json(root / 'host.json')
    archive = root / 'references/T4o_off' / output.name
    historical = read_json(archive / 'protocol.json')
    black, source, mask = load_inputs(root, case, package / 'inputs', historical)
    if recipe.moving:
        from run_case_moving_teacher import input_pins, verify_inputs
        from t4_geometry import pixels
        verify_inputs(package, input_pins(root, case, historical))
        anchors = pixels(read_json(package / 'inputs/visible_pose.json')['points'])
        bones = read_json(root / 'teachers' / case / 'seed100/target_input.json')['masked_bones']
    paths, hashes = weights(root)
    target, teacher, bands, identity = targets(root, case, recipe, black, historical, mask, 'cuda')
    with (package_client(package, work, host) if recipe.direct else nullcontext()) as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(inputs, historical)
        official, hooks, spec = load_head(paths['official'], pipe)
        try:
            bd, sha = load_body_head(root, pipe, hooks, paths['official'])
            identity['head_sha256'] = dict(hashes, BD=sha)
            scene = load_head(paths['scene'], pipe, shared_hooks=hooks, depth=True)
            heads = official, hooks, spec, scene, bd

            def setup(observations):
                if recipe.moving:
                    return bind_moving(recipe, pipe, common, heads, target, bands, source, mask, observations,
                                       teacher, client, anchors, bones, black['moving_free_rotations'])
                return bind_step(recipe, pipe, common, heads, target, bands, source, mask, observations,
                                 teacher, client)

            records = [run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed], source, mask,
                                      read_json(archive / f'runs/T4o_off_seed{seed}/complete.json'), identity, setup)
                       for seed in SEEDS]
        finally:
            hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records)))


def main():
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('label', type=storage_label, choices=RECIPES)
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


if __name__ == '__main__':
    main()
