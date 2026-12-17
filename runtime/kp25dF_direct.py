"""Step-zero P/P* provenance and sequential or joint tracking updates."""

from dataclasses import dataclass
from pathlib import Path
import shutil

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from depth_direct import geometry_hash, gradient_diagnostics, joint_direction
from depth_readout import grid_targets
from engine import Controller
from geometry import fk, qangles, qmat
from hybrik_service import render_pose
from kp25d_oracle import SEEDS, bone_angles
from model import fixed_rgb_target, spatial_loss
from occluded_teacher import DIRECT_ROTATIONS, NRDF, load_teacher
from official_depth_order import RECIPES as ORDER_RECIPES, Target, array_hash
from plan import LINE_SCALES, LR
from seq_depth import RGB, canvas_depth, relative_depth
from seq_depth_1to1 import RECIPES as EF_RECIPES
from spatial_update import mask_rms, rms_candidate


DIRECT_VARIANTS = {
    'Y1D': ('Y1', 'official', 'sequential'),
    'F1kFD': ('F1kF', 'kp25d', 'sequential'),
    'Y1pD': ('Y1p', 'official', 'simultaneous'),
    'F1pkFD': ('F1pkF', 'kp25d', 'simultaneous'),
    'Y1jD': ('Y1', 'official', 'joint'),
    'F1kFjD': ('F1kF', 'kp25d', 'joint'),
}
DIRECT_RECIPES = {f'{base}_{kind}': (base, kind) for kind in ('or', 'oc') for base in DIRECT_VARIANTS}


def direct_base(label):
    variant, kind = DIRECT_RECIPES[label]
    return f'{DIRECT_VARIANTS[variant][0]}_{kind}'


def direct_head(label):
    return DIRECT_VARIANTS[DIRECT_RECIPES[label][0]][1]


def direct_mode(label):
    return DIRECT_VARIANTS[DIRECT_RECIPES[label][0]][2]


def direct_protocol(label):
    base = direct_base(label)
    _, kind = DIRECT_RECIPES[label]
    mode, head = direct_mode(label), direct_head(label)
    if mode == 'joint':
        return dict(rgb_depth=dict(update='joint', project=False, target='fixed', head=head, teacher=kind,
                                   steps=list(RGB.steps), step_size='1/s'),
                    target_pose=dict(rgb='P', depth='P', direct='P*'),
                    direct=dict(parent='ZD1n_joint', max_trials=0, rotation_indices=list(DIRECT_ROTATIONS),
                                projection=False, visible_gate=False), nrdf=NRDF)
    rgb_depth = (ORDER_RECIPES[base].protocol() if head == 'official'
                 else dict(EF_RECIPES['F1p' if mode == 'simultaneous' else 'F1'].protocol(), teacher=kind))
    return dict(rgb_depth=rgb_depth, target_pose=dict(rgb='P', depth='P', direct='P*'),
                direct=dict(parent='D0_t4a_direct', start_lr=LR, max_trials=LINE_SCALES,
                            rotation_indices=list(DIRECT_ROTATIONS), projection=False, visible_gate=False), nrdf=NRDF)


def archive_arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def archived_y1_scene(root, case, kind):
    label = f'Y1_{kind}'
    folder = root / 'references' / label / case.replace('/', '_')
    arrays = archive_arrays(folder / 'scene_target.npz')
    with Image.open(root / 'cases' / case / 'inputs/mask.png') as mask:
        grid = grid_targets(arrays['inverse_depth'], arrays['limb'], np.asarray(mask.convert('L')) > 127)
    scene = {key: torch.from_numpy(grid[key]) for key in ('body_depth', 'fit', 'limb_depth', 'support')}
    actual = geometry_hash(scene)
    for base in ('Y1', 'Y1p'):
        label = f'{base}_{kind}'
        runs = root / 'references' / label / case.replace('/', '_') / 'runs'
        if any(read_json(runs / f'{label}_seed{seed}/complete.json')['fixed_depth_sha256'] != actual for seed in SEEDS):
            raise ValueError(f'Archived {label} scene grid differs from the original run: {case}')
    return scene


def verify_r0(info):
    history = info['history']
    if (not info['teacher_requested'] or info['fixed_visible_shape'] or not 1 <= len(history) <= NRDF['steps']
            or info['teacher_iterations'] != len(history)
            or any(row['trials'][0]['eta'] != NRDF['eta'] for row in history)):
        raise ValueError('Expected the archived T4a r0 NRDF fit')


