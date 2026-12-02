"""CPU checks for EFT targets, aggregation, evaluation, and checkpoint loading."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from PIL import Image
import torch

from kp25d_data import eft_points, hidden_joints
from evaluate_kp25d import PixelMetrics, case_figures, comparison_rows
from model import Features, forward
from prepare_bone3d_data import CASES, PARENTS, SIZE, eft_record
from readout_bone3d import angle_deg
from readout_kp25d import (CHANNELS, DEPTH_WEIGHT, FORMAT, GRID, HEATMAP_WEIGHT, JOINTS, SIGMA, SOFT_ARGMAX_POWER,
                           KP25DHead, bone_directions, decode_maps, gaussian_heatmaps, grid_centers,
                           inpaint_features, kp25d_loss, load_kp25d_head, predict_captured)
from test_readout_bone3d_cpu import FakeUNet, must_fail, test_swap
from train_readout_bone3d import save_checkpoint


def fixture():
    rng = np.random.default_rng(55)
    xyz = np.empty((JOINTS, 3))
    xyz[0] = [0.015, -.035, .63]
    for child, parent in enumerate(PARENTS[1:], 1):
        xyz[child] = xyz[parent] + rng.uniform(-.17, .17, 3)
    camera, center, side = np.array([1.47, .065, -.023]), np.array([315, 222]), 278.5
    # Independent weak-perspective projection of all three coordinates.
    pixel_xyz = xyz * camera[0] * side / 2
    uv = pixel_xyz[:, :2] + center + camera[1:] * side / 2
    row = eft_record('mpii', 'fixture:1', 'fixture.jpg', Path('fixture.jpg'),
                     (xyz, uv, np.ones(18), camera, center, side))
    projected_z = (pixel_xyz[:, 2] - pixel_xyz[0, 2]) * row['scale'][0] / SIZE
    np.testing.assert_allclose(eft_points(row)[:, 2], projected_z, atol=1e-12)
    return row


def noiseless_maps(points):
    heat = gaussian_heatmaps(points)
    depth = points[..., 2, None, None].expand_as(heat) * (heat > 0)
    return torch.cat((heat, depth), dim=1)


def test_round_trip(rows):
    points = torch.tensor(np.stack([eft_points(row) for row in rows]), dtype=torch.float32)
    expected = torch.tensor([row['label']['directions'] for row in rows], dtype=points.dtype)
    decoded = decode_maps(noiseless_maps(points))
    max_error = float(angle_deg(bone_directions(decoded), expected).max())
    assert max_error < 1, f'Noiseless EFT bone round trip: {max_error:.6f} deg'
    torch.testing.assert_close(decoded, points, atol=.00015, rtol=0)
    return max_error


def test_loss_and_depth(row):
    points = torch.tensor(eft_points(row), dtype=torch.float32)[None]
    maps = noiseless_maps(points)
    heat, depth = maps.split(JOINTS, dim=1)
    hidden = torch.zeros((1, JOINTS), dtype=torch.bool)
    hidden[0, 1] = True
    config = dict(sigma=SIGMA, heatmap_weight=HEATMAP_WEIGHT, depth_weight=DEPTH_WEIGHT, hidden_weight=2.)
    torch.testing.assert_close(kp25d_loss(maps, points, hidden, config), torch.tensor(0.))
    erroneous_depth = depth + (heat == 0) * 10
    torch.testing.assert_close(kp25d_loss(torch.cat((heat, erroneous_depth), dim=1), points, hidden, config),
                               torch.tensor(0.))
    for joint, weight in ((1, 2), (2, 1)):
        bad_maps = maps.clone()
        bad_maps[:, joint] += .5
        bad_maps[:, JOINTS + joint] += .125
        expected = (.25 * HEATMAP_WEIGHT + .125 * DEPTH_WEIGHT) * weight / (JOINTS + 1)
        torch.testing.assert_close(kp25d_loss(bad_maps, points, hidden, config), torch.tensor(expected))
    axis = grid_centers(points)
    depth = depth + .5 * axis[None, :] - .3 * axis[:, None]
    decoded = decode_maps(torch.cat((heat, depth), dim=1))
    x, y, _ = decoded.unbind(-1)
    bias = .5 * x - .3 * y
    torch.testing.assert_close(decoded[..., 2], points[..., 2] + bias - bias[..., :1], atol=1e-6, rtol=0)
    np.testing.assert_array_equal(hidden_joints([[0, 0], [4, 4], [5, 4]], (0, 0, 5, 5)), [True, True, False])


def test_model(scratch):
    torch.manual_seed(23)
    unet = FakeUNet().eval().requires_grad_(False)
    pipe = SimpleNamespace(unet=unet, _colour_unet_original_forward=unet,
                           scheduler=SimpleNamespace(scale_model_input=lambda z, t: z / (1 + t.square()).sqrt()))
    config = dict(format=FORMAT, parents=PARENTS.tolist(), grid=GRID, use_emb=True, idxs=[0, 1], dims=[4, 8],
                  projection_dim=16, save_timestep=[0], num_timesteps=1000, model_snapshot='fixture',
                  soft_argmax_power=SOFT_ARGMAX_POWER,
                  aggregation_kwargs=dict(use_output_head=True, output_head_channels=CHANNELS, output_head_act=False,
                                          bottleneck_sequential=False, num_norm_groups=4))
    hooks = Features(unet)
    try:
        z, masked = (torch.randn(1, 4, 12, 12) for _ in range(2))
        mask = torch.zeros((1, 1, 12, 12))
        mask[:, :, 2:9, 3:10] = 1
        time = torch.tensor(11.)
        context, extra = torch.tensor([[[0.]], [[.5]]]), dict(text_embeds=torch.tensor([[0.], [.75]]))
        head = KP25DHead(config, 'cpu')
        captured = []
        forward(pipe, z, time, mask.repeat(2, 1, 1, 1), masked.repeat(2, 1, 1, 1), context, extra,
                hooks=hooks, feature_sink=lambda: captured.append(predict_captured(pipe, hooks, head, time)))
        expected_input = unet.last.clone()
        x, emb = inpaint_features(pipe, hooks, z, time, mask, masked, context[1:2],
                                  {key: value[1:2] for key, value in extra.items()})
        torch.testing.assert_close(unet.last, expected_input, atol=0, rtol=0)
        assert x.shape == (1, 12, GRID, GRID)
        maps = head(x, emb)
        assert maps.shape == (1, CHANNELS, GRID, GRID) and maps.dtype == torch.float32
        torch.testing.assert_close(head.decode(maps), captured[0], atol=0, rtol=0)
        assert not torch.allclose(head(x, emb + .25), maps)
        hidden = torch.zeros((1, JOINTS), dtype=torch.bool)
        options = dict(sigma=SIGMA, heatmap_weight=HEATMAP_WEIGHT, depth_weight=DEPTH_WEIGHT, hidden_weight=2.)
        kp25d_loss(maps, torch.as_tensor(eft_points(fixture()), dtype=torch.float32)[None], hidden, options).backward()
        assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in head.parameters())
        assert all(p.grad is None for p in unet.parameters())
        checkpoint = scratch / 'head.pt'
        payload = dict(config=config, head=head.state_dict(), fixed_pose=bone_directions(captured[0]).detach())
        save_checkpoint(checkpoint, payload)
        restored, shared, restored_config, fixed = load_kp25d_head(checkpoint, pipe, shared_hooks=hooks)
        assert shared is hooks and restored_config == config and fixed.shape == (1, 23, 3)
        torch.testing.assert_close(restored(x, emb), maps, atol=0, rtol=0)
        save_checkpoint(checkpoint, dict(payload, config=dict(config, dims=[8, 4])))
        must_fail(lambda: load_kp25d_head(checkpoint, pipe, shared_hooks=hooks))
        assert len(hooks.handles) == 2
    finally:
        hooks.close()


def test_evaluation(scratch, row):
    points = torch.tensor(eft_points(row), dtype=torch.float32)[None]
    uv = np.asarray(row['label']['uv'])
    box = (0, 0, 600, SIZE)
    metrics = PixelMetrics()
    metrics.add('rectangular', 5, '40%-100%', points, uv, box)
    assert sum(item['joints'] for item in metrics.rows() if item['area_bin'] == 'all_areas') == JOINTS
    assert all(item['mean_px'] < .001 for item in metrics.rows())
    old_csv = scratch / 'old.csv'
    base = dict(mode='rectangular', target='EFT', step=5, area_bin='all_areas', scope='hidden',
                mean_deg=31., fixed_mean_deg=39., bones=100)
    teacher = dict(base, mode='hybrik_clean_rectangular', step=0, mean_deg=13., bones=98)
    with old_csv.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(base))
        writer.writeheader()
        writer.writerows([base, teacher])
    rows = comparison_rows([dict(base, mean_deg=22.), teacher], old_csv)
    assert rows[0]['kp25d_mean_deg'] == 22. and rows[0]['bone3d_mean_deg'] == 31.
    assert rows[0]['hybrik_clean_mean_deg'] == 13. and rows[0]['hybrik_clean_bones'] == 98
    must_fail(lambda: comparison_rows([dict(base, bones=101), teacher], old_csv))
    image = Image.new('RGB', (SIZE, SIZE), 'black')
    heat = gaussian_heatmaps(points)[0].numpy()
    fixture_cases = [(dict(case=case, label=row['label'], box=box), image, image,
                      {step: (heat, uv) for step in (5, 30, 50)}) for case in CASES[:3]]
    case_figures(fixture_cases, scratch)
    for filename in ('case_skeletons.png', 'case_hidden_heatmaps.png'):
        with Image.open(scratch / filename) as figure:
            assert figure.size == (1152, 1242)
            assert np.asarray(figure)[30:414, 384:768].max() > 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tmp-dir', type=Path)
    args = parser.parse_args()
    scratch_base = args.tmp_dir
    if scratch_base is None:
        script_dir = Path(__file__).resolve().parent
        scratch_base = script_dir.parent / 'agent/tmp' if script_dir.name == 'workstation' else script_dir / 'tmp'
    scratch_base.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    row = fixture()
    print(f'Noiseless EFT bone round trip: {test_round_trip([row]):.6f} deg max')
    test_loss_and_depth(row)
    test_swap()
    with TemporaryDirectory(prefix='kp25d_cpu_', dir=scratch_base) as directory:
        scratch = Path(directory)
        test_model(scratch)
        test_evaluation(scratch, row)
    print('ALL PASSED')
