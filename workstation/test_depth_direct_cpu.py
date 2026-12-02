"""CPU acceptance checks for the depth/Direct update and offline skeleton probe."""
import argparse
from pathlib import Path
from random import Random
import sys
import tempfile
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import gaussian_filter
import torch

from probe_readout_skeleton import (
    COLORS, LINKS, PROJECT, align_s1, align_s2, backproject, fit_ik, joint_depth,
    keypoint_support, parse_keypoints, parse_pose, rays, readout_2d_errors,
)
from depth_direct import gradient_diagnostics, joint_direction, save_readouts
from geometry import LINKS as SMPL_LINKS, fk, project, qmat
from model import forward
from spatial_update import install, mask_rms, rms_candidate
from t4_geometry import direction_errors


TEST_POINTS = np.array([(64,29),(64,49),(48,51),(37,67),(25,84),(80,51),(93,67),(105,83),
    (55,74),(50,92),(47,114),(73,74),(78,93),(83,114),(59,22),(69,22),(52,25),(76,25)])


def test_updates(tmp):
    mask = torch.zeros(1, 1, 4, 4)
    mask[..., 1:3, 1:3] = 1
    source = torch.linspace(-.3, .7, 16).reshape(1, 1, 4, 4)
    grads = (source, source.flip(-1), source.flip(-2))
    unit, _ = gradient_diagnostics(grads, mask)
    for term in unit:
        torch.testing.assert_close(mask_rms(term, mask), torch.tensor(1., dtype=term.dtype))
    direction, _ = joint_direction(grads, mask)
    for i in range(3):
        scaled, _ = joint_direction(tuple(x * 19 if j == i else x for j, x in enumerate(grads)), mask)
        torch.testing.assert_close(direction, scaled, atol=2e-7, rtol=2e-7)
    moved, _ = rms_candidate(source, direction, mask, 1/25)
    torch.testing.assert_close(mask_rms(moved-source, mask), torch.tensor(1/25))
    assert torch.equal(moved[~mask.bool()], source[~mask.bool()])

    class Controller:
        def spatial_step(self, *args):
            raise AssertionError('Unexpected AdamW path')

        def evaluate_depth(self, latent, timestep, unet_branches=None):
            if unet_branches is not None:
                unet_branches.extend((0, 1))
            pose = latent.expand(2, 3, 4, 4)
            depth = pose.flip(-1) * 2
            return latent, pose, depth

    install(Controller)
    ctrl = Controller()
    ctrl.spatial_optimizer = 'rms'
    ctrl.spatial_schedule = 'reciprocal'
    ctrl.spatial_step_size = .02
    ctrl.common = {'mask': mask}
    ctrl.depth_head = True
    ctrl.normalize_depth_gradients = True
    ctrl.pose_guidance = True
    ctrl.depth_weight = 1.
    ctrl.pipe = SimpleNamespace(scheduler=SimpleNamespace(step_index=4))
    ctrl.folder = tmp
    fit = mask[0,0].bool()
    ctrl.depth_geometry = dict(body_depth=source[0,0], limb_depth=source[0,0].flip(-2), fit=~fit,
                               support=fit, support_pixels=int(fit.sum()))
    target = torch.full((1,3,4,4), .15)
    t, sigma = torch.tensor(951.), torch.tensor(1.)
    legacy, legacy_trace = ctrl.spatial_step(source, t, sigma, target)
    ctrl.depth_direct_mode = 'ZD1n_seq'
    seq, seq_trace = ctrl.spatial_step(source, t, sigma, target)
    assert legacy.numpy().tobytes() == seq.numpy().tobytes()
    assert legacy_trace == seq_trace
    with np.load(tmp / 'readout_npz/step_005.npz') as snapshots:
        _, pose, depth = ctrl.evaluate_depth(source, t)
        for name, expected in (('pose', pose), ('depth', depth)):
            assert snapshots[name].dtype == np.float16
            np.testing.assert_array_equal(snapshots[name], expected.numpy().astype(np.float16))