def prepare_direct_teacher(root, case, kind):
    inputs = root / 'cases' / case / 'inputs'
    folder = root / 'direct_teachers' / case / kind
    if (folder / 'complete.json').is_file():
        return load_direct_teacher(root, case, kind).record
    folder.mkdir(parents=True, exist_ok=True)
    raw_path, star_path, raster = (folder / name for name in ('P.npz', 'P_star.npz', 'P.png'))
    if kind == 'oc':
        archive = root / 'teachers' / case
        black, _, _ = load_teacher(archive, inputs)
        legacy_path = archive / 'seed100/teacher_input.npz'
        star = archive_arrays(legacy_path)
        verify_r0(black['fit'])
        q24 = star['q24']
        if not np.array_equal(q24[1:22], star['q0']):
            raise ValueError('Black-input P does not match the saved NRDF starting pose')
        raw_xyz = fk(star['rest'], qmat(q24)) + star['root']
        star_xyz = np.asarray(black['joints3d_m'])
        xy = star['uv0'] / 1024
        points = np.column_stack((xy, canvas_depth(raw_xyz, star['focal'][0])))
        hidden = np.asarray(black['hidden'])
        pose = star['openpose0']
        image = np.rint(render_pose(pose) * 255).astype(np.uint8)
        Image.fromarray(image).save(raster)
        raw = {key: star[key] for key in ('q24', 'beta', 'root', 'focal', 'principal')}
        raw.update(qtarget=star['q0'], uvtarget=star['uv0'])
        # Retain exactly the previously validated step-zero black-input artifact.
        shutil.copyfile(legacy_path, star_path)
        source_sha = black['input_sha256']
        ref_sha = black['npz_sha256']
        if digest(star_path) != ref_sha or array_hash(star['qtarget']) != black['qtarget_sha256']:
            raise ValueError('Black-input P* differs from the archived T4a teacher')
    else:
        from run_case_official_depth_order import oracle_target

        archive = root / 'targets' / case
        historical = read_json(root / 'references/T4o_off' / case.replace('/', '_') / 'protocol.json')
        oracle, raw_raster, arrays = oracle_target(archive, inputs, historical)
        geometry = archive / 'render_geometry.npz'
        provenance = dict(oracle_sha256=digest(archive / 'teacher.json'), joints_sha256=oracle['target_sha256'],
                          geometry_sha256=digest(geometry))
        if read_json(geometry.with_suffix('.json')) != provenance:
            raise ValueError('Original P mesh differs from the official-depth archive')
        raw = archive_arrays(geometry)
        seq_path = archive / 'seq_depth_teacher.json'
        seq = read_json(seq_path)
        verify_r0(seq['fit'])
        if (seq['free_rotations'] is not None or not seq['fit']['full_source_rgb_used']
                or seq['oracle_sha256'] != oracle['target_sha256'] or seq['source_image_sha256'] != oracle['source_sha256']
                or np.max(qangles(raw['qtarget'], seq['q0'])) > .001
                or not np.allclose(raw['uvtarget'], seq['uv0'], atol=.001, rtol=0)):
            raise ValueError('Original NRDF archive was fitted from a different HybrIK starting pose')
        star = dict(qtarget=np.asarray(seq['qtarget'], np.float32), uv0=raw['uvtarget'],
                    known_smpl_indices=np.empty(0, np.int64), known_anchors_px=np.empty((0, 2), np.float32))
        np.savez_compressed(star_path, **star)
        raw_xyz, star_xyz = arrays['joints3d_m'], np.asarray(seq['joints3d_m'])
        points, hidden, pose = (arrays[key] for key in ('kp25d', 'hidden', 'openpose18_px'))
        raster.write_bytes(raw_raster.read_bytes())
        source_sha = oracle['source_sha256']
        ref_sha = digest(seq_path)
    np.savez_compressed(raw_path, **raw, points=points, hidden=hidden, joints3d_m=raw_xyz, openpose18_px=pose)
    angles = bone_angles(raw_xyz, star_xyz, hidden)
    row = dict(case=case, teacher=kind, source_sha256=source_sha, P_sha256=digest(raw_path),
               P_rgb_sha256=digest(raster), P_star_sha256=digest(star_path), P_star_archive_sha256=ref_sha,
               P_star_qtarget_sha256=array_hash(star['qtarget']),
               hidden_bones=angles['hybrik_hidden_bones'], P_to_P_star_deg=angles['hybrik_hidden_to_oracle_deg'], nrdf=NRDF)
    write_json(folder / 'complete.json', row)
    return row


