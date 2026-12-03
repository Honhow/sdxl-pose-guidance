"""CPU regression checks for the KN geometry, ablations and Direct update."""

import math
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent / 'project'
if not PROJECT.is_dir():
    PROJECT = Path(__file__).resolve().parents[1] / 'project'
sys.path[:0] = [str(PROJECT), str(PROJECT / 'runtime')]

import numpy as np
import torch

from geometry import PARENTS
from kn_guidance import RECIPES, hidden_loss, search
from kn_teacher import WEIGHTS, assemble, confidence, fit, from_kp_coordinates, points_in_mask
from kp25d_oracle import EVERY5
from plan import LINE_SCALES, LR
from run_case_sx_pose2d import RECIPES as SX_RECIPES


def recover_pose():
    generator = torch.Generator().manual_seed(74)
    rest = torch.zeros(24, 3, dtype=torch.float64)
    for joint, parent in enumerate(PARENTS[1:], 1):
        direction = torch.randn(3, dtype=rest.dtype, generator=generator)
        rest[joint] = rest[parent] + .23 * direction / direction.norm()
    initial = rest.new_tensor([1, 0, 0, 0]).repeat(24, 1)
    geometry = dict(q24=initial, rest=rest, root=rest.new_tensor([.08, .02, 3.5]),
                    focal=rest.new_tensor([850., 855.]), principal=rest.new_tensor([500., 512.]))
    truth = initial[1:22].clone()
    angle = .22
    axis = torch.linalg.cross(rest[22] - rest[20], rest.new_tensor([0., 1., 0.]))
    truth[19, 0] = math.cos(angle / 2)
    truth[19, 1:] = math.sin(angle / 2) * axis / axis.norm()
    _, uv_truth, xyz_truth, read_truth = assemble(geometry, truth)
    _, _, xyz0, _ = assemble(geometry, initial[1:22])
    hidden = torch.zeros(24, dtype=torch.bool)
    hidden[22] = True
    certainty = torch.ones(24, dtype=rest.dtype)
    def synthetic_prior(body):
        return (body - truth).square().sum()

    fitted, report = fit(geometry, read_truth, certainty, hidden, [19], synthetic_prior)
    xyz = fitted['joints3d_m']
    delta_in = (xyz_truth[22] - xyz0[22]).norm()
    delta_out = (xyz_truth[22] - xyz[22]).norm()
    assert delta_in > .04 and delta_out < .006, (delta_in, delta_out)
    expected_bone = xyz_truth[22] - xyz_truth[20]
    fitted_bone = xyz[22] - xyz[20]
    angle_error = torch.acos(torch.dot(expected_bone, fitted_bone) /
                             (expected_bone.norm() * fitted_bone.norm())).rad2deg()
    assert angle_error < 2., angle_error
    assert torch.equal(fitted['fitted_q24'][[0, 22, 23]], initial[[0, 22, 23]])
    assert torch.max(torch.abs((xyz[1:] - xyz[PARENTS[1:]]).norm(dim=1) -
                               (rest[1:] - rest[PARENTS[1:]]).norm(dim=1))) < 1e-12
    np.testing.assert_allclose(from_kp_coordinates(read_truth.numpy(), geometry['root'].numpy(),
                                                  geometry['focal'].numpy(), geometry['principal'].numpy()),
                               xyz_truth.numpy(), atol=1e-12)
    assert report['weights'] == WEIGHTS and report['before']['nrdf'] > report['after']['nrdf']
    assert all(row['objective_after'] < row['objective_before'] for row in report['history'])
    mask = np.zeros((1024, 1024), bool)
    pixel = uv_truth[22].numpy().astype(int)
    mask[pixel[1], pixel[0]] = True
    assert points_in_mask(uv_truth.numpy(), mask).tolist() == hidden.tolist()
    print(f'Synthetic hidden bone recovery {float(angle_error):.3f} deg')


def test_direct():
    origin = torch.tensor([[[[.25, .75]]]])
    mask = torch.tensor([[[[1., 0.]]]])
    gradient = torch.tensor([[[[1., 8.]]]])
    # The full candidate overshoots, the next candidate satisfies D0's decrease threshold.
    objective = lambda value: float((value[0, 0, 0, 0] - .242).square())
    moved, info = search(origin, gradient, mask, objective(origin), objective)
    assert info['accepted'] and info['lr'] == LR / 2 and len(info['trials']) == 2
    assert torch.equal(moved[..., 1], origin[..., 1])
    stayed, info = search(origin, gradient, mask, 1., lambda _: 1. - 1e-7)
    assert stayed is origin and not info['accepted'] and len(info['trials']) == LINE_SCALES
    assert [row['lr'] for row in info['trials']] == [LR / 2**k for k in range(LINE_SCALES)]

    from readout_kp25d_v2 import decode_maps
    maps = torch.zeros(1, 48, 128, 128, requires_grad=True)
    hidden = torch.zeros(1, 24, dtype=torch.bool)
    hidden[:, 19] = True
    label = torch.full((1, 24, 3), .25)
    config = dict(xy_weight=1., depth_weight=1., hidden_weight=2., heatmap_weight=.1, sigma=2.)
    loss = hidden_loss(maps, label, hidden, config)
    changed = label.clone()
    changed[:, 5] = .87
    assert torch.equal(loss, hidden_loss(maps, changed, hidden, config))
    gradient, = torch.autograd.grad(loss, maps)
    assert gradient[:, [19, 43]].abs().sum() > 0
    assert gradient[:, [5, 29]].abs().sum() == 0
    # Hidden relative depth legitimately flows back to the pelvis depth channel.
    assert gradient[:, 24].abs().sum() > 0
    _, log_prob = decode_maps(maps.detach())
    assert float(confidence(log_prob).max()) < 1e-6
    concentrated = maps.detach().clone()
    concentrated[:, 19, 30, 60] = 30
    assert float(confidence(decode_maps(concentrated)[1])[0, 19]) > .99


def test_recipes():
    protocols = {label: rule.protocol() for label, rule in RECIPES.items()}
    d0, d0k, dk = (protocols[label] for label in ('KN_D0', 'KN_D0k', 'KN_Dk'))
    legacy = SX_RECIPES['D0t1_off'].protocol()
    assert d0['spatial_scale'] == legacy['step_scale']
    assert {str(k): v for k, v in d0['spatial_step_sizes'].items()} == legacy['step_sizes']
    assert d0['rotation_indices'] == list(range(21))
    assert {key for key in d0 if d0[key] != d0k[key]} == {'direct', 'rotation_indices'}
    assert {key for key in dk if dk[key] != d0k[key]} == {
        'spatial_head', 'spatial_scale', 'spatial_step_sizes', 'spatial_total'}
    assert all(recipe['guided_steps'] == list(EVERY5) for recipe in protocols.values())
    for label in ('KN_k25', 'KN_D0', 'KN_D0k'):
        assert math.isclose(protocols[label]['spatial_total'], 1.)
    assert math.isclose(protocols['KN_off']['spatial_total'], .586, abs_tol=.0003)


if __name__ == '__main__':
    torch.set_num_threads(2)
    recover_pose()
    test_direct()
    test_recipes()
    print('ALL PASSED')
