"""CPU smoke tests. Pass --batch to also verify both reused references."""
import argparse
import hashlib
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
PROJECT = (HERE if (HERE / 'project').is_dir() else HERE.parent) / 'project'
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / 'runtime'))

from depth_readout import depth_loss, fit_alignment, grid_targets, limb_geometry, loss_terms, rasterize_inverse_depth
from engine import Controller
from model import fixed_rgb_target, spatial_loss
from run_case import DEPTH_READOUT_R1_GROUPS, DEPTH_READOUT_NORMALIZED_GROUPS, EVERY5, T4_GROUPS
from spatial_update import combine_normalized_gradients, install, mask_rms, rms_candidate, step_size_at


def test_projection_and_support():
    # Two coincident projected triangles. The nearer, non-limb triangle
    # occludes the farther limb even when the limb is rasterized last.
    tri = np.array([[1., 1.], [6., 1.], [1., 6.]])
    vertices = np.concatenate([np.c_[tri*z, np.full(3, z)] for z in (2., 4.)])
    faces = np.array([[0, 1, 2], [3, 4, 5]])
    depth, limb = rasterize_inverse_depth(vertices, faces, np.array([0.,0.,0.,1.,1.,1.]),
                                           np.ones(2), np.zeros(2), (8,8))
    assert depth[2,2] == .5 and depth[7,7] == 0 and not limb.any()
    varying_z = np.array([2., 4., 8.])
    sloped = np.c_[tri * varying_z[:, None], varying_z]
    depth, limb = rasterize_inverse_depth(sloped, faces[:1], np.ones(3), np.ones(2), np.zeros(2), (8,8))
    np.testing.assert_allclose(depth[1,1], .8/2 + .1/4 + .1/8)
    assert limb[1,1]

    body = np.ones((8,8), np.float32)
    body[2:4,4:6] = .75
    limb = np.zeros_like(body, bool)
    limb[2:4,4:6] = True
    hidden = np.zeros_like(limb)
    hidden[:,4:] = True
    grids = grid_targets(body, limb, hidden, grid=4)
    assert grids['limb_core'].sum() == 1
    assert grids['support'].sum() == 6 and not grids['support'][:, :2].any()
    assert not grids['fit'][:, 2:].any() and grids['fit'].sum() == 8
    assert (grids['limb_depth'][grids['support']] == -1.).all()
    assert limb_geometry([(1,2),(2,3),(3,4)]) == ([(14,17),(17,19),(19,21)], [17,19,21,23])


def test_alignment_and_loss():
    d = torch.linspace(-1., 1., 36).reshape(6,6)
    visible = torch.zeros_like(d, dtype=torch.bool)
    visible[:, :3] = True
    support = torch.zeros_like(visible)
    support[2:4, 4:6] = True
    a, b = 1.75, -.125
    prediction = (a*d+b).expand(2,3,-1,-1).clone().requires_grad_()
    aligned, fit = fit_alignment(prediction, d, visible, d)
    assert abs(fit['depth_alignment_a']-a) < 1e-6
    assert abs(fit['depth_alignment_b']-b) < 1e-6
    assert fit['depth_alignment_rmse'] < 1e-6 and not aligned.requires_grad
    few_pixels = torch.zeros_like(visible)
    few_pixels[:2, :3] = True
    _, few = fit_alignment((d+b).expand_as(prediction), d, few_pixels, d)
    assert few['depth_alignment_a'] == 1 and few['depth_alignment_mode'] == 'offset_only_few_pixels'
    assert abs(few['depth_alignment_b']-b) < 1e-6
    _, empty = fit_alignment(prediction, d, torch.zeros_like(visible), d)
    assert empty['depth_alignment_mode'] == 'no_visible_body' and empty['depth_alignment_rmse'] is None
    _, flat = fit_alignment(prediction, torch.zeros_like(d), visible, d)
    assert flat['depth_alignment_mode'] == 'offset_only_flat_depth'

    initial = prediction.detach() + .3
    perturbed = initial.clone()
    perturbed[..., ~support] += 10
    values = []
    for readout in (initial, perturbed):
        readout.requires_grad_()
        # Both evaluations hold the per-step fitted target fixed.
        loss = depth_loss(readout, aligned, support)
        gradient, = torch.autograd.grad(loss, readout)
        assert torch.count_nonzero(gradient[...,~support]) == 0
        assert torch.count_nonzero(gradient[...,support]) > 0
        values.append((loss, gradient))
    for first, second in zip(*values):
        torch.testing.assert_close(first, second, rtol=0, atol=0)

    z = torch.ones((1,1,6,6), requires_grad=True)
    z_pose = z.expand(2,3,-1,-1)
    z_depth = 2*z_pose
    target = torch.zeros_like(z_pose[:1])
    loss, pose, depth = loss_terms(z_pose,target,z_depth,aligned,support,True,4.)
    torch.testing.assert_close(pose, spatial_loss(z_pose,target), rtol=0, atol=0)
    torch.testing.assert_close(loss, pose+4*depth, rtol=0, atol=0)
    gradient, = torch.autograd.grad(loss,z)
    mask = support[None,None].float()
    moved, _ = rms_candidate(z,gradient,mask,step_size_at('reciprocal', 5))
    torch.testing.assert_close(moved[~mask.bool()],z[~mask.bool()],rtol=0,atol=0)
    torch.testing.assert_close((moved-z)[mask.bool()].square().mean().sqrt(),torch.tensor(.2))
    # None is intentional: an accidental pose loss evaluation fails this test.
    loss, pose, depth = loss_terms(None,None,z_depth,aligned,support,False,1.)
    assert pose.item() == 0 and torch.equal(loss,depth)