@dataclass
class DirectTeacher:
    folder: Path
    record: dict
    P: dict

    def target(self, device):
        raw = self.P
        points, hidden = raw['points'], raw['hidden']
        return Target(0, fixed_rgb_target(self.folder / 'P.png').to(device), self.record['P_rgb_sha256'],
                      points, hidden, relative_depth(points[:, 2], np.flatnonzero(hidden)), raw['joints3d_m'])


def load_direct_teacher(root, case, kind):
    folder = root / 'direct_teachers' / case / kind
    record = read_json(folder / 'complete.json')
    for path, key in (('P.npz', 'P_sha256'), ('P.png', 'P_rgb_sha256'), ('P_star.npz', 'P_star_sha256')):
        if digest(folder / path) != record[key]:
            raise ValueError(f'Changed Direct teacher artifact: {folder / path}')
    if kind == 'oc':
        black, _, _ = load_teacher(root / 'teachers' / case, root / 'cases' / case / 'inputs')
        if (record['source_sha256'] != black['input_sha256'] or record['P_star_sha256'] != black['npz_sha256']
                or record['P_star_qtarget_sha256'] != black['qtarget_sha256']):
            raise ValueError('Direct black-input teacher provenance differs from T4a')
    raw, star = (archive_arrays(folder / name) for name in ('P.npz', 'P_star.npz'))
    if (record['case'] != case or record['teacher'] != kind
            or not np.array_equal(raw['q24'][1:22], raw['qtarget'])
            or array_hash(star['qtarget']) != record['P_star_qtarget_sha256']):
        raise ValueError('Direct P or P* differs from its manifest')
    return DirectTeacher(folder, record, raw)


class D0Controller(Controller):
    def direct_tracking_options(self):
        return dict(rotation_indices=list(DIRECT_ROTATIONS), qtarget_sha256=self.input_qtarget_sha256)

    def direct_gradient(self, origin, t, sigma, target_path, check=False, keep=False):
        result = super().direct_gradient(origin, t, sigma, target_path, check, keep,
                                         select_target=lambda _: (target_path, self.direct_tracking_options()))
        self.tracking_gradient = result[0]
        return result

    def checked_target(self, origin, teacher):
        from resource_guard import check

        if origin.is_cuda:
            check()
        geometry, _, path = self.input_teacher
        if digest(path) != teacher.record['P_star_sha256']:
            raise ValueError('Direct P* changed during the trajectory')
        return geometry, path

    def advance(self, origin, t, sigma, teacher, gradients):
        geometry, path = self.checked_target(origin, teacher)
        moved, info = self._direct_once(origin, t, sigma, geometry, path, False, False)
        if info['rgb_gradient']['qtarget_sha256'] != teacher.record['P_star_qtarget_sha256']:
            raise ValueError('HybrIK tracked a different Direct P*')
        _, diagnostics = gradient_diagnostics((*gradients, self.tracking_gradient), self.common['mask'][:1])
        del self.tracking_gradient
        before = info['rgb_gradient']
        if 'lambda_t' in before:
            diagnostics['direct_lambda_t'] = before['lambda_t']
        if 'd_rms' in before:
            after = info['trials'][-1] if info['accepted'] else before
            diagnostics.update(direct_q_before=before['L_q'], direct_q_after=after['L_q'],
                               direct_d_before=before['d'], direct_d_after=after['d'],
                               direct_q_rms=before['q_rms'], direct_d_rms=before['d_rms'],
                               direct_q_d_cosine=before['cosine'])
        return moved, dict(diagnostics, direct_before=info['before'], direct_after=info['after'],
                           direct_accepted=bool(info['accepted']), direct_step_size=info['lr'],
                           direct_backtracks=len(info['trials']) - int(info['accepted']), direct_trials=info['trials'],
                           direct_target_q_sha256=self.input_qtarget_sha256)


