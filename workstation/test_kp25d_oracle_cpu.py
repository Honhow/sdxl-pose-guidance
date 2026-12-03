"""CPU checks for real-case label conversions, T4a doses and O1 AdamW parity."""

import argparse
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from kp25d_oracle_batch import PROJECT
from common import read_json
from kp25d_oracle import CASES, GRID, RECIPES, SIZE, bone_angles, hidden_joints, target_points
from readout_kp25d import gaussian_heatmaps
from readout_kp25d_v2 import decode_maps, kp25d_v2_loss
from run_case import OFFICIAL_RG_GROUPS, T4_GROUPS
from spatial_update import install, masked_adamw_step, rms_candidate


def round_trip(points, hidden):
    p = torch.tensor(points)[None]
    weights = torch.tensor(hidden)[None]
    heat = gaussian_heatmaps(p, 2.)
    depth = p[..., 2, None, None].expand_as(heat)
    maps = torch.cat((heat.clamp_min(1e-30).log(), depth), dim=1)
    decoded, _ = decode_maps(maps)
    on_canvas = ((p[..., :2] >= 0) & (p[..., :2] < 1)).all(-1)
    error = ((decoded[..., :2] - p[..., :2]) * GRID).norm(dim=-1)[on_canvas].max()
    assert float(error) < 1., float(error)
    torch.testing.assert_close(decoded[..., 2], p[..., 2], atol=5e-7, rtol=0)
    config = dict(xy_weight=1., depth_weight=1., hidden_weight=2., heatmap_weight=.1, sigma=2.)
    perturbed = (maps + .01 * torch.randn_like(maps)).requires_grad_(True)
    loss = kp25d_v2_loss(perturbed, p, weights, config)
    gradient, = torch.autograd.grad(loss, perturbed)
    assert torch.isfinite(gradient).all() and gradient.abs().max() > 0
    print(f'Maximum teacher heatmap round-trip error {float(error):.6f} grid pixels', flush=True)


def check_label(label, box):
    points, joints = target_points(label)
    root = np.asarray(label['root'])
    focal = np.asarray(label['focal'])
    camera = joints + root
    uv = camera[:, :2] / camera[:, 2:] * focal + label['principal']
    np.testing.assert_allclose(points[:, :2] * SIZE, uv, atol=.02, rtol=0)
    # EFT's weak-perspective factor is camera_scale * bbox_width / 2 * crop_scale.
    # Express the HybrIK horizontal focal / root depth in the same factorization.
    camera_scale, box_width, crop_scale = (2 * focal[0] / (200 * 2.5 * root[2]), 200., 2.5)
    expected_z = (camera[:, 2] - camera[0, 2]) * camera_scale * box_width / 2 * crop_scale / SIZE
    np.testing.assert_allclose(points[:, 2], expected_z, atol=1e-7, rtol=0)
    assert points[0, 2] == 0.
    hidden = hidden_joints(points, box)
    assert 0 < hidden.sum() < 24
    assert bone_angles(joints, joints, hidden)['hybrik_to_oracle_deg'] < 1e-5
    round_trip(points, hidden)
    return points, hidden


def check_updates():
    t4 = T4_GROUPS['T4a_fixed_every5']
    o1 = OFFICIAL_RG_GROUPS['O1_t4a_official']
    for label, recipe in RECIPES.items():
        protocol = recipe.protocol()
        if label in ('K25oRG', 'T4oRG_off'):
            assert (recipe.schedule, recipe.steps, protocol['updates_per_step']) == (o1['schedule'], o1['steps'], o1['repeats'])
            assert [step - 1 for step in recipe.steps] == list(range(50))
            assert protocol['adamw'] == dict(lr=.02, weight_decay=0., betas=[.9, .999],
                                            eps=1e-8, fresh_each_step=True)
            assert protocol['nominal_total'] == 1.
        else:
            assert (recipe.schedule, recipe.steps) == t4[1:3]
        assert not protocol['direct'] and not protocol['nrdf']
    assert math.isclose(RECIPES['K25ot1'].protocol()['nominal_total'], 1.)
    assert round(RECIPES['K25ot1'].scale, 3) == 1.707
    assert round(RECIPES['K25o'].protocol()['nominal_total'], 3) == .586

    class Official:
        def spatial_step(self, *_):
            raise AssertionError('Expected O1 path')

        def evaluate(self, latent, *args):
            return None, latent.repeat(2, 3, 1, 1), None

    install(Official)
    ctrl = Official()
    ctrl.common = {'mask': torch.tensor([[[[1., 0.], [1., 1.]]]])}
    ctrl.spatial_optimizer, ctrl.spatial_step_size, ctrl.spatial_schedule = 'official_adamw', .02, o1['schedule']
    ctrl.pipe = SimpleNamespace(scheduler=SimpleNamespace(step_index=0))
    origin = torch.tensor([[[[.25, -0.], [.5, -1.]]]])
    target = torch.full((1, 3, 2, 2), .125)
    for index in (0, 1, 49):
        ctrl.pipe.scheduler.step_index = index
        official, details = ctrl.spatial_step(origin, torch.tensor(991 - 10 * index), 1., target)
        value = origin.clone().requires_grad_()
        expected_grad = 2 * (value.detach() - .125) / value.numel() * 2
        from unittest.mock import patch
        original_adamw = torch.optim.AdamW
        parameter_groups = []

        def capture(*args, **kwargs):
            optimizer = original_adamw(*args, **kwargs)
            parameter_groups.extend(optimizer.param_groups)
            assert not optimizer.state
            return optimizer

        with patch.object(torch.optim, 'AdamW', capture):
            kp, _ = masked_adamw_step(value, origin, expected_grad, ctrl.common['mask'], RECIPES['K25oRG'].step_size(index+1))
        assert len(parameter_groups) == 1
        group = parameter_groups[0]
        assert (group['lr'], group['weight_decay'], group['betas'], group['eps']) == (.02, 0., (.9, .999), 1e-8)
        assert details['optimizer_steps'] == 1
        torch.testing.assert_close(kp, official, rtol=0, atol=0)
        known = ~ctrl.common['mask'].bool()
        assert torch.equal(kp[known].view(torch.uint8), origin[known].view(torch.uint8))
    for label in ('K25o', 'K25ot1'):
        dose = RECIPES[label].step_size(5)
        result, _ = rms_candidate(origin, expected_grad, ctrl.common['mask'], dose)
        assert math.isclose(float((result-origin)[~known].square().mean().sqrt()), dose, abs_tol=1e-7)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--case-labels', type=Path)
    source.add_argument('--targets', type=Path)
    parser.add_argument('--case', choices=CASES)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(0)
    check_updates()
    for case in (args.case,) if args.case else CASES:
        if args.targets:
            folder = args.targets / case
            teacher = read_json(folder / 'teacher.json')
            assert teacher['nrdf'] is False and teacher['source_step'] == 0
            points, hidden = check_label(teacher['label_on_canvas'], teacher['mask_box'])
            with np.load(folder / 'joints.npz', allow_pickle=False) as archive:
                np.testing.assert_array_equal(points, archive['kp25d'])
                np.testing.assert_array_equal(hidden, archive['hidden'])
        else:
            row, = (row for row in read_json(args.case_labels) if row['case'] == case)
            check_label(row['label'], row['box'])
    print('ALL PASSED', flush=True)


if __name__ == '__main__':
    main()
