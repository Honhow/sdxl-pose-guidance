"""Verify raster parity, depth convention, P2b protocol, and oracle guidance on CPU."""

import argparse
import math
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import numpy as np
from PIL import Image
import torch
from torch import nn

from prepare_bone3d_data import PROJECT, PARENTS
sys.path.insert(0, str(PROJECT))

from common import digest, read_json
from hybrik_service import render_pose
from kp25d_data import eft_points
from kp25d_oracle import CASES, RECIPES as ORACLE, target_points
from model import Features
from pose2d_data import augmented_pose_sample, pose_raster
from readout_pose2d import head_config, make_head, sparse_loss
from readout_skel25d import (CHANNELS, FORMAT, GRID, RECIPES, STEP_RULE, batch_sparse_weights, bone_errors, channel_sparse_loss,
                            load_head, openpose_depth, raster_depth, sample_depth, training_config)
from run_case_kp25d_oracle import cpu_head_preflight
from run_case_skel25d import SpatialReadout
from skel25d_data import augmented_sample, calibrate, eft_body_depth


def test_raster():
    xy = np.full((18, 2), -20.)
    xyz = np.zeros(18)
    xy[[2, 3, 5, 6]] = ((124, 516), (924, 516), (516, 124), (516, 924))
    xyz[[2, 3, 5, 6]] = (.2, .4, -.2, -.2)
    scaled, ink, owners = raster_depth(xy, xyz, 2.)
    np.testing.assert_array_equal(ink, pose_raster(xy).any(axis=-1))
    assert np.all(scaled[~ink] == 0) and np.all(owners[~ink] == -1)
    assert owners[64, 64] == 6 and scaled[64, 64] < 0
    assert owners[64, 32] == 3
    np.testing.assert_allclose(scaled[64, 32] / 2., .2 + .2 * (259.5 - 124) / 800, atol=.002)
    recovered = sample_depth(scaled, xy[[2, 3, 5, 6]], ink) / 2.
    np.testing.assert_allclose(recovered, xyz[[2, 3, 5, 6]], atol=.002)
    zero, support, _ = raster_depth(xy, np.zeros(18), 1.)
    assert support.any() and not zero.any()
    xy[3] = (-12.8, 705.2)
    _, inside, _ = raster_depth(xy, xyz, 2., clip_joints=False)
    np.testing.assert_array_equal(inside, render_pose(xy.tolist()).any(axis=-1))


def test_convention_and_augmentation(tmp):
    rng = np.random.default_rng(42)
    values = rng.normal(0, .1, (24, 3))
    values -= values[:1]
    offs = values[1:] - values[PARENTS[1:]]
    lengths = np.linalg.norm(offs, axis=1)
    uv = rng.uniform(260, 730, (24, 2))
    label = dict(directions=offs / lengths[:, None], lengths=lengths, uv=uv, root=[0., 0., 5.],
                 focal=[3000., 3000.], camera=[1.2, 0., 0.])
    path = tmp / 'source.png'
    Image.new('RGB', (1024, 1024), '#a5b42c').save(path)
    row = dict(label=label, source_bbox=[12., 12., 1012., 1012.], scale=[1., 1.], offset=[0., 0.],
               rectangle_feasible=True, source=path)
    eft = eft_points(row)
    np.testing.assert_array_equal(eft_body_depth(label, 600.), eft[:, 2])
    oracle, _ = target_points(label)
    np.testing.assert_allclose(eft, oracle, atol=1e-7)
    depth = openpose_depth(eft[:, 2], np.zeros(5))
    np.testing.assert_allclose(depth, openpose_depth(oracle[:, 2], np.zeros(5)), atol=1e-8)
    assert abs(depth[8] + depth[11]) < 1e-10
    np.testing.assert_allclose(depth[3] - depth[2], eft[19, 2] - eft[17, 2], atol=1e-10)
    row.update(pose2d=rng.uniform(300, 700, (18, 2)), openpose_depth=depth)
    scale = calibrate([row])['scale']
    depth_error, eligible = bone_errors(row['pose2d'], depth, depth, (0, 0, 1024, 1024))
    assert eligible == 12 and float(depth_error.max()) < 2e-6
    input_styles = set()
    for seed in range(8):
        old_image, old_xy, old_box, old_mode = augmented_pose_sample(
            row, np.random.default_rng(seed), np.random.default_rng(seed + 100), .3)
        image, xy, z, box, mode = augmented_sample(
            row, np.random.default_rng(seed), np.random.default_rng(seed + 100), .3)
        assert old_image.tobytes() == image.tobytes() and (old_box, old_mode) == (box, mode)
        np.testing.assert_array_equal(xy, old_xy)
        assert np.max(np.abs(z * scale)) <= .95 + 1e-8
        input_styles.add(mode == 'all_black')
    assert input_styles == {True, False}


