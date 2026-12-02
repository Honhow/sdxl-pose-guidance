"""CPU acceptance for transforms, teacher anchoring, fixed targets, and the Direct gate."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import sys
import tempfile

os.environ['CUDA_VISIBLE_DEVICES'] = ''

import numpy as np
import torch
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / 'project').is_dir() else HERE.parent
sys.path[:0] = [str(ROOT / 'project/runtime'), str(ROOT / 'project')]

from engine import Controller
from hybrik_service import Service
from plan import VISIBLE_SLACK_PX
from run_case import (DEFAULT_ROBUST_GROUPS, ROBUST_HYBRIK_GROUPS, T4_GROUPS, assert_nrdf_guidance, configure_robust_hybrik,
                      robust_group_protocol, sha, stage_robust_targets)
from t4_geometry import (ROBUST_TRANSFORMS, OPENPOSE_FLIP, image_affine, read_consensus,
                         mirror_smpl_local_rotations, restore_camera_pose, restore_points,
                         robust_reading, robust_teacher_recipes, transform_image)
from torch_geometry import fk, project, qmat


def test_transforms():
    width, height = 47, 33
    photo = np.zeros((height, width, 3), np.uint8)
    photo[9, 13] = [43, 65, 87]
    photo[22, 31] = [89, 21, 42]
    points = np.random.default_rng(120).uniform([0, 0], [width - 1, height - 1], (18, 2))
    sides = [0, 1, 5, 6, 7, 2, 3, 4, 11, 12, 13, 8, 9, 10, 15, 14, 17, 16]
    assert list(OPENPOSE_FLIP) == sides
    root = np.array([.4, -.2, 4.])
    focal = np.array([22., 31.])
    principal = np.array([23., 16.])
    xyz = np.array([[.2, .8, .3], [-.7, .4, -.4]])
    joints = np.stack([np.eye(3)] * 24)
    joints[18] = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    mirror = np.diag([-1., 1., 1.])
    for turns, flip in ROBUST_TRANSFORMS:
        axes, offset = image_affine(width, height, turns, flip)
        transformed, bbox = transform_image(photo, [13, 9, 31, 22], turns, flip)
        corner_a = np.argwhere(transformed[..., 0] == 43)[0][::-1]
        corner_b = np.argwhere(transformed[..., 0] == 89)[0][::-1]
        np.testing.assert_array_equal(corner_a, np.array([13, 9]) @ axes.T + offset)
        np.testing.assert_array_equal(bbox, np.r_[np.minimum(corner_a, corner_b), np.maximum(corner_a, corner_b)])
        moved = points @ axes.T + offset
        if flip:
            moved = moved[sides]
        np.testing.assert_allclose(restore_points(moved, axes, offset, flip), points, rtol=0, atol=1e-4)
        restored, restored_root, restored_focal, restored_principal = restore_camera_pose(
            joints, root, focal, principal, axes, offset, flip)
        np.testing.assert_allclose(np.linalg.det(restored), 1., atol=1e-7)
        np.testing.assert_array_equal(restored[19 if flip else 18], mirror @ joints[18] @ mirror if flip else joints[18])
        camera_xyz = xyz + root
        expected = (camera_xyz[:, :2] / camera_xyz[:, 2:] * focal + principal - offset) @ axes
        camera_xy = xyz[:, :2] @ axes + restored_root[:2]
        actual = camera_xy / (xyz[:, 2:] + restored_root[2]) * restored_focal + restored_principal
        np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-7)
    rotations = qmat(torch.randn(24, 4, generator=torch.Generator().manual_seed(119))).numpy()
    np.testing.assert_allclose(mirror_smpl_local_rotations(mirror_smpl_local_rotations(rotations)),
                               rotations, atol=1e-7, rtol=0)


def test_consensus():
    mask = np.zeros((160, 120), bool)
    mask[90:130, 65:100] = True
    points = np.tile([40., 30.], (18, 1))
    points[5] = [81., 102.]
    offsets = [-7, -3, -1, 0, 0, 1, 3, 80]
    readings = np.stack([points + offset for offset in offsets])
    consensus, visible, errors, selected = read_consensus(readings, mask)
    np.testing.assert_array_equal(consensus, points)
    assert selected == 3 and visible[5] is None and errors[-1] > 100
    shifted_anchors = [None if anchor is None else [anchor[0]+31, anchor[1]] for anchor in visible]
    assert robust_reading(points + [30, 0], visible, shifted_anchors, direct_scheduled=True, gate=True)['trusted']
    d2 = robust_reading(points + [31, 0], visible, shifted_anchors, direct_scheduled=True, gate=True)
    d0 = robust_reading(points + [31, 0], visible, shifted_anchors, direct_scheduled=True, gate=False)
    assert d2['direct_skipped'] and d2['consensus_trusted'] and not d0['direct_skipped']
    invalid = robust_reading(points * np.nan, visible, shifted_anchors, direct_scheduled=True, gate=True)
    assert invalid['direct_skip_reason'] == 'invalid_visible_projection'


def test_anchors():
    service = Service.__new__(Service)
    service.torch = torch
    service.mask = np.zeros((1024, 1024), bool)
    service.visible_input_only = True
    service.original_points = [None] * 18
    service.original_points[2] = [528., 510.]
    consensus = [None] * 18
    consensus[2] = [565., 504.]
    readings = np.full((8, 18, 2), -10.)
    readings[3, 2] = [543., 503.]
    recipes = robust_teacher_recipes(readings, consensus, 3, service.mask)
    assert recipes['tta_start'][0] == recipes['robust'][0] == 3
    assert recipes['consensus_anchor'][0] == 0
    q = torch.zeros(24, 4)
    q[:, 0] = 1
    rest = torch.arange(24).float()[:, None] * torch.tensor([[.02, .04, 0.]])
    geometry = dict(q24=q, rest=rest, beta=torch.zeros(10), root=torch.tensor([0., 0., 4.]),
                    focal=torch.tensor([90., 100.]), principal=torch.tensor([512., 512.]))
    geometry['points'] = project(fk(rest, qmat(q)), geometry['root'], geometry['focal'], geometry['principal'])
    service.model = SimpleNamespace(smpl=lambda **_: SimpleNamespace(joints=fk(rest, qmat(q))[None]))
    service.nrdf = lambda value: value.sum()[None]
    for variant, (_, anchors, fixed) in recipes.items():
        teacher, _ = service.fit_target(geometry, None, {}, False, False, False, False,
                                        anchor_points=anchors, fixed_visible_tolerance=fixed)
        if variant == 'tta_start':
            np.testing.assert_array_equal(teacher['known_anchors_px'], [[543., 503.]])
            np.testing.assert_array_equal(teacher['tolerance_px'], teacher['initial_anchor_error_px'] + VISIBLE_SLACK_PX)
            assert teacher['tolerance_px'][0] > VISIBLE_SLACK_PX
        else:
            np.testing.assert_array_equal(teacher['known_anchors_px'], [[565., 504.]])
            np.testing.assert_array_equal(teacher['tolerance_px'], [VISIBLE_SLACK_PX])
    legacy, _ = service.fit_target(geometry, None, {}, False, False, False, False)
    assert legacy['tolerance_px'][0] > VISIBLE_SLACK_PX


def test_staged_targets(folder):
    source = folder / 'prepared'
    package = folder / 'inputs'
    package.mkdir()
    points = np.tile([12., 12.], (24, 1)).astype(np.float32)
    q = np.tile([1., 0., 0., 0.], (21, 1)).astype(np.float32)
    history = folder / 't4a_input.png'
    Image.new('RGB', (128, 128), (29, 33, 43)).save(history)
    groups = tuple(ROBUST_HYBRIK_GROUPS[label] for label in DEFAULT_ROBUST_GROUPS)
    variants = sorted({group['teacher_source'] for group in groups})
    for seed in (100, 101):
        dest = source / f'seed{seed}'
        dest.mkdir(parents=True)
        for variant in variants:
            png = dest / f'target_{variant}.png'
            png.write_bytes(history.read_bytes())
            png.with_suffix('.json').write_text(json.dumps(dict(seed=seed, source=variant, raster_sha256=sha(history),
                teacher=dict(raw_before=.1, raw_after=.05, accepted_teacher_steps=0))), encoding='utf-8')
            np.savez_compressed(dest / f'teacher_{variant}.npz', qtarget=q, uv0=points, uvtarget=points)
    inventory = {item.relative_to(source).as_posix(): sha(item) for item in source.glob('seed*/*')}
    expected = {'100': sha(history), '101': sha(history)}
    (source / 'prepare_complete.json').write_text(json.dumps(dict(sha256=inventory, t4a_target_sha256=expected)))
    files, actual = stage_robust_targets(source, package, groups)
    assert actual == expected and all(path.is_file() for pair in files.values() for path in pair)
    d0 = robust_group_protocol('D0_t4a_direct', files)
    d2 = robust_group_protocol('D2_t4a_gated_direct', files)
    assert d0['direct_gate'] is None and d2.pop('direct_gate') == 't4_input_visible'
    assert d2 == {key: value for key, value in d0.items() if key != 'direct_gate'}
    h3 = robust_group_protocol('H3_t4a_moving_nrdf', files)
    assert h3['initial_target_sha256'] == expected
    return files, q, points, expected


def test_controller(folder, label, files, q, points, expected):
    group = robust_group_protocol(label, files)
    method = group['method']
    pose = np.array([[80. + j * 25, 150. + j * 8] for j in range(18)])
    single = pose.tolist()
    single[7] = None
    consensus = (pose + [31, 0]).tolist()
    initial_arrays = dict(q24=np.tile([1., 0., 0., 0.], (24, 1)), q0=q, qtarget=-q, uv0=points,
                          uvtarget=points, root=np.zeros(3), focal=np.ones(2), principal=np.zeros(2),
                          beta=np.zeros(10), hybrik_maxvals=np.ones(29), joints3d_hybrik=np.zeros((24, 3)),
                          joints3d_teacher=np.zeros((24, 3)))
    live = SimpleNamespace(step_index=0, sigmas=torch.ones(3))
    pipe = SimpleNamespace(scheduler=live)
    ctrl = Controller(pipe, None, SimpleNamespace(clear=lambda: None), {}, {'mask': torch.ones(1, 1, 2, 2)},
                      None, torch.ones(1, 1, 32, 32), torch.zeros(1, 3, 4, 4), None, method, folder)
    ctrl.record_hybrik_steps = ctrl.t4_study = True
    initial_raster = configure_robust_hybrik(ctrl, group, files, 100, single, consensus)
    ctrl.guidance_timesteps = {1, 2}
    ctrl.probe_steps = {1, 2}
    ctrl.expected_steps = 3
    teacher = dict(raw_before=.1, raw_after=.05, accepted_teacher_steps=0)
    ctrl.evaluate = lambda *args: (torch.zeros(1, 1, 2, 2), torch.zeros(2, 3, 128, 128), None)

    def target_for(*args):
        teacher_pose = pose.copy()
        teacher_pose[7] += [70., 80. * live.step_index]
        arrays = dict(initial_arrays, openpose0=pose + [31 if live.step_index == 1 else 30, 0],
                      openposetarget=teacher_pose)
        return None, arrays, teacher, None

    ctrl.target_for = target_for
    ctrl.spatial_step = lambda origin, *args: (origin + 1, dict(spatial_before=1., spatial_after=.9,
        gradient_mask_rms=1., spatial_actual_update_rms=1., spatial_step_size=.2))

    def direct(origin, t, sigma):
        assert torch.equal(origin, torch.ones_like(origin))
        assert t == 1 or (t == 2 and group['direct_gate'] is None)
        fixed, _, target_path = ctrl.frozen_teacher
        with np.load(target_path) as archive:
            np.testing.assert_array_equal(fixed['qtarget'], archive['qtarget'])
        return origin + 1, dict(accepted=True, teacher=teacher, full_latent_gradient_norm=1., lr=.02,
            prior_before=1., prior_after=.9, rgb_gradient=dict(qtarget_sha256=ctrl.input_qtarget_sha256,
            rotation_indices=list(range(21)))), fixed

    ctrl.direct_step = direct
    attempts = [1] if group['direct_gate'] else [1, 2] if method == 'direct_nrdf' else []
    for i, t in enumerate((1, 2, 3)):
        live.step_index = i
        moved, _ = ctrl(i, t, torch.zeros(1, 1, 2, 2), None)
        assert float(moved.mean()) == (0 if t == 3 else 2 if t in attempts else 1)
    ctrl.finish()
    decisions = [json.loads((folder / f'step_{i:03d}.json').read_text())['hybrik_consistency'] for i in range(3)]
    assert [r['trusted'] for r in decisions] == [True, False, True]
    assert [r['consensus_trusted'] for r in decisions] == [True, True, True]
    assert [r['direct_skipped'] for r in decisions] == [False, group['direct_gate'] is not None, False]
    if method == 'direct_nrdf':
        reason = 'single_visible_median_above_threshold' if group['direct_gate'] else None
        assert decisions[1]['direct_skip_reason'] == reason
        with np.load(folder / 'hybrik_targets.npz') as archive:
            np.testing.assert_array_equal(archive['qtarget'], np.stack([q, q]))
            np.testing.assert_array_equal(archive['uv0'], np.stack([points, points]))
    observed = json.loads((folder / 'complete.json').read_text())
    assert observed['spatial_updates'] == 2
    if group['moving_spatial']:
        trace = json.loads((folder / 'moving_spatial_target_hashes.json').read_text())
        assert trace[0] == dict(step=0, source_step=0, sha256=expected['100'])
        assert sha(initial_raster) == expected['100'] and trace[1]['sha256'] != trace[2]['sha256']
        for i in (1, 2):
            assert trace[i] == dict(step=i, source_step=i, sha256=sha(folder / 'guidance_target' / f'step_{i-1:03d}.png'))
        assert_nrdf_guidance('projection_nrdf', [1, 2], observed)
    else:
        assert len({r['sha256'] for r in ctrl.fixed_target_hashes}) == 1
        assert_nrdf_guidance(method, attempts, observed, input_teacher=True)


def main():
    torch.set_num_threads(1)
    for group in ROBUST_HYBRIK_GROUPS.values():
        assert (group['schedule'], group['guided_steps']) == T4_GROUPS['T4a_fixed_every5'][1:3]
    test_transforms()
    test_consensus()
    test_anchors()
    tmp = ROOT / 'agent/tmp'
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='robust_hybrik_cpu_', dir=tmp) as folder:
        files, q, points, expected = test_staged_targets(Path(folder))
        for label in DEFAULT_ROBUST_GROUPS:
            test_controller(Path(folder) / label, label, files, q, points, expected)
    print('ALL PASSED')


if __name__ == '__main__':
    main()