def test_normalized_gradients():
    value = torch.ones((1,1,2,2), requires_grad=True)
    features = value.square()
    pose = (features * torch.tensor([[3.,0.],[800.,0.]])).sum()
    depth = (features * torch.tensor([[0.,7.],[0.,900.]])).sum()
    mask = torch.tensor([[[[1.,1.],[0.,0.]]]])
    expected = torch.tensor([[[[2.**.5,2.**.5],[0.,0.]]]])
    for pose_factor, depth_factor in ((1.,1.),(1e-20,1.),(1.,1e20)):
        pose_gradient, = torch.autograd.grad(pose_factor*pose, value, retain_graph=True)
        depth_gradient, = torch.autograd.grad(depth_factor*depth, value, retain_graph=True)
        direction, trace = combine_normalized_gradients(pose_gradient, depth_gradient, mask, 1.)
        torch.testing.assert_close(direction, expected)
        assert np.isclose(trace['pose_gradient_mask_rms']/(pose_factor*6), 2.**-.5)
        assert np.isclose(trace['depth_gradient_mask_rms']/(depth_factor*14), 2.**-.5)
        assert trace['depth_pose_gradient_cosine'] == 0

    zeros = torch.zeros_like(value)
    pose_part, trace = combine_normalized_gradients(pose_gradient, zeros, mask, 1.)
    depth_part, _ = combine_normalized_gradients(zeros, depth_gradient, mask, 1.)
    torch.testing.assert_close(mask_rms(pose_part, mask), torch.tensor(1.))
    torch.testing.assert_close(pose_part.norm(), depth_part.norm())
    assert trace['depth_gradient_mask_rms'] == 0 and trace['depth_pose_gradient_cosine'] is None
    direction4, _ = combine_normalized_gradients(pose_gradient, depth_gradient, mask, 4.)
    torch.testing.assert_close(direction4, pose_part + 4*depth_part)
    cancelled, trace = combine_normalized_gradients(pose_gradient, -pose_gradient, mask, 1.)
    assert np.isclose(trace['depth_pose_gradient_cosine'], -1.)
    moved, scale = rms_candidate(value, cancelled, mask, .2)
    assert scale.item() == 0 and torch.equal(moved, value)