def test_sparse_loss():
    prediction = torch.tensor([[[[2., 3., 1.]], [[1., 2., 3.]]]])
    target = torch.tensor([[[[0., 1., 0.]], [[0., 0., 0.]]]])
    # A true zero-depth stroke is foreground, and empty channels use their background term.
    ink = torch.tensor([[[[True, True, False]], [[False, False, False]]]])
    weights = batch_sparse_weights([(target, ink)])
    loss = channel_sparse_loss(prediction, target, ink, weights)
    torch.testing.assert_close(loss, torch.tensor([2.5, 14 / 3]))
    label = torch.tensor([[[[-.5, .2, -.5]]]])
    channel = prediction[:, :1]
    valid = label != -.5
    torch.testing.assert_close(channel_sparse_loss(channel, label, valid, batch_sparse_weights([(label, valid)]))[0],
                               sparse_loss(channel, label))


def test_heads_and_guidance(tmp):
    conv = nn.Conv2d(9, 8, 1)
    unet = SimpleNamespace(up_blocks=[SimpleNamespace(resnets=[SimpleNamespace(conv2=conv)])],
                           config=SimpleNamespace(in_channels=9, _name_or_path='/model/snapshots/test'),
                           device='cpu', dtype=torch.float32,
                           time_proj=lambda timestep: timestep[:, None].expand(-1, 1280),
                           time_embedding=lambda time, conditions: time)
    pipe = SimpleNamespace(unet=unet, scheduler=SimpleNamespace(scale_model_input=lambda z, t: z),
                           _colour_unet_original_forward=lambda x, *a, **k: (conv(x)[:, :4],))
    official = tmp / 'official.pt'
    old = dict(idxs=[0], dims=[8], projection_dim=128, save_timestep=[0], num_timesteps=1000, use_emb=True,
               aggregation_kwargs=dict(use_output_head=True, bottleneck_sequential=False))
    rgb = make_head(old, 'cpu').eval().requires_grad_(False)
    torch.save(dict(config=old, aggregation_network=rgb.state_dict()), official)
    sha = digest(official)
    p2b = head_config(official, unet)
    hooks = Features(unet, [0])
    models = dict(official=(rgb, dict(use_emb=True)), P2b=(rgb, dict(use_emb=True)))
    models['scene'] = (rgb, hooks, dict(use_emb=True))
    try:
        for variant, channels in CHANNELS.items():
            config = training_config(p2b, variant)
            assert training_config(config, variant) == config
            assert dict(config, aggregation_kwargs=dict(config['aggregation_kwargs'], output_head_channels=3)) == p2b
            assert config['aggregation_kwargs']['output_head_channels'] == channels
            path = tmp / f'{variant}.pt'
            depth_config = dict(scale=2.)
            torch.save(dict(config=config, variant=variant, format=FORMAT, depth=depth_config,
                            aggregation_network=make_head(config, 'cpu').state_dict()), path)
            model = load_head(path, variant, pipe, hooks, official, depth_config)
            assert isinstance(model.output_head[-1], nn.Tanh) and all(not p.requires_grad for p in model.parameters())
            models[variant] = (model, dict(use_emb=True))
        assert digest(official) == sha
        assert STEP_RULE == ORACLE['T4o_off']
        assert len(RECIPES) * len(CASES) * 2 == 24
        assert math.isclose(sum(STEP_RULE.step_size(s) for s in STEP_RULE.steps), .5857936507936509)
        mask = torch.zeros(2, 1, 8, 8)
        mask[:, :, :4] = 1
        common = dict(mask=mask, masked_image_latent=torch.zeros(2, 4, 8, 8), context=torch.zeros(2, 1, 1),
                      text_embeds=torch.zeros(2, 1), time_ids=torch.zeros(2, 1))
        xy = np.full((18, 2), 128.)
        zeros = np.zeros((GRID, GRID), np.float32)
        ink = np.ones((GRID, GRID), bool)
        data = dict(depth=zeros, ink=ink, owners=np.zeros_like(zeros, dtype=int), openpose18_px=xy,
                    openpose_z=np.zeros(18), body_depth=zeros, fit=ink, limb_depth=zeros, support=ink)
        target = torch.full((1, 3, GRID, GRID), -.5)
        latent = torch.randn(1, 4, 8, 8)
        for label, recipe in RECIPES.items():
            rules = recipe.protocol()
            for key in ('schedule', 'active_steps', 'optimizer', 'scale', 'nominal_total', 'latent_support', 'nrdf', 'direct'):
                assert rules[key] == STEP_RULE.protocol()[key]
            observer = SpatialReadout(pipe, common, models, hooks, recipe, target, data, 2., (0, 0, 1024, 512))
            updated, aligned, trace = observer.update(latent, torch.tensor(5.), 5)
            assert torch.equal(updated[:, :, 4:], latent[:, :, 4:])
            assert math.isclose(trace['spatial_actual_update_rms'], .2, abs_tol=1e-6)
            assert (trace['rgb_before'] is None) == (label == 'S25a_d')
            assert (trace['depth_before'] is not None) == bool(recipe.depth)
            assert ('depth_pose_gradient_cosine' in trace) == rules['normalize_components']
            with torch.no_grad():
                _, display, depth, stats = observer.observe(updated, torch.tensor(5.), aligned)
            assert display.size == (GRID, GRID)
            assert ('depth_after' in stats) == (label != 'P2bo') == (depth is not None)
    finally:
        hooks.close()


