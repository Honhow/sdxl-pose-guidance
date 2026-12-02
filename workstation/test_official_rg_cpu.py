"""CPU acceptance tests for masked AdamW, Euler recurrence and archived targets."""
import argparse
from copy import copy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import torch
from diffusers import EulerDiscreteScheduler

from test_depth_readout_cpu import (
    Controller, EVERY5, install, mask_rms, test_normalized_gradients, test_shared_depth_forward,
)
from depth_readout import fit_alignment, loss_terms
from model import fixed_rgb_target, spatial_loss
from run_case import OFFICIAL_RG_GROUPS
from self_recurrence import recurrent_spatial_step, renoise


def same_bytes(actual, expected):
    assert torch.equal(actual.contiguous().view(torch.uint8), expected.contiguous().view(torch.uint8))


def test_official_adamw():
    install(Controller)
    dtype = torch.float32
    latent = torch.tensor([[[[.25, -.4], [-0., 1.]]]], dtype=dtype)
    mask = torch.tensor([[[[1., 1.], [0., 0.]]]], dtype=dtype)
    known = ~mask.bool()
    scheduler = SimpleNamespace(step_index=0)
    ctrl = SimpleNamespace(pipe=SimpleNamespace(scheduler=scheduler), common={'mask':mask},
                           spatial_optimizer='official_adamw', spatial_step_size=.02,
                           spatial_schedule='official_adamw')
    parameter = torch.nn.Parameter(torch.tensor(1.))
    ctrl.evaluate = lambda z, t, sigma: (None, torch.cat((z, 2*z)) * parameter, None)
    target = torch.zeros_like(latent)

    for index, value in enumerate((latent, -latent)):
        scheduler.step_index = index
        t = torch.tensor(991 - 10*index)
        moved, trace = Controller.spatial_step(ctrl, value, t, 1., target)
        grad = 2*(1 + 4)*value/value.numel()
        expected = torch.where(mask.bool(), value - .02*grad/(grad.abs()+1e-8), value)
        torch.testing.assert_close(moved, expected, atol=5e-8, rtol=0)
        torch.testing.assert_close((moved-value)[~known], -.02*grad[~known].sign(), atol=5e-8, rtol=0)
        same_bytes(moved[known], value[known])
        assert parameter.grad is None
        assert trace['optimizer_steps'] == 1 and trace['scheduler_step_index'] == index
        assert trace['spatial_before'] == float(spatial_loss(ctrl.evaluate(value, t, 1.)[1], target).detach())
        assert trace['spatial_after'] < trace['spatial_before']


def test_normalized_adam_input():
    latent = torch.tensor([[[[.25, -.4], [-0., 1.]]]])
    mask = torch.tensor([[[[1., 1.], [0., 0.]]]])
    support = mask[0,0].bool()
    target = torch.zeros((1,3,2,2))
    geometry = dict(body_depth=torch.zeros((2,2)), limb_depth=torch.zeros((2,2)),
                    fit=torch.zeros_like(support), support=support, support_pixels=int(support.sum()))
    ctrl = SimpleNamespace(pipe=SimpleNamespace(scheduler=SimpleNamespace(step_index=0)),
                           common={'mask':mask}, spatial_optimizer='official_adamw',
                           spatial_step_size=.02, spatial_schedule='official_adamw', depth_head=True,
                           pose_guidance=True, depth_weight=1., normalize_depth_gradients=True,
                           depth_geometry=geometry)
    calls = []

    def evaluate_depth(z, t, *, unet_branches=None):
        calls.append(torch.is_grad_enabled())
        if unet_branches is not None:
            unet_branches.extend([0,1])
        pose = z.expand(2,3,-1,-1)
        depth = (100*z + 100).expand_as(pose)
        return None, pose, depth

    ctrl.evaluate_depth = evaluate_depth
    t = torch.tensor(991)
    moved, trace = Controller.spatial_step(ctrl, latent, t, 1., target)
    assert calls == [True, False]
    value = latent.clone().requires_grad_(True)
    _, pose, depth = evaluate_depth(value, t)
    aligned, _ = fit_alignment(depth, geometry['body_depth'], geometry['fit'], geometry['limb_depth'])
    _, pose_loss, depth_loss = loss_terms(pose, target, depth, aligned, support, True, 1.)
    pg, = torch.autograd.grad(pose_loss, value, retain_graph=True)
    dg, = torch.autograd.grad(depth_loss, value)
    direction = pg*mask/mask_rms(pg*mask,mask) + dg*mask/mask_rms(dg*mask,mask)
    expected = torch.where(mask.bool(), value - .02*direction/(direction.abs()+1e-8), value)
    torch.testing.assert_close(moved, expected, atol=5e-8, rtol=0)
    assert float(direction[0,0,0,1]) < 0 < float((pg+dg)[0,0,0,1])
    same_bytes(moved[~mask.bool()], latent[~mask.bool()])
    assert trace['depth_gradient_unet_forward_count'] == 2
    assert -1 <= trace['depth_pose_gradient_cosine'] <= 1


