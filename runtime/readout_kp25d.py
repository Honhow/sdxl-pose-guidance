"""Time-conditioned SMPL joint heatmaps and pelvis-relative depth on the SDXL grid."""

import inspect

import torch
from torch import nn
from torch.nn import functional as F

from aggregation_network import AggregationNetwork
from geometry import PARENTS
from model import Features
from readout_bone3d import feature_indices, snapshot_identity, spatial_config

FORMAT = 'sdxl-inpaint-smpl24-kp25d-v1'
GRID = 128
JOINTS = 24
CHANNELS = 2 * JOINTS
SIGMA = 2.
HEATMAP_WEIGHT = 100.
DEPTH_WEIGHT = 1.
SOFT_ARGMAX_POWER = 4.


def kp25d_config(spatial_path, unet):
    config = spatial_config(spatial_path, unet)
    config.update(format=FORMAT, grid=GRID, channel_order='SMPL24 heatmaps, SMPL24 depths',
                  sigma=SIGMA, heatmap_weight=HEATMAP_WEIGHT, depth_weight=DEPTH_WEIGHT,
                  soft_argmax_power=SOFT_ARGMAX_POWER, coordinates='canvas fractions, x right / y down / z forward')
    config['aggregation_kwargs'].update(use_output_head=True, output_head_channels=CHANNELS, output_head_act=False)
    return config


class KP25DHead(nn.Module):
    def __init__(self, config, device):
        super().__init__()
        options = config['aggregation_kwargs']
        allowed = set(inspect.signature(AggregationNetwork.__init__).parameters) - {
            'self', 'feature_dims', 'device', 'projection_dim', 'save_timestep', 'num_timesteps'}
        if (config['format'] != FORMAT or config['parents'] != PARENTS.tolist()
                or config['grid'] != GRID or config['use_emb'] is not True
                or config['save_timestep'] != [0] or config['num_timesteps'] != 1000
                or set(options) - allowed or options.get('bottleneck_sequential') is not False
                or options.get('use_output_head') is not True or options.get('output_head_channels') != CHANNELS
                or options.get('output_head_act') is not False):
            raise ValueError('Invalid time-conditioned SMPL kp25d checkpoint configuration')
        self.aggregation = AggregationNetwork(
            feature_dims=config['dims'], device=device, projection_dim=config['projection_dim'],
            save_timestep=config['save_timestep'], num_timesteps=config['num_timesteps'], **options)
        self.soft_argmax_power = config['soft_argmax_power']

    def forward(self, features, embedding):
        return self.aggregation(features.float(), embedding)

    def decode(self, maps):
        return decode_maps(maps, self.soft_argmax_power)


def load_kp25d_head(path, pipe, *, shared_hooks=None, spatial_path=None):
    saved = torch.load(path, map_location='cpu', weights_only=True)
    config = saved['config']
    indices = feature_indices(pipe.unet, config)
    if indices != config['idxs']:
        raise ValueError('Checkpoint must declare its ordered feature layers')
    if spatial_path is not None:
        expected = kp25d_config(spatial_path, pipe.unet)
        if any(config.get(key) != value for key, value in expected.items()):
            raise ValueError('Kp25d checkpoint differs from the pinned Spatial specification')
    if pipe.unet.config.in_channels != 9 or pipe.unet.dtype != torch.float32:
        raise ValueError('Expected the FP32 SDXL inpainting U-Net')
    if config['model_snapshot'] != snapshot_identity(pipe.unet):
        raise ValueError('Kp25d checkpoint belongs to a different U-Net snapshot')
    hooks = Features(pipe.unet, indices) if shared_hooks is None else shared_hooks
    try:
        if len(config['dims']) != len(indices) or hooks.layers != list(zip(indices, config['dims'])):
            raise ValueError('Kp25d checkpoint feature dimensions do not match SDXL hooks')
        head = KP25DHead(config, pipe.unet.device)
        head.load_state_dict(saved['head'], strict=True)
        head.eval().requires_grad_(False)
        fixed = saved['fixed_pose'].to(pipe.unet.device)
    except Exception:
        if shared_hooks is None:
            hooks.close()
        raise
    return head, hooks, config, fixed


def captured_features(pipe, hooks, timestep):
    time = pipe.unet.time_proj(timestep.reshape(-1)).to(torch.float32)
    return hooks.tensor((GRID, GRID)).float(), pipe.unet.time_embedding(time, None)


def predict_captured(pipe, hooks, head, timestep):
    """Read conditional features directly within model.forward's feature sink."""
    return head.decode(head(*captured_features(pipe, hooks, timestep)))


def inpaint_features(pipe, hooks, latent, timestep, mask, masked_latent, context, extra):
    hooks.clear()
    try:
        sample = torch.cat((pipe.scheduler.scale_model_input(latent, timestep), mask, masked_latent), dim=1)
        if sample.shape[1] != 9 or sample.dtype != torch.float32:
            raise ValueError('Expected FP32 nine-channel inpainting input')
        unet = getattr(pipe, '_colour_unet_original_forward', pipe.unet)
        unet(sample, timestep, encoder_hidden_states=context, added_cond_kwargs=extra, return_dict=False)
        return captured_features(pipe, hooks, timestep)
    finally:
        hooks.clear()


def grid_centers(like):
    return (torch.arange(GRID, device=like.device, dtype=like.dtype) + .5) / GRID


def gaussian_heatmaps(points, sigma=SIGMA):
    """Draw Gaussians at fractional joint locations, sampled at grid cell centers."""
    grid = grid_centers(points) * GRID
    x = grid - points[..., 0, None] * GRID
    y = grid - points[..., 1, None] * GRID
    radius_sq = x[..., None, :].square() + y[..., :, None].square()
    return torch.exp(radius_sq / (-2 * sigma**2)).masked_fill(radius_sq > (4 * sigma)**2, 0)


def kp25d_loss(maps, points, hidden, config):
    heat, depth = maps.split(JOINTS, dim=1)
    target = gaussian_heatmaps(points, config['sigma'])
    heat_error = (heat - target).square().mean(dim=(-2, -1))
    mass = target.sum(dim=(-2, -1))
    depth_error = ((depth - points[..., 2, None, None]).abs() * target).sum(dim=(-2, -1))
    depth_error = depth_error / mass.clamp_min(1e-8)
    weights = 1 + (config['hidden_weight'] - 1) * hidden.to(maps)
    depth_weights = weights * (mass > 0)
    heat_loss = (weights * heat_error).sum() / weights.sum()
    depth_loss = (depth_weights * depth_error).sum() / depth_weights.sum().clamp_min(1)
    return config['heatmap_weight'] * heat_loss + config['depth_weight'] * depth_loss


def decode_maps(maps, power=SOFT_ARGMAX_POWER):
    heat, depth = maps.split(JOINTS, dim=1)
    # Spatial softmax of log intensity. The power suppresses diffuse background while
    # preserving the Gaussian center at fractional cells.
    logits = heat.flatten(-2).clamp_min(1e-8).log() * power
    weights = logits.softmax(dim=-1).reshape_as(heat)
    grid = grid_centers(maps)
    u = (weights.sum(dim=-2) * grid).sum(dim=-1)
    v = (weights.sum(dim=-1) * grid).sum(dim=-1)
    d = (weights * depth).sum(dim=(-2, -1))
    return torch.stack((u, v, d - d[..., :1]), dim=-1)


def bone_directions(points):
    return F.normalize(points[..., 1:, :] - points[..., PARENTS[1:].tolist(), :], dim=-1)