def test_archive(root):
    from kp25d_oracle_batch import folder

    paths = read_json(root / 'checkpoint_sources.json')
    for name in ('P2b', 'kp25d_v2'):
        assert digest(root / 'checkpoints' / f'{name}.pt') == paths[name]['sha256']
    cpu_head_preflight(root / 'checkpoints/kp25d_v2.pt')
    saved = torch.load(root / 'checkpoints/P2b.pt', map_location='cpu', weights_only=True)
    config = read_json(root / 'P2b_config.json')['config']
    assert saved['config'] == config and saved['variant'] == 'P2b'
    make_head(config, 'cpu').load_state_dict(saved['aggregation_network'], strict=True)
    for case in CASES:
        archive = folder(root, 'T4o_off', case)
        protocol = read_json(archive / 'protocol.json')
        assert protocol['recipes']['T4o_off'] == STEP_RULE.protocol()
        assert protocol['head_sha256']['kp25d_v2'] == paths['kp25d_v2']['sha256']
        with np.load(root / 'targets' / case / 'joints.npz', allow_pickle=False) as pack:
            points, xyz = pack['openpose18_px'], pack['kp25d']
        depth = openpose_depth(xyz[:, 2], np.repeat(xyz[15, 2], 5))
        np.testing.assert_allclose(depth[3:5] - depth[2], xyz[[19, 21], 2] - xyz[17, 2], atol=1e-7)
        raster, ink, _ = raster_depth(points, depth, 1., clip_joints=False)
        np.testing.assert_array_equal(ink, render_pose(points.tolist()).any(axis=-1))
        assert np.isfinite(raster).all()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(17)
    workspace_tmp = PROJECT.parent / 'agent/tmp'
    scratch = workspace_tmp if workspace_tmp.is_dir() else Path(os.environ['TMPDIR'])
    with tempfile.TemporaryDirectory(dir=scratch, prefix='skel25d_cpu_') as folder:
        test_raster()
        test_convention_and_augmentation(Path(folder))
        test_sparse_loss()
        test_heads_and_guidance(Path(folder))
    if args.batch:
        test_archive(args.batch.resolve())
    print('ALL PASSED')