def observe_passes(evaluate, gradients, losses, pose_loss):
    def observe(value, *args, **kwargs):
        result = evaluate(value, *args, **kwargs)
        if value.requires_grad:
            value.register_hook(lambda grad: gradients.append(grad.detach()))
            losses.append(float(pose_loss(result).detach()))
        return result

    return observe


def advance_three(moved, details, eps, pose, depth, *, direct, reevaluate, gradients, losses, teacher):
    if depth is None:
        return moved, details, eps, pose, depth
    if len(losses) == 2:
        details['rgb_after_rgb_only'] = losses[1]
    details.update(pose_target_P_sha256=teacher.record['P_sha256'],
                   depth_target_P_sha256=teacher.record['P_sha256'])
    if direct is not None:
        moved, direct_info = direct(moved, gradients)
        details.update(direct_info)
        if direct_info['direct_accepted']:
            eps, pose = reevaluate(moved)
    return moved, details, eps, pose, depth


def joint_candidate(origin, gradients, mask, step):
    direction, diagnostics = joint_direction(gradients, mask)
    moved, scale = rms_candidate(origin, direction, mask, RGB.step_size(step))
    return moved, dict(diagnostics, joint_gradient_mask_rms=float(scale),
                       joint_update_mask_rms=float(mask_rms(moved - origin, mask)), joint_applied=bool(scale > 0))


def joint_step(origin, t, sigma, step, evaluate, fixed, head, kind, teacher, identity, controller):
    from engine import differentiable_rgb

    if step not in RGB.steps:
        eps, pose, _ = evaluate(origin, t, depth=False)
        return origin, dict(depth_active=False), eps, pose, None

    _, path = controller.checked_target(origin, teacher)
    mask = controller.common['mask'][:1]
    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
        value = origin.detach().clone().requires_grad_(True)
        _, pose, maps = evaluate(value, t, depth=True)
        pose_before = spatial_loss(pose, fixed.pose)
        objective, details = fixed.depth_objective(head, maps.detach())
        depth_before = objective(maps)
        pose_gradient, = torch.autograd.grad(pose_before, value, retain_graph=True)
        depth_gradient, = torch.autograd.grad(depth_before, value)
        before_maps = maps.detach()
    before_rgb, before_depth = float(pose_before.detach()), float(depth_before.detach())
    del pose_before, depth_before, pose, maps, value
    direct_gradient, before, _ = controller.direct_gradient(origin, t, sigma, path)
    del controller.tracking_gradient
    moved, diagnostics = joint_candidate(origin, (pose_gradient, depth_gradient, direct_gradient), mask, step)
    with torch.no_grad():
        eps, pose, maps = evaluate(moved, t, depth=True)
        picture = differentiable_rgb(controller.pipe, moved - sigma * eps, controller.available, controller.pixelmask)
        _, after, _ = controller.client.call('track', picture, target=str(path), backward=False, adapter=False,
                                             **controller.direct_tracking_options())
        pose_after = float(spatial_loss(pose, fixed.pose))
        depth_after = float(objective(maps))
    if any(row['qtarget_sha256'] != teacher.record['P_star_qtarget_sha256'] for row in (before, after)):
        raise ValueError('Joint Direct tracking used a different P*')
    lr = RGB.step_size(step)
    details.update(diagnostics, depth_active=True, joint_step_size=lr, spatial_step_size=lr, depth_step_size=lr,
                   spatial_before=before_rgb, spatial_after=pose_after, depth_before=before_depth, depth_after=depth_after,
                   direct_before=before['loss'], direct_after=after['loss'], direct_accepted=None, direct_step_size=None,
                   direct_backtracks=0, direct_trials=[], depth_projected=False, projected_fraction=0.,
                   gradient_mask_rms=diagnostics['pose_gradient_mask_rms'], direct_gradient_state='pre_update',
                   pose_target_source=kind, depth_target_source=kind, pose_target_step=0, depth_target_step=0,
                   pose_target_sha256=identity['fixed_target_sha256'], depth_target_sha256=identity['fixed_depth_sha256'],
                   pose_target_P_sha256=teacher.record['P_sha256'], depth_target_P_sha256=teacher.record['P_sha256'],
                   direct_target_q_sha256=teacher.record['P_star_qtarget_sha256'])
    return moved, details, eps, pose, (before_maps, maps)
