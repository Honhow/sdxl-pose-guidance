"""Exercise Pose2D labels, conditioning, checkpoint and generation APIs on CPU."""

from functools import wraps
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import sys
from unittest.mock import patch

import numpy as np
from PIL import Image
import torch
from torch import nn

from prepare_bone3d_data import PROJECT, SIZE
sys.path.insert(0, str(PROJECT))

from train_readout_bone3d import Extractor, pixel_mask
from train_readout_pose2d import target_tensor
import model
from aggregation_network import AggregationNetwork
from hybrik_service import render_pose
from kp25d_v2_data import similarity
from pose2d_data import FULL_BOX, FaceProjection, pose_raster, training_box, transform_openpose
from readout_pose2d import GRID, head_config, make_head, sparse_loss, sparse_sums, sparse_weights, verify_checkpoint
from run_case import EVERY5, T4_GROUPS
from run_case_pose2d import T4A


def test_labels():
    points = np.column_stack((np.linspace(110, 511, 18), np.linspace(75, 827, 18)))
    points[13] = (-20., 700.)
    original = [point.tolist() for point in points]
    original[13] = None
    expected = render_pose(original)
    actual = pose_raster(points)
    assert actual.tobytes() == expected.tobytes()
    target = target_tensor(points)
    assert torch.equal(target, torch.from_numpy(expected.copy()).permute(2, 0, 1)[None] - .5)
    assert tuple(target.shape) == (1, 3, GRID, GRID)
    assert -.5 <= target.min() < target.max() <= .5
    mirror = similarity(True, 0., 1.)
    flipped = transform_openpose(points, True, mirror, 0.)
    np.testing.assert_allclose(flipped[2], (SIZE - points[5, 0], points[5, 1]))
    np.testing.assert_allclose(transform_openpose(flipped, True, mirror, 0.), points, atol=1e-10)
    rotated = similarity(False, 23., .83)
    translated = transform_openpose(points, False, rotated, np.array([.1, -.2]))
    np.testing.assert_allclose(translated, (points - SIZE / 2) @ rotated.T + [614.4, 307.2])


def test_face_projection():
    projector = FaceProjection.__new__(FaceProjection)
    projector.rest = np.tile([1., 2., 3.], (24, 1))
    projector.rest_blend = np.zeros((24, 3, 10))
    projector.template = np.arange(15, dtype=float).reshape(5, 3)
    projector.shape = np.zeros((5, 3, 10))
    projector.pose = np.zeros((5, 3, 207))
    projector.weights = np.full((5, 24), 1. / 24)
    rotations = np.repeat(np.eye(3)[None], 24, axis=0)
    np.testing.assert_allclose(projector.vertices(np.zeros(10), rotations), projector.template)
    rotations[0] = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
    pelvis = projector.rest[0]
    np.testing.assert_allclose(projector.vertices(np.zeros(10), rotations),
                               (projector.template - pelvis) @ rotations[0].T + pelvis)


def test_conditioning():
    class ConditioningPipe:
        def _encode_vae_image(self, rgb, generator):
            return rgb[:, :1, ::8, ::8].repeat(1, 4, 1, 1).clone()

        def prepare_mask_latents(self, binary, known, *args):
            self.known = known
            return binary[:, :, ::8, ::8], self._encode_vae_image(known, None)

    extractor = Extractor.__new__(Extractor)
    extractor.pipe = ConditioningPipe()
    extractor.device = torch.device('cpu')
    extractor.rgb = lambda image: torch.from_numpy(np.array(image)).permute(2, 0, 1)[None].float() / 127.5 - 1.
    clean = Image.new('RGB', (SIZE, SIZE), (255, 64, 31))
    rectangle = (128, 128, 640, 640)
    for variant, box in (('P2b', rectangle), ('P2b', FULL_BOX), ('P2f', rectangle)):
        effective = training_box(variant, box)
        hole = pixel_mask(effective)
        z, noise, mask, _ = extractor.latents(clean, hole, 123)
        assert torch.equal(mask[0, 0].bool(), torch.from_numpy(hole[::8, ::8].copy()))
        expected = 512**2 if variant == 'P2b' and box == rectangle else SIZE**2
        assert int(hole.sum()) == expected
        selected = torch.from_numpy(hole)
        assert torch.count_nonzero(extractor.pipe.known[..., selected]) == 0
        assert torch.count_nonzero(extractor.pipe.known[..., ~selected]) == 3 * (SIZE**2 - expected)
        assert torch.count_nonzero(z) and torch.count_nonzero(noise)
    _, _, _, first = extractor.latents(clean, pixel_mask(FULL_BOX), 123)
    _, _, _, second = extractor.latents(Image.new('RGB', clean.size, (31, 254, 64)), pixel_mask(FULL_BOX), 123)
    assert torch.equal(first, second)