def test_parser():
    points = TEST_POINTS
    image = np.zeros((128,128,3))
    yy, xx = np.indices(image.shape[:2])
    for k, (a, b) in enumerate(LINKS):
        ax, ay = points[a]
        dx, dy = points[b]-points[a]
        t = ((xx-ax)*dx+(yy-ay)*dy) / (dx*dx+dy*dy)
        stroke = (t >= 0) & (t <= 1) & (np.hypot(xx-ax-t*dx, yy-ay-t*dy) <= 1.5)
        image[stroke] = .6 * COLORS[k]
    for k, (x, y) in enumerate(points):
        image[(xx-x)**2 + (yy-y)**2 <= 5] = COLORS[k]
    parsed, confidence, ink = parse_pose(image)
    assert (confidence > 0).all()
    assert np.linalg.norm(parsed-points, axis=1).max() <= 1.
    depths = joint_depth(parsed, np.full((128,128), .37), ink)
    assert np.isfinite(depths[2:14]).all()
    np.testing.assert_allclose(depths[np.isfinite(depths)], .37)
    _, weak, _ = parse_pose(image * .02)
    assert not weak.any()
    rng = Random(20261124)
    noise = np.fromiter((rng.gauss(0, .006) for _ in range(image.size)), dtype=float).reshape(image.shape)
    degraded = .5 * gaussian_filter(image, sigma=(1.5, 1.5, 0.)) + noise
    for quarter_turns in range(4):
        parsed, confidence, _ = parse_pose(np.rot90(degraded, quarter_turns, axes=(0, 1)))
        for _ in range(quarter_turns):
            parsed = np.column_stack((image.shape[0]-1-parsed[:,1], parsed[:,0]))
        read = confidence > 0
        assert read.sum() >= 16, (90 * quarter_turns, read)
        errors = np.linalg.norm(parsed[read]-points[read], axis=1)
        assert errors.max() <= 2., (90 * quarter_turns, errors)


def keypoint_fixture():
    yy, xx = np.indices((128, 128))
    sigma = 8 / 1024 * 128
    return np.array([np.exp(-((xx-x)**2 + (yy-y)**2) / (2 * sigma**2))
                     for x, y in TEST_POINTS], dtype=np.float32)


def test_keypoints():
    heatmaps = keypoint_fixture()
    for turns in range(4):
        parsed, peaks = parse_keypoints(np.rot90(heatmaps, turns, axes=(1, 2)))
        for _ in range(turns):
            parsed = np.column_stack((127-parsed[:, 1], parsed[:, 0]))
        assert np.linalg.norm(parsed-TEST_POINTS, axis=1).max() <= 1., (turns, parsed)
        np.testing.assert_array_equal(peaks, np.ones(18))

    heatmaps[0] *= .1
    heatmaps[1] *= .101
    points, peaks = parse_keypoints(heatmaps)
    assert np.isnan(points[0]).all() and np.isfinite(points[1:]).all()
    np.testing.assert_allclose(peaks[:2], [.1, .101])
    ink = keypoint_support(points, (128, 128))
    depths = joint_depth(points, np.full((128,128), .37), ink)
    assert np.isnan(depths[0])
    np.testing.assert_allclose(depths[1:], .37)

    hidden = np.isin(np.arange(18), [0, 3, 4])
    reference_px = TEST_POINTS * 8
    per_joint, per_step = readout_2d_errors(dict(step=5), points * 8, peaks, reference_px + (3, 4),
                                           np.ones(18), reference_px, hidden)
    assert len(per_joint) == 18 and per_joint[0]['keypoint_error_px'] is None
    assert per_step['keypoint_all_matched'] == 17 and per_step['keypoint_hidden_matched'] == 2
    assert per_step['keypoint_all_mean_error_px'] == 0. and per_step['r3_hidden_mean_error_px'] == 5.


def test_keypoint_forward(tmp):
    conditional = torch.from_numpy(keypoint_fixture())[None] * 1.25

    class Hooks:
        reads = 0

        def clear(self):
            self.values = None

        def tensor(self, size):
            assert self.values.shape[-2:] == size
            self.reads += 1
            return self.values

    hooks = Hooks()

    def unet(sample, timestep, *, encoder_hidden_states, added_cond_kwargs, return_dict):
        branch = int(encoder_hidden_states.item())
        hooks.values = conditional if branch == 1 else conditional.flip(-1)
        return (torch.full_like(sample[:, :4], branch),)

    pipe = SimpleNamespace(
        scheduler=SimpleNamespace(scale_model_input=lambda x, _: x),
        unet=SimpleNamespace(dtype=torch.float32, time_proj=lambda t: t),
        _colour_unet_original_forward=unet,
    )
    rgb_head = lambda features, emb: features[:, :3]
    depth_head = lambda features, emb: features[:, 3:6]
    keypoint_head = lambda features, emb: features
    spec = dict(use_emb=False)
    z = torch.zeros(1, 4, 2, 2)
    inputs = (pipe, z, torch.tensor(0.), torch.zeros(2,1,2,2), torch.zeros(2,4,2,2),
              torch.tensor([0.,1.]), {}, hooks, rgb_head)
    depth_spec = (depth_head, hooks, spec)
    legacy = forward(*inputs, use_emb=False, depth=depth_spec)
    hooks.reads = 0
    branches = []
    eps, pose, depth, heatmaps = forward(*inputs, use_emb=False, depth=depth_spec,
        unet_branches=branches, keypoint=(keypoint_head, hooks, spec))
    assert branches == [0, 1] and hooks.reads == 2 and heatmaps.shape == (2,18,128,128)
    for original, observed in zip(legacy, (eps, pose, depth)):
        torch.testing.assert_close(original, observed, atol=0, rtol=0)
    torch.testing.assert_close(eps, torch.full_like(eps, 7.5))
    torch.testing.assert_close(heatmaps[0], conditional[0].flip(-1))
    torch.testing.assert_close(heatmaps[1], conditional[0])
    save_readouts(tmp, 100, pose, depth, keypoint=heatmaps)
    with np.load(tmp / 'readout_npz/step_100.npz') as snapshot:
        for name, expected in (('pose', pose), ('depth', depth), ('keypoint', heatmaps)):
            assert snapshot[name].dtype == np.float16
            np.testing.assert_array_equal(snapshot[name], expected.numpy().astype(np.float16))
        points, peaks = parse_keypoints(snapshot['keypoint'][1])
        np.testing.assert_array_equal(points, TEST_POINTS)
        np.testing.assert_array_equal(peaks, np.full(18, 1.25))


