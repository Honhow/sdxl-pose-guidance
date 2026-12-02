"""CPU tests for the isolated Bone3D training and inference contracts."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from PIL import Image
import torch
from torch import nn

from prepare_bone3d_data import (CASES, LIMBS, PARENTS, PROJECT, area_bin, box_area, check_split,
                                 crop_transform, directions, eft_record, feasible_black_probability, hidden_bones,
                                 mixed_box, sample_box, split_eft,
                                 test_annotations as held_out_annotations)
from bone3d_eft import (SMPL_LIMB_JOINTS, SOURCE_JOINTS, coco_image_id, eft_pose, load_fits,
                        projection_report, source_projection_errors)
import sys
sys.path.insert(0, str(PROJECT))
from common import digest, write_json
from evaluate_bone3d import Metrics, donor_match, pose_projection, swap_latents
from model import Features, forward
from readout_bone3d import (FORMAT, GRID, Bone3DHead, angle_deg, cosine_loss, inpaint_features,
                            load_bone3d_head, predict_captured)
from train_readout_bone3d import Extractor, load_dataset, pixel_mask, save_checkpoint


class FakeUNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.up_blocks = nn.ModuleList([nn.Module()])
        self.up_blocks[0].resnets = nn.ModuleList([nn.Module(), nn.Module()])
        self.up_blocks[0].resnets[0].conv2 = nn.Conv2d(9, 4, 1)
        self.up_blocks[0].resnets[1].conv2 = nn.Conv2d(4, 8, 1)
        self.last = None
        self.config = SimpleNamespace(in_channels=9, _name_or_path='fixture')

    @property
    def dtype(self):
        return torch.float32

    @property
    def device(self):
        return torch.device('cpu')

    def time_proj(self, time):
        return time[:, None].expand(-1, 1280)

    def time_embedding(self, time, _):
        return time / 1000

    def forward(self, sample, timestep, encoder_hidden_states, added_cond_kwargs, return_dict):
        self.last = sample.clone()
        x = sample + encoder_hidden_states[:, :1, :1, None] + added_cond_kwargs['text_embeds'][:, :1, None, None]
        for block in self.up_blocks:
            for resnet in block.resnets:
                x = resnet.conv2(x)
        return (x[:, :4],)


def must_fail(fn):
    try:
        fn()
    except (ValueError, RuntimeError):
        return
    raise AssertionError('Expected a rejected configuration')


def test_splits(scratch):
    annotations = [{'id': int(case.split('/')[0][4:]), 'image_id': image,
                    'bbox': [0, 0, 40, 60]} for case, image in zip(CASES, (181906, 79503, 273094, 999))]
    selected = held_out_annotations(annotations)
    assert selected[CASES[0]]['image_id'] == 181906
    must_fail(lambda: held_out_annotations(annotations[:-1]))
    label = dict(directions=[[1, 0, 0]] * 23)
    a = dict(dataset='mpii', sample_id='a', image_id='one.jpg', label=label)
    b = dict(a, sample_id='b')
    c = dict(a, dataset='lspet', sample_id='c')
    test = dict(dataset='coco', sample_id='coco:123', image_id=181906, label=label)
    train, val = split_eft([a, b, c], np.random.default_rng(13), count=1)
    assert (a in train) == (b in train) and len(train) + len(val) == 3
    check_split(train, val, [test])
    must_fail(lambda: check_split([a], [b]))
    must_fail(lambda: check_split([a, a], [c]))
    must_fail(lambda: check_split([a, test], [c]))
    for name, rows in (('train', train), ('validation', val)):
        write_json(scratch / f'{name}.json', rows)
    manifest = dict(split_sample_ids={name: [row['sample_id'] for row in rows]
                                      for name, rows in (('train', train), ('validation', val))},
                    split_sha256={name: digest(scratch / f'{name}.json') for name in ('train', 'validation')})
    write_json(scratch / 'data.json', manifest)
    assert load_dataset(scratch)[1] == train
    write_json(scratch / 'validation.json', [test])
    must_fail(lambda: load_dataset(scratch))


def test_eft_camera(scratch):
    fixture = scratch / 'mini_eft.json'
    rest = np.tile([.5, .25, .4], (24, 1))
    rest[:, 0] += np.arange(24) / 8
    blend = np.zeros((24, 3, 10))
    blend[1, 0, 0] = .125
    rotations = np.repeat(np.eye(3)[None], 24, axis=0)
    rotations[0] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    rotations[1] = [[0, 0, -1], [0, 1, 0], [1, 0, 0]]
    fit = dict(imageName='COCO_val2014_000000181906.jpg', smpltype='smpl',
               parm_pose=rotations.tolist(), parm_shape=[2.] + [0.] * 9, parm_cam=[1.5, .1, -.2],
               bbox_center=[500, 400], bbox_scale=2, joint_validity_openpose18=[1] * 18, annotId=430225)
    write_json(fixture, dict(ver='fixture-v1', data=[fit]))
    version, fits = load_fits(fixture)
    assert version == 'fixture-v1' and coco_image_id(fits[0]['imageName']) == 181906
    result = eft_pose(fits[0], (rest, blend))
    joints, uv = result[:2]
    assert joints.shape == (24, 3) and uv.shape == (24, 2)
    np.testing.assert_allclose(uv[:2], [[670., 435.], [670., 547.5]])
    row = eft_record('coco', 'coco:430225', 181906, 'fixture.jpg', result)
    assert row['source_bbox'] == [300., 200., 700., 600.]
    unit = np.asarray(row['label']['directions'])
    assert unit.shape == (23, 3)
    np.testing.assert_allclose(unit[[0, 3]], [[0, 1, 0], [0, 0, 1]], atol=1e-8)
    for dataset, indices in SOURCE_JOINTS.items():
        points = np.zeros((17, 3))
        points[indices, :2] = uv[SMPL_LIMB_JOINTS]
        points[indices, 2] = 1
        error, flipped = source_projection_errors(dataset, points, result)
        np.testing.assert_allclose(error, 0)
        report = projection_report({dataset: [(error, flipped)]}, {dataset: 1})[dataset]
        assert report['passed'] and report['y_axis'] == 'down' and report['median_eft_crop_px'] == 0
        assert not projection_report({dataset: [(flipped, error)]}, {dataset: 1})[dataset]['passed']


def test_boxes():
    points = np.tile([512., 512.], (24, 1))
    for index, chain in enumerate(LIMBS):
        points[list(chain)] += np.array([[0, 0], [40 * (index - 2), 50], [70 * (index - 2), 100]])
    rng = np.random.default_rng(23)
    all_black, rectangles, large = 0, 0, 0
    for _ in range(2000):
        box, mode = sample_box(points, rng)
        if mode == 'all_black':
            assert box_area(box) == 1. and area_bin(1.) == '100%'
            all_black += 1
        else:
            assert 250 <= box[2] - box[0] == box[3] - box[1] <= 600
            assert min(box) >= 0 and max(box) <= 1024
            hidden = hidden_bones(points, box)
            assert any(all(hidden[i - 1] for i in chain[1:]) for chain in LIMBS)
            rectangles += 1
            large += mode in ('quarter', 'two_limbs')
    assert .26 < all_black / 2000 < .34
    assert .26 < large / rectangles < .34
    rows = [dict(rectangle_feasible=i != 0, label=dict(uv=points)) for i in range(10)]
    probability = feasible_black_probability(rows)
    assert abs(.1 + .9 * probability - .3) < 1e-8
    assert mixed_box(rows[0], rng, probability)[1] == 'all_black'
    scaled, offset = crop_transform(np.array([100., 80., 240., 180.]))
    np.testing.assert_allclose(np.array([170, 130]) * scaled + offset, [512, 512])
    unit, lengths = directions(np.column_stack((np.arange(24), np.arange(24) * 0, np.ones(24))))
    label = dict(root=[0, 0, 1], focal=[2, 3], principal=[5, 7], lengths=lengths)
    np.testing.assert_allclose(pose_projection(unit, label)[:, 0], np.arange(24) * 2 + 5)
    assert PARENTS.shape == (24,)


def test_swap():
    original = torch.zeros(1, 4, 2, 2)
    donor = torch.ones_like(original)
    mask = torch.tensor([[[[0, 1], [1, 0]]]])
    out = swap_latents(original, donor, mask)
    torch.testing.assert_close(out, mask.expand_as(out).float(), rtol=0, atol=0)
    index, common = donor_match(0, np.array([[1, 1], [1, 0], [0, 0]], bool),
                                np.array([1, 1], bool), np.random.default_rng(9))
    assert index == 1 and common.tolist() == [True, False]
    assert donor_match(0, np.ones((2, 2), bool), np.ones(2, bool), np.random.default_rng(10),
                       different_image=np.zeros(2, bool)) == (None, None)
    assert donor_match(0, np.ones((1, 2), bool), np.ones(2, bool), np.random.default_rng(10)) == (None, None)
    metrics = Metrics()
    metrics.add(('latent_swap', 'donor', 5, 'all_areas', 'hidden'), np.array([10., 20.]),
                np.array([30., 0.]), common)
    assert metrics.rows()[0]['mean_deg'] == 10. and metrics.rows()[0]['fixed_mean_deg'] == 30.


def test_model(scratch):
    torch.manual_seed(23)
    unet = FakeUNet().eval().requires_grad_(False)
    def scale(latent, time):
        return latent / (1 + time.square()).sqrt()
    pipe = SimpleNamespace(unet=unet, _colour_unet_original_forward=unet,
                           scheduler=SimpleNamespace(scale_model_input=scale))
    config = dict(format=FORMAT, parents=PARENTS.tolist(), grid=GRID, use_emb=True,
                  idxs=[0, 1], dims=[4, 8], projection_dim=16, save_timestep=[0], num_timesteps=1000,
                  aggregation_kwargs=dict(use_output_head=False, bottleneck_sequential=False, num_norm_groups=4),
                  model_snapshot='fixture')
    hooks = Features(unet)
    try:
        z, masked = (torch.randn(1, 4, 12, 12) for _ in range(2))
        mask = torch.zeros((1, 1, 12, 12))
        mask[:, :, 2:9, 3:10] = 1
        t = torch.tensor(11.)
        context = torch.tensor([[[0.]], [[.5]]])
        extra = dict(text_embeds=torch.tensor([[0.], [.75]]))
        head = Bone3DHead(config, 'cpu')
        captured = []
        _, rgb = forward(pipe, z, t, mask.repeat(2, 1, 1, 1), masked.repeat(2, 1, 1, 1),
                         context, extra, hooks=hooks,
                         feature_sink=lambda: captured.append(predict_captured(pipe, hooks, head, t)))
        assert rgb is None and len(captured) == 1
        canonical_input = unet.last.clone()
        x, emb = inpaint_features(pipe, hooks, z, t, mask, masked,
                                  context[1:2], {key: value[1:2] for key, value in extra.items()})
        pred = head(x, emb)
        torch.testing.assert_close(unet.last, canonical_input, rtol=0, atol=0)
        torch.testing.assert_close(unet.last, torch.cat((scale(z, t), mask, masked), 1), rtol=0, atol=0)
        torch.testing.assert_close(pred, captured[0], rtol=0, atol=0)
        assert pred.shape == (1, 23, 3) and x.shape == (1, 12, GRID, GRID)
        torch.testing.assert_close(pred.norm(dim=-1), torch.ones(1, 23))
        assert not torch.allclose(head(x, emb + .25), pred)
        target = torch.zeros_like(pred)
        target[..., 0] = 1.
        hidden = torch.zeros((1, 23), dtype=torch.bool)
        hidden[0, 1] = True
        flipped = target.clone()
        flipped[:, 1] *= -1
        torch.testing.assert_close(cosine_loss(flipped, target, hidden, 2.), torch.tensor(4 / 24))
        torch.testing.assert_close(angle_deg(flipped, target)[0, 1], torch.tensor(180.))
        cosine_loss(pred, target, hidden).backward()
        assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in head.parameters())
        assert all(p.grad is None for p in unet.parameters())
        checkpoint = scratch / 'head.pt'
        save_checkpoint(checkpoint, dict(config=config, head=head.state_dict()))
        restored, shared, spec = load_bone3d_head(checkpoint, pipe, shared_hooks=hooks)
        assert shared is hooks and spec == config
        torch.testing.assert_close(restored(x, emb), pred)
        save_checkpoint(checkpoint, dict(config=dict(config, dims=[8, 4]), head=head.state_dict()))
        must_fail(lambda: load_bone3d_head(checkpoint, pipe, shared_hooks=hooks))
        assert len(hooks.handles) == 2
        save_checkpoint(checkpoint, dict(config=config, head={}))
        must_fail(lambda: load_bone3d_head(checkpoint, pipe, shared_hooks=hooks))
    finally:
        hooks.close()


def test_conditioning():
    clean = Image.new('RGB', (1024, 1024), 'white')
    observed = []
    def encode(image, generator):
        return image[:, :1, ::8, ::8].expand(-1, 4, -1, -1).clone()
    def prepare(mask, known, batch, height, width, dtype, device, generator, cfg):
        observed.append(known)
        return mask[:, :, ::8, ::8], encode(known, generator)
    pipe = SimpleNamespace(
        unet=FakeUNet(), encode_prompt=lambda *a, **kw: (torch.zeros(1, 1, 1), None, torch.zeros(1, 1), None),
        image_processor=SimpleNamespace(preprocess=lambda image, **kw:
                        torch.from_numpy(np.array(image)).float().permute(2, 0, 1)[None] / 127.5 - 1),
        _encode_vae_image=encode, prepare_mask_latents=prepare)
    ext = Extractor(pipe, None)
    box = (256, 256, 768, 768)
    z, eps, mask, _ = ext.latents(clean, pixel_mask(box), 87)
    same_z, same_eps, black, known = ext.latents(clean, pixel_mask((0, 0, 1024, 1024)), 87)
    assert bool(z.eq(same_z).all()) and bool(eps.eq(same_eps).all())
    assert int(mask.sum()) == 64 ** 2 and bool(black.eq(1).all()) and bool(known.eq(0).all())
    assert observed[0][0, 0, 450, 450] == 0 and observed[0][0, 0, 100, 100] == 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tmp', type=Path, default=None)
    args = parser.parse_args()
    torch.set_num_threads(2)
    if args.tmp is not None:
        directory = args.tmp
    elif (PROJECT.parent / 'agent/tmp').is_dir():
        directory = PROJECT.parent / 'agent/tmp'
    else:
        directory = PROJECT.parent / 'tmp'
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='bone3d_cpu_', dir=directory) as scratch:
        test_splits(Path(scratch))
        test_eft_camera(Path(scratch))
        test_boxes()
        test_swap()
        test_model(Path(scratch))
        test_conditioning()
    print('ALL PASSED')