def test_sparse_loss():
    target = torch.tensor([-.5, .5, -.5, .25, .125, .375]).view(2, 3, 1, 1)
    predicted = torch.zeros_like(target, requires_grad=True)
    error = (predicted - target).square()
    ink = target != -.5
    expected = .5 * (error[ink].mean() + error[~ink].mean())
    torch.testing.assert_close(sparse_loss(predicted, target), expected)
    weights = sparse_weights(int(ink.sum()), int((~ink).sum()))
    terms = [sum(s * w for s, w in zip(sparse_sums(pred, label), weights))
             for pred, label in zip(predicted.split(1), target.split(1))]
    torch.testing.assert_close(sum(terms), expected)
    torch.testing.assert_close(torch.autograd.grad(sum(terms), predicted)[0],
                               torch.autograd.grad(expected, predicted)[0])
    assert sparse_loss(torch.zeros(2), torch.full((2,), -.5)) == .25


class CPUAggregation(AggregationNetwork):
    @wraps(AggregationNetwork.__init__)
    def __init__(self, *args, **kwargs):
        kwargs['device'] = 'cpu'
        super().__init__(*args, **kwargs)


def test_generation_load(tmp):
    module = nn.Conv2d(9, 8, kernel_size=1)
    unet = SimpleNamespace(
        up_blocks=[SimpleNamespace(resnets=[SimpleNamespace(conv2=module)])],
        config=SimpleNamespace(in_channels=9, _name_or_path='/model/snapshots/test'),
        dtype=torch.float32, time_proj=lambda timestep: timestep[:, None].expand(-1, 1280),
        time_embedding=lambda time, conditions: time)
    pipe = SimpleNamespace(unet=unet, scheduler=SimpleNamespace(scale_model_input=lambda z, t: z),
                           _colour_unet_original_forward=lambda x, *a, **k: (module(x)[:, :4],))
    official = tmp / 'official.pt'
    old = dict(idxs=[0], dims=[8], projection_dim=32, save_timestep=[0], num_timesteps=1000, use_emb=True,
               aggregation_kwargs=dict(use_output_head=True, bottleneck_sequential=False, num_norm_groups=1))
    torch.save(dict(config=old, aggregation_network=make_head(old, 'cpu').state_dict()), official)
    config = head_config(official, unet)
    assert config['aggregation_kwargs']['output_head_act'] is True
    for variant in ('P2b', 'P2f'):
        learned = tmp / f'{variant}.pt'
        torch.save(dict(config=config, variant=variant, aggregation_network=make_head(config, 'cpu').state_dict()), learned)
        verify_checkpoint(learned, official, unet, variant)
        with patch.object(model, 'AggregationNetwork', CPUAggregation):
            reference, hooks, reference_spec = model.load_head(official, pipe)
            head, shared, spec = model.load_head(learned, pipe, shared_hooks=hooks)
        try:
            assert shared is hooks and spec['use_emb'] == reference_spec['use_emb'] and spec['idxs'] == reference_spec['idxs']
            assert not torch.equal(head.output_head[0].weight, reference.output_head[0].weight)
            latent = torch.randn(1, 4, 8, 8, requires_grad=True)
            eps, pred = model.forward(pipe, latent, torch.tensor(5.), torch.ones(2, 1, 8, 8),
                                      torch.zeros(2, 4, 8, 8), torch.zeros(2, 1, 1), {},
                                      hooks, head, use_emb=spec['use_emb'])
            assert eps.shape == latent.shape and pred.shape == (2, 3, GRID, GRID)
            assert isinstance(head.output_head[-1], nn.Tanh)
            loss = model.spatial_loss(pred, torch.full((1, 3, GRID, GRID), -.5))
            gradient, = torch.autograd.grad(loss, latent)
            assert torch.isfinite(gradient).all() and torch.count_nonzero(gradient)
        finally:
            hooks.close()
    assert T4_GROUPS[T4A] == ('spatial', 'reciprocal', EVERY5, 1, False)


if __name__ == '__main__':
    torch.set_num_threads(2)
    torch.manual_seed(17)
    batch_root = PROJECT.parent
    workspace_tmp = batch_root / 'agent/tmp'
    scratch = workspace_tmp if workspace_tmp.is_dir() else Path(os.environ['TMPDIR'])
    with tempfile.TemporaryDirectory(dir=scratch, prefix='pose2d_cpu_') as folder:
        test_labels()
        test_face_projection()
        test_conditioning()
        test_sparse_loss()
        test_generation_load(Path(folder))
    print('ALL PASSED')