def test_shared_depth_forward():
    class TestController:
        evaluate_depth = Controller.evaluate_depth
        spatial_step = Controller.spatial_step

    class Hooks:
        def clear(self):
            self.features = None

        def tensor(self, size):
            return torch.nn.functional.interpolate(self.features, size=size, mode='nearest')

    install(TestController)
    ctrl = TestController()
    pose_hooks, depth_hooks = Hooks(), Hooks()
    calls = []

    def unet(sample, timestep, *, encoder_hidden_states, **kwargs):
        branch = int(encoder_hidden_states.item())
        calls.append((torch.is_grad_enabled(), branch))
        features = sample[:, :3].square() + branch
        pose_hooks.features = features
        depth_hooks.features = features.flip((-1,))
        return (sample[:, :4],)

    def readout(features, embedding):
        assert embedding is not None and embedding.shape == (1,1)
        return features

    scheduler = SimpleNamespace(step_index=4, scale_model_input=lambda latent, t: latent)
    fake_unet = SimpleNamespace(dtype=torch.float32,
                                time_proj=lambda timestep: timestep[:, None].float(),
                                time_embedding=lambda projected, condition: projected)
    ctrl.pipe = SimpleNamespace(scheduler=scheduler, unet=fake_unet,
                                _colour_unet_original_forward=unet)
    ctrl.hooks = pose_hooks
    ctrl.head = readout
    ctrl.spec = {'use_emb':True}
    ctrl.depth_head = (readout, depth_hooks, {'use_emb':True})
    ctrl.common = dict(mask=torch.tensor([[[[1.,1.],[0.,0.]]]]).expand(2,-1,-1,-1),
                       masked_image_latent=torch.zeros((2,4,2,2)), context=torch.arange(2),
                       text_embeds=torch.zeros((2,1)), time_ids=torch.zeros((2,1)))
    support = torch.zeros((128,128), dtype=torch.bool)
    support[:64] = True
    body = torch.arange(128, dtype=torch.float32).expand(128,-1)/128
    ctrl.depth_geometry = dict(body_depth=body, limb_depth=body, fit=~support, support=support,
                               support_pixels=int(support.sum()))
    ctrl.spatial_optimizer = 'rms'
    ctrl.spatial_schedule = 'reciprocal'
    ctrl.spatial_step_size = .2
    value = torch.arange(16, dtype=torch.float32).reshape(1,4,2,2)/16 + .25
    target = torch.zeros((1,3,128,128))
    mask = ctrl.common['mask'][:1]
    t = torch.tensor(951)

    assert list(DEPTH_READOUT_R1_GROUPS.values()) == [(False,1.),(True,1.),(True,4.)]
    assert list(DEPTH_READOUT_NORMALIZED_GROUPS.values()) == [(True,1.),(True,4.)]
    for normalized, groups in ((False,DEPTH_READOUT_R1_GROUPS),(True,DEPTH_READOUT_NORMALIZED_GROUPS)):
        for ctrl.pose_guidance, ctrl.depth_weight in groups.values():
            ctrl.normalize_depth_gradients = normalized
            moved, trace = ctrl.spatial_step(value, t, 1., target)
            assert calls == [(True,0),(True,1),(False,0),(False,1)]
            calls.clear()
            known = ~mask.bool().expand_as(value)
            assert torch.equal(moved[known], value[known])
            torch.testing.assert_close(mask_rms(moved-value, mask), torch.tensor(.2))
            latent = value.clone().requires_grad_()
            _, pose, depth = ctrl.evaluate_depth(latent, t)
            aligned, _ = fit_alignment(depth, body, ~support, body)
            loss, pose_loss, depth_loss_value = loss_terms(pose, target, depth, aligned, support,
                                                           ctrl.pose_guidance, ctrl.depth_weight)
            if normalized:
                assert trace['spatial_loss_mode'] == 'pose_and_depth_normalized_gradients'
                assert trace['depth_gradient_unet_forward_count'] == 2
                assert trace['pose_gradient_mask_rms'] > 0 and trace['depth_gradient_mask_rms'] > 0
                assert -1 <= trace['depth_pose_gradient_cosine'] <= 1
                assert all(np.isfinite(trace[key]) for key in ('pose_before','pose_after','depth_before','depth_after'))
                pose_grad, = torch.autograd.grad(pose_loss, latent, retain_graph=True)
                depth_grad, = torch.autograd.grad(depth_loss_value, latent)
                gradient = (pose_grad/mask_rms(pose_grad*mask, mask) +
                            ctrl.depth_weight*depth_grad/mask_rms(depth_grad*mask, mask))
            else:
                assert 'depth_gradient_unet_forward_count' not in trace
                gradient, = torch.autograd.grad(loss, latent)
            expected, _ = rms_candidate(value, gradient, mask, .2)
            if normalized:
                torch.testing.assert_close(moved, expected)
            else:
                torch.testing.assert_close(moved, expected, rtol=0, atol=0)
            calls.clear()


def test_references(root):
    from analyze_depth_readout import T4A, step100_metrics, validate_depth_references
    from analyze_t4 import npz
    from prepare_t4_targets import read
    from PIL import Image

    manifest = read(root / 'cases.json')
    groups = DEPTH_READOUT_NORMALIZED_GROUPS if 'depth_only_reference_batch' in manifest else DEPTH_READOUT_R1_GROUPS
    assert list(groups) == manifest['depth_readout_groups']
    assert T4_GROUPS[T4A][:3] == ('spatial','reciprocal',EVERY5)
    for case in manifest['cases']:
        baseline,t4a,_ = validate_depth_references(root,case)
        with Image.open(t4a / 'package/inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        for seed in (100,101):
            folder = t4a / f'seed{seed}'
            tensor = fixed_rgb_target(folder / 'target_input.png').contiguous().numpy()
            trace = read(t4a / 'observations' / f'{T4A}_seed{seed}' / 'fixed_target_hashes.json')
            assert trace == [dict(step=step,sha256=hashlib.sha256(tensor.tobytes()).hexdigest()) for step in range(1,101)]
            teacher, target = npz(folder / 'teacher_input.npz'), read(folder / 'target_input.json')
            for origin,label in ((baseline,'B0_sdxl_baseline'),(t4a,T4A)):
                steps = npz(origin / 'observations' / f'{label}_seed{seed}' / 'hybrik_steps.npz')
                metrics = step100_metrics(steps, teacher, target, mask)
                for key in ('step100_masked_quat_deg','step100_bone_3d_deg','step100_bone_2d_deg'):
                    assert np.isfinite(metrics[key]) and 0 <= metrics[key] <= 180


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path)
    args = parser.parse_args()
    test_projection_and_support()
    test_alignment_and_loss()
    test_normalized_gradients()
    test_shared_depth_forward()
    if args.batch is not None:
        test_references(args.batch.resolve())
    print('ALL PASSED')
