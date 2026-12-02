"""CPU checks for the v2 decoder, supervision, augmentation, and feature paths."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree

import numpy as np
from PIL import Image
import torch

from kp25d_data import eft_points
from kp25d_v2_data import (EDGE_MARGIN, LEFT_RIGHT, MAX_EXPANSION, MIN_EXPANSION, augmented_sample,
                           sample_composition, similarity, transform_image, transform_points)
from kp25d_v2_gpu import owned_gpus
from evaluate_kp25d_v2 import precision_rows, v2_comparison
from model import Features, forward
from prepare_bone3d_data import LIMBS, PARENTS, SIZE, rectangle_options
from readout_bone3d import angle_deg
from readout_kp25d import CHANNELS, GRID, JOINTS, SIGMA, bone_directions, grid_centers
from readout_kp25d_v2 import (FORMAT, KP25DV2Head, decode_maps, inpaint_features, kp25d_v2_loss,
                             load_kp25d_v2_head, predict_captured)
from test_readout_bone3d_cpu import FakeUNet, must_fail, test_swap
from test_readout_kp25d_cpu import fixture
from train_readout_bone3d import save_checkpoint
from train_readout_kp25d_v2 import MEMORY_LIMIT_BYTES, check_training_memory

LOSS = dict(sigma=SIGMA, xy_weight=1., depth_weight=1., heatmap_weight=.1, hidden_weight=2.)


def noiseless_maps(points):
    grid = grid_centers(points)
    x = grid - points[..., 0, None]
    y = grid - points[..., 1, None]
    logits = (x[..., None, :].square() + y[..., :, None].square()) / (-2 * (SIGMA / GRID)**2)
    depth = points[..., 2, None, None].expand_as(logits)
    return torch.cat((logits, depth), dim=1)


def test_roundtrip(row):
    points = eft_points(row)
    target = torch.tensor([row['label']['directions']], dtype=torch.float32)
    pose = torch.tensor(points, dtype=torch.float32)[None]
    decoded, _ = decode_maps(noiseless_maps(pose))
    unaugmented = float(angle_deg(bone_directions(decoded), target).max())
    np.testing.assert_array_equal(LEFT_RIGHT[LEFT_RIGHT], np.arange(JOINTS))
    np.testing.assert_array_equal(PARENTS[LEFT_RIGHT[1:]], LEFT_RIGHT[PARENTS[1:]])
    mirror = similarity(True, 0, 1)
    flipped = transform_points(points, True, mirror)
    for left, right in ((1, 2), (4, 5), (7, 8), (10, 11), (13, 14), (16, 17), (18, 19), (20, 21), (22, 23)):
        np.testing.assert_allclose(flipped[left], [1 - points[right, 0], *points[right, 1:]], atol=1e-14)
    np.testing.assert_allclose(transform_points(flipped, True, mirror), points, atol=1e-14, rtol=0)
    # Independently rotate the original camera-space bone vectors, including x reflection.
    max_augmented = 0.
    for flip in (False, True):
        for angle, scale in ((-30, .7), (19, 1.12), (30, 1.3)):
            matrix = similarity(flip, angle, scale)
            transformed = transform_points(points, flip, matrix)
            pose = torch.tensor(transformed, dtype=torch.float32)[None]
            decoded, _ = decode_maps(noiseless_maps(pose))
            theta = np.deg2rad(angle)
            vectors = target[:, LEFT_RIGHT[1:] - 1].clone() if flip else target.clone()
            x = vectors[..., 0] * (-1 if flip else 1)
            y = vectors[..., 1].clone()
            vectors[..., 0] = np.cos(theta) * x - np.sin(theta) * y
            vectors[..., 1] = np.sin(theta) * x + np.cos(theta) * y
            max_augmented = max(max_augmented, float(angle_deg(bone_directions(decoded), vectors).max()))
            reordered = decoded[0].numpy()[LEFT_RIGHT] if flip else decoded[0].numpy()
            restored = np.column_stack(((reordered[:, :2] - .5) @ np.linalg.inv(matrix).T + .5,
                                        reordered[:, 2] / scale))
            np.testing.assert_allclose(restored, points, atol=1e-5, rtol=0)
    assert unaugmented < 1 and max_augmented < 1, (unaugmented, max_augmented)
    print(f'Bone round trip max: {unaugmented:.6f} deg; augmented: {max_augmented:.6f} deg')


def test_images_and_mask(scratch, row):
    marker = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    y, x = 450, 620
    marker[y - 4:y + 5, x - 4:x + 5] = 255
    image = Image.fromarray(marker)
    canvas = dict(scale=(1, 1), offset=(0, 0))
    mirror = similarity(True, 0, 1)
    np.testing.assert_array_equal(transform_image(transform_image(image, canvas, mirror), canvas, mirror), marker)
    matrix = similarity(True, 27, .81)
    rotated = np.asarray(transform_image(image, canvas, matrix))
    center = np.array([x + .5, y + .5])
    expected = matrix @ (center - SIZE / 2) + SIZE / 2
    yy, xx = np.nonzero(rotated[..., 0] > 127)
    np.testing.assert_allclose([xx.mean() + .5, yy.mean() + .5], expected, atol=.6, rtol=0)

    path = scratch / 'training.png'
    image.save(path)
    row = dict(row, source=str(path))
    assert row['rectangle_feasible'] and rectangle_options(row['label']['uv'])[1]
    rng, augmentation_rng = np.random.default_rng(337), np.random.default_rng(398)
    for _ in range(24):
        clean, points, uv, box, mode = augmented_sample(row, rng, augmentation_rng, black_probability=0)
        np.testing.assert_allclose(points[:, :2] * SIZE, uv)
        assert clean.size == (SIZE, SIZE) and mode != 'all_black'
        inside = ((uv >= box[:2]) & (uv < box[2:])).all(axis=-1)
        assert any(inside[list(limb)].all() for limb in LIMBS)
    _, _, _, box, mode = augmented_sample(row, rng, augmentation_rng, black_probability=1)
    assert box == (0, 0, SIZE, SIZE) and mode == 'all_black'


def test_random_composition(row):
    points = eft_points(row)
    scale, offset = np.asarray(row['scale']), np.asarray(row['offset'])
    source_uv = (points[:, :2] * SIZE - offset) / scale
    other_person = source_uv[0] + [35, 15]
    yy, xx = np.mgrid[:512, :640] + .5
    image = np.zeros((512, 640, 3), dtype=np.uint8)
    for channel, center in ((0, source_uv[0]), (2, other_person)):
        sq = (xx - center[0])**2 + (yy - center[1])**2
        image[..., channel] = np.rint(255 * np.exp(-sq / (2 * 3.5**2)))

    rng = np.random.default_rng(805)
    source_box = np.asarray(row['source_bbox'])
    span = (source_box[2:] - source_box[:2]).max()
    checks = edge_cuts = other_checks = 0
    for edge in (False, True):
        for flip in (False, True):
            for _ in range(6):
                matrix, translation, transformed = sample_composition(row, points, flip, edge, rng, rectangular=True)
                expansion = SIZE / (span * scale[0] * np.linalg.norm(matrix[:, 0]))
                assert MIN_EXPANSION <= expansion <= MAX_EXPANSION
                uv = transformed[:, :2] * SIZE
                outside = ((uv < 0) | (uv >= SIZE)).any(axis=-1)
                if edge:
                    assert min(uv.min(), SIZE - uv.max()) <= EDGE_MARGIN * SIZE + 1e-8
                    edge_cuts += int(outside.any())
                else:
                    assert not outside.any()
                if np.any(np.abs(uv[0] - SIZE / 2) > SIZE / 2 - 25):
                    continue  # The rendered marker needs a margin for its full footprint.
                pixels = np.asarray(transform_image(Image.fromarray(image), row, matrix, translation))
                other_expected = matrix @ (other_person * scale + offset - SIZE / 2) + SIZE / 2 + translation * SIZE
                for channel, expected in ((0, uv[0]), (2, other_expected)):
                    if np.any(np.abs(expected - SIZE / 2) > SIZE / 2 - 25):
                        continue
                    y, x = np.nonzero(pixels[..., channel] > 20)
                    weight = pixels[y, x, channel]
                    actual = np.array([np.average(x + .5, weights=weight), np.average(y + .5, weights=weight)])
                    np.testing.assert_allclose(actual, expected, atol=.7, rtol=0)
                    checks += channel == 0
                    other_checks += channel == 2
    assert checks >= 12 and other_checks >= 8 and edge_cuts > 0


def test_loss(row):
    points = torch.tensor(eft_points(row), dtype=torch.float32)[None]
    maps = noiseless_maps(points)
    hidden = torch.zeros((1, JOINTS), dtype=torch.bool)
    hidden[0, 1] = True
    base = kp25d_v2_loss(maps, points, hidden, LOSS)
    assert abs(float(base)) < 1e-5
    for joint, weight in ((1, 2), (2, 1)):
        changed = maps.clone()
        changed[:, JOINTS + joint] += .125
        delta = kp25d_v2_loss(changed, points, hidden, LOSS) - base
        torch.testing.assert_close(delta, torch.tensor(.125 * weight / (JOINTS + 1)))
    exact, _ = decode_maps(maps)
    shifted = exact.clone()
    shifted[:, 1, :2] += torch.tensor([.125, -.25])
    torch.testing.assert_close(kp25d_v2_loss(maps, shifted, hidden, dict(LOSS, heatmap_weight=0)),
                               torch.tensor((.125 + .25) / (JOINTS + 1)))
    centered = torch.full_like(points, .5)
    centered[..., 2] = 0
    assert kp25d_v2_loss(torch.zeros_like(maps), centered, hidden, LOSS) > .03
    assert kp25d_v2_loss(noiseless_maps(centered), centered, hidden, LOSS) < 1e-5
    _, log_prob = decode_maps(maps)
    torch.testing.assert_close(log_prob.exp().sum(dim=(-1, -2)), torch.ones_like(hidden, dtype=torch.float32))
    axis = grid_centers(points)
    drift = .5 * axis[None, :] - .3 * axis[:, None]
    biased = torch.cat((maps[:, :JOINTS], maps[:, JOINTS:] + drift), dim=1)
    decoded, _ = decode_maps(biased)
    bias = .5 * decoded[..., 0] - .3 * decoded[..., 1]
    torch.testing.assert_close(decoded[..., 2], points[..., 2] + bias - bias[..., :1], atol=1e-6, rtol=0)


def test_off_canvas_loss(row):
    points = torch.tensor(eft_points(row), dtype=torch.float32)[None]
    maps = noiseless_maps(points).requires_grad_()
    clipped = points.clone()
    clipped[0, 1, 0] = -.002  # Its Gaussian would overlap the first columns.
    clipped[0, 2, 1] = 1.
    hidden = torch.ones((1, JOINTS), dtype=torch.bool)
    masked_loss = kp25d_v2_loss(maps, clipped, hidden, LOSS)
    changed = clipped.clone()
    changed[0, 1] = torch.tensor([-2., -3., 4.])
    changed[0, 2] = torch.tensor([.5, 3., -4.])
    torch.testing.assert_close(kp25d_v2_loss(maps, changed, hidden, LOSS), masked_loss, atol=0, rtol=0)
    masked_loss.backward()
    for joint in (1, 2):
        assert torch.count_nonzero(maps.grad[:, [joint, JOINTS + joint]]) == 0
    assert torch.count_nonzero(maps.grad[:, 3]) > 0
    changed[..., 0] = -1
    assert kp25d_v2_loss(maps, changed, hidden, LOSS).item() == 0


def test_gpu_checks(scratch):
    proc = scratch / 'proc'
    for pid, uids in ((101, '1000 1000 1000 1000'), (102, '2000 2000 2000 2000'),
                      (103, '2000 1000 1000 1000')):
        folder = proc / str(pid)
        folder.mkdir(parents=True)
        (folder / 'status').write_text(f'Name:\tpython\nUid:\t{uids}\n', encoding='ascii')
    snapshot = ElementTree.fromstring('''
        <nvidia_smi_log>
          <gpu><uuid>GPU-zero</uuid><processes><process_info><pid>102</pid><type>C</type></process_info>
            <process_info><pid>104</pid><type>C</type></process_info></processes></gpu>
          <gpu><uuid>GPU-one</uuid><processes><process_info><pid>101</pid><type>C</type></process_info></processes></gpu>
          <gpu><uuid>GPU-two</uuid><processes><process_info><pid>103</pid><type>G</type></process_info></processes></gpu>
          <gpu><uuid>GPU-empty</uuid><processes /></gpu>
        </nvidia_smi_log>''')
    assert owned_gpus(snapshot, 1000, proc) == {'GPU-one', 'GPU-two'}
    reserved = MEMORY_LIMIT_BYTES
    record = scratch / 'memory.json'
    with patch.multiple(torch.cuda, max_memory_reserved=lambda: reserved, max_memory_allocated=lambda: reserved - 1024,
                        mem_get_info=lambda: (10**10, 4 * 10**10), get_device_name=lambda: 'simulated'):
        measurement = check_training_memory(record, 3 * 10**10, 4 * 10**10, 2, persist=True)
        assert measurement['peak_reserved_bytes'] == MEMORY_LIMIT_BYTES and not measurement['over_limit']
        assert measurement['minimum_free_mib'] == measurement['peak_reserved_mib'] + 1024
        reserved += 1
        must_fail(lambda: check_training_memory(record, 3 * 10**10, 4 * 10**10, 3))
        measurement = json.loads(record.read_text(encoding='utf-8'))
        assert measurement['over_limit'] and measurement['peak_reserved_bytes'] == MEMORY_LIMIT_BYTES + 1


class FixtureConv2d(torch.nn.Conv2d):
    def forward(self, sample):
        # Older CPU PyTorch builds lack FP16 convolutions. Simulate their I/O dtype.
        return self._conv_forward(sample.float(), self.weight.float(), self.bias.float()).to(sample.dtype)


class PrecisionUNet(FakeUNet):
    def __init__(self):
        super().__init__()
        for resnet in self.up_blocks[0].resnets:
            conv = resnet.conv2
            resnet.conv2 = FixtureConv2d(conv.in_channels, conv.out_channels, 1)

    @property
    def dtype(self):
        return next(self.parameters()).dtype

    def forward(self, sample, timestep, encoder_hidden_states, added_cond_kwargs, return_dict):
        assert sample.dtype == encoder_hidden_states.dtype == added_cond_kwargs['text_embeds'].dtype == self.dtype
        assert timestep.dtype == torch.float32
        return super().forward(sample, timestep, encoder_hidden_states, added_cond_kwargs, return_dict)


def test_model(scratch, row):
    torch.manual_seed(77)
    unet = PrecisionUNet().eval().requires_grad_(False)
    pipe = SimpleNamespace(unet=unet, _colour_unet_original_forward=unet,
                           scheduler=SimpleNamespace(scale_model_input=lambda z, t: z / (1 + t.square()).sqrt()))
    config = dict(format=FORMAT, parents=PARENTS.tolist(), grid=GRID, use_emb=True, idxs=[0, 1], dims=[4, 8],
                  projection_dim=16, save_timestep=[0], num_timesteps=1000, model_snapshot='fixture',
                  residual_blocks=3, residual_width=16, residual_groups=4,
                  aggregation_kwargs=dict(use_output_head=False, bottleneck_sequential=False, num_norm_groups=4))
    z, masked = (torch.randn(1, 4, 12, 12) for _ in range(2))
    mask = torch.zeros(1, 1, 12, 12)
    time = torch.tensor(11.)
    context = torch.tensor([[[0.]], [[.5]]])
    extra = dict(text_embeds=torch.tensor([[0.], [.75]]))
    head = KP25DV2Head(config, 'cpu')
    hooks = Features(unet)
    try:
        captured = []
        forward(pipe, z, time, mask.repeat(2, 1, 1, 1), masked.repeat(2, 1, 1, 1), context, extra,
                hooks=hooks, feature_sink=lambda: captured.append(predict_captured(pipe, hooks, head, time)))
        with torch.no_grad():
            x, emb = inpaint_features(pipe, hooks, z, time, mask, masked, context[1:],
                                      {key: value[1:] for key, value in extra.items()})
        assert x.shape == (1, 12, GRID, GRID)
        maps = head(x, emb)
        assert maps.shape == (1, CHANNELS, GRID, GRID) and maps.dtype == torch.float32
        torch.testing.assert_close(head.decode(maps), captured[0])
        assert not torch.allclose(head(x, emb + .25), maps)
        checkpoint = scratch / 'head.pt'
        payload = dict(config=config, head=head.state_dict(), fixed_pose=bone_directions(captured[0]).detach())
        save_checkpoint(checkpoint, payload)
        restored, shared, restored_config, _ = load_kp25d_v2_head(checkpoint, pipe, shared_hooks=hooks)
        assert shared is hooks and restored_config == config
        torch.testing.assert_close(restored(x, emb), maps, atol=0, rtol=0)
        save_checkpoint(checkpoint, dict(payload, config=dict(config, format='sdxl-inpaint-smpl24-kp25d-v1')))
        must_fail(lambda: load_kp25d_v2_head(checkpoint, pipe, shared_hooks=hooks))

        unet.to(dtype=torch.float16)
        with torch.no_grad():
            x, emb = inpaint_features(pipe, hooks, z, time, mask, masked, context[1:],
                                      {key: value[1:] for key, value in extra.items()})
        assert x.dtype == emb.dtype == torch.float32 and unet.last.dtype == torch.float16
        points = torch.as_tensor(eft_points(row), dtype=torch.float32)[None]
        hidden = torch.zeros((1, JOINTS), dtype=torch.bool)
        kp25d_v2_loss(head(x, emb), points, hidden, LOSS).backward()
        assert head.output[-1].weight.grad.reshape(CHANNELS, -1).abs().sum(dim=1).min() > 0
        assert all(param.grad is None for param in unet.parameters())
    finally:
        hooks.close()


def test_comparison(scratch):
    regression, v1 = scratch / 'regression.csv', scratch / 'v1.csv'
    base = dict(mode='rectangular', target='EFT', step=5, area_bin='all_areas', scope='hidden',
                mean_deg=31., fixed_mean_deg=39., bones=100)
    teacher = dict(base, mode='hybrik_clean_rectangular', step=0, mean_deg=13., bones=98)
    current = [dict(base, mean_deg=22.), teacher]
    with regression.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(base))
        writer.writeheader()
        writer.writerows([base, teacher])
    rows, source = v2_comparison(current, regression, v1)
    assert rows[0]['kp25d_v1_mean_deg'] is None and source['kp25d_v1_status'] == 'missing_csv'
    with v1.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(base))
        writer.writeheader()
        writer.writerows([dict(base, mean_deg=27.), teacher])
    rows, source = v2_comparison(current, regression, v1)
    assert rows[0]['kp25d_v2_mean_deg'] == 22 and rows[0]['kp25d_v1_mean_deg'] == 27
    assert rows[1]['kp25d_v1_mean_deg'] == 27 and source['kp25d_v1_status'] == 'available'
    paired = precision_rows([base], [dict(base, mean_deg=32.)], 'mean_deg', 'bones')
    assert paired[0]['fp16_minus_fp32_mean_deg'] == 1 and paired[0]['bones'] == 100
    must_fail(lambda: precision_rows([base], [dict(base, bones=99)], 'mean_deg', 'bones'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tmp-dir', type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    scratch_base = args.tmp_dir or (here.parent / 'agent/tmp' if here.name == 'workstation' else here / 'tmp')
    scratch_base.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    row = fixture()
    test_roundtrip(row)
    test_loss(row)
    test_off_canvas_loss(row)
    test_random_composition(row)
    test_swap()
    with TemporaryDirectory(prefix='kp25d_v2_cpu_', dir=scratch_base) as directory:
        scratch = Path(directory)
        test_images_and_mask(scratch, row)
        test_gpu_checks(scratch)
        test_model(scratch, row)
        test_comparison(scratch)
    print('ALL PASSED')