def test_calibration():
    a, b = .77, -.23
    normalized = np.linspace(-1., 1., 36).reshape(6,6)
    inverse_low, inverse_high = .25, .65
    metric_scale = (inverse_high-inverse_low)/2
    expected = np.array([metric_scale/a, inverse_low + metric_scale - metric_scale*b/a])
    depth = np.broadcast_to(a*normalized+b, (2, 3, 6, 6)).copy()
    alignment = dict(body_depth=normalized, fit=np.ones((6,6), bool), inverse_range=(inverse_low,inverse_high),
                     control_range=(-1.,1.))
    s1, _ = align_s1(depth, alignment)
    np.testing.assert_allclose(s1, expected, atol=1e-10)
    xyz = np.array([[.0,.0,2.1],[.42,.21,2.3],[-.3,.4,1.9],[.26,-.2,2.6],[-.75,.8,2.2]])
    image, _ = project(xyz, np.zeros(3), 600., np.array([512.,512.]))
    ray = rays(image, 600., np.array([512.,512.]))
    observed = (1/xyz[:,2]-expected[1])/expected[0]
    bones = [(0,1),(0,2),(1,3),(2,4),(3,4)]
    s2, residual, status = align_s2(ray, observed, bones, xyz, 2.1)
    assert status == 'ok'
    np.testing.assert_allclose(s2, expected, atol=1e-7)
    assert residual < 1e-8
    np.testing.assert_allclose(backproject(ray, observed, s2), xyz, atol=1e-7)
    assert align_s2(ray, observed, bones[:1], xyz, 2.1) == (None, None, 'insufficient_visible_bones')
    assert align_s2(ray, np.ones_like(observed), bones, xyz, 2.1) == (None, None, 'fit_failed')


def z_rotation(degrees):
    half = np.radians(degrees)/2
    return [np.cos(half), 0., 0., np.sin(half)]


def test_ik():
    rest = np.zeros((24,3))
    for parent, child in SMPL_LINKS:
        offset = np.array([.04*(-1)**child, .09, .03*(child%3-1)])
        rest[child] = rest[parent] + offset
    mean = np.tile([1.,0.,0.,0.], (24,1))
    mean[0] = z_rotation(15)
    truth = mean.copy()
    truth[[16,17,18,19]] = [z_rotation(a) for a in (22,-18,35,-32)]
    teacher = truth.copy()
    teacher[[18,19]] = [z_rotation(28), z_rotation(-25)]
    root = np.array([0.,0.,2.5])
    observed = fk(rest, qmat(truth)) + root
    for initial in (teacher, mean):
        solved, correction = fit_ik(rest, root, observed, np.ones(24), initial)
        errors = direction_errors(fk(rest, qmat(solved)), observed, SMPL_LINKS)['per_bone_deg']
        assert max(errors) < 1., errors
        assert correction < 1e-8


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, help='Also verify the packaged reference artifacts')
    args = parser.parse_args()
    torch.set_num_threads(1)
    tmp = (args.batch / 'cpu_test_tmp' if args.batch else Path(__file__).resolve().parents[1] / 'agent/tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        test_updates(Path(folder))
        test_keypoint_forward(Path(folder))
    test_parser()
    test_keypoints()
    test_calibration()
    test_ik()
    if args.batch:
        from prepare_t4_targets import read
        sys.path.insert(0, str(PROJECT))
        from run_case import KEYPOINT_GROUP, validate_keypoint_reference
        manifest = read(args.batch / 'cases.json')
        if manifest['depth_direct_groups'] == [KEYPOINT_GROUP]:
            from analyze_depth_readout import validate_depth_references
            for case in manifest['cases']:
                validate_depth_references(args.batch, case)
                archived = args.batch / 'reference_b0_readout' / case.replace('/', '_')
                validate_keypoint_reference(archived, case)
                for seed in (100, 101):
                    with np.load(archived / 'depth_checks' / f'probe_geometry_seed{seed}.npz', allow_pickle=False) as geometry:
                        assert geometry['body_depth'].shape == geometry['fit'].shape == (128,128)
        else:
            from analyze_depth_direct import validate_references
            for case in manifest['cases']:
                validate_references(args.batch, case)
    print('ALL PASSED')


if __name__ == '__main__':
    main()