def test_recurrence():
    scheduler = EulerDiscreteScheduler(prediction_type='epsilon')
    scheduler.set_timesteps(100)
    origin = torch.tensor([[[[.25, -.4], [-0., 1.]]]])
    timestep = scheduler.timesteps[4]
    scheduler.scale_model_input(origin, timestep)
    index = scheduler.step_index
    sigma = scheduler.sigmas[index]
    mask = torch.tensor([[[[1., 1.], [0., 0.]]]])
    known = ~mask.bool()
    calls = []

    def guide(z, t, s, target):
        assert scheduler.step_index == index
        same_bytes(z[known], origin[known])
        calls.append(z.clone())
        moved = torch.where(mask.bool(), .75*z, z)
        return moved, dict(spatial_before=float(z.square().sum()), spatial_after=float(moved.square().sum()),
                           spatial_actual_update_rms=float(mask_rms(moved-z, mask)))

    def evaluate(z, t, s):
        return .1*z + .25, None, None

    ctrl = SimpleNamespace(pipe=SimpleNamespace(scheduler=scheduler), common={'mask':mask},
                           spatial_step=guide, evaluate=evaluate)
    direct, _ = guide(origin, timestep, sigma, None)
    one, _ = recurrent_spatial_step(ctrl, origin, timestep, sigma, None, seed=100, repeats=1)
    same_bytes(one, direct)
    same_bytes(copy(scheduler).step(evaluate(one, timestep, sigma)[0], timestep, one).prev_sample,
               copy(scheduler).step(evaluate(direct, timestep, sigma)[0], timestep, direct).prev_sample)
    calls.clear()
    rng = torch.random.get_rng_state()
    moved, trace = recurrent_spatial_step(ctrl, origin, timestep, sigma, None, seed=100, repeats=3)
    assert scheduler.step_index == index
    same_bytes(torch.random.get_rng_state(), rng)
    assert len(calls) == 3 and len(trace['recurrence_passes']) == 3
    expected = origin
    variance = float(sigma)**2 - float(scheduler.sigmas[index+1])**2
    for number, entry in enumerate(trace['recurrence_passes']):
        same_bytes(calls[number], expected)
        guided = torch.where(mask.bool(), .75*expected, expected)
        assert entry['spatial_before'] == float(expected.square().sum())
        assert entry['spatial_after'] == float(guided.square().sum())
        sample = copy(scheduler).step(evaluate(guided, timestep, sigma)[0], timestep, guided).prev_sample
        if number < 2:
            assert entry['renoise_variance'] == variance
            noise = torch.randn(origin.shape, generator=torch.Generator().manual_seed(entry['noise_seed']))
            expected = torch.where(mask.bool(), sample + variance**.5 * noise, origin)
        else:
            assert 'noise_seed' not in entry
            same_bytes(moved, guided)
    replay, _ = recurrent_spatial_step(ctrl, origin, timestep, sigma, None, seed=100, repeats=3)
    changed, _ = recurrent_spatial_step(ctrl, origin, timestep, sigma, None, seed=101, repeats=3)
    same_bytes(moved, replay)
    assert not torch.equal(moved, changed)
    final = scheduler.step(evaluate(moved, timestep, sigma)[0], timestep, moved).prev_sample
    assert scheduler.step_index == index+1
    same_bytes(final, sample)

    shape = (1,4,256,256)
    sample = torch.zeros(shape)
    large_mask = torch.zeros((1,1,256,256), dtype=torch.bool)
    large_mask[..., :128] = True
    returned = renoise(sample, torch.full(shape, -0.), large_mask, variance,
                       torch.Generator().manual_seed(7))
    inside = large_mask.expand_as(sample)
    assert abs(float(returned[inside].var()) / variance - 1) < .02
    same_bytes(returned[~inside], torch.full_like(returned[~inside], -0.))


def test_references(root):
    from analyze_official_rg import SEEDS, T4A, Z1N, validate_official_references
    from prepare_t4_targets import read

    manifest = read(root / 'cases.json')
    assert manifest['official_rg_groups'] == list(OFFICIAL_RG_GROUPS)
    assert len(manifest['cases']) * len(SEEDS) * len(OFFICIAL_RG_GROUPS) == 30
    for case in manifest['cases']:
        _, t4a, _, z1n = validate_official_references(root, case)
        for seed in SEEDS:
            pose = fixed_rgb_target(t4a / f'seed{seed}/target_input.png')
            digest = hashlib.sha256(pose.contiguous().numpy().tobytes()).hexdigest()
            expected = [dict(step=step, sha256=digest) for step in range(1,101)]
            for origin, label in ((t4a,T4A),(z1n,Z1N)):
                folder = origin / 'observations' / f'{label}_seed{seed}'
                assert read(folder / 'fixed_target_hashes.json') == expected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path)
    args = parser.parse_args()
    assert [g['steps'] for g in OFFICIAL_RG_GROUPS.values()] == [
        tuple(range(1,51)), tuple(range(6,51)), tuple(range(1,51)), EVERY5, EVERY5]
    test_official_adamw()
    test_normalized_adam_input()
    test_recurrence()
    test_normalized_gradients()
    test_shared_depth_forward()
    if args.batch is not None:
        test_references(args.batch.resolve())
    print('ALL PASSED')
