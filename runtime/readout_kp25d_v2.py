"""Time-conditioned SMPL 2.5D readout with integral coordinate supervision."""

import inspect
import math

import torch
from torch import nn

from aggregation_network import AggregationNetwork
from geometry import PARENTS
from model import Features
from readout_bone3d import feature_indices, snapshot_identity, spatial_config
from readout_kp25d import CHANNELS, GRID, JOINTS, SIGMA, gaussian_heatmaps, grid_centers

FORMAT = 'sdxl-inpaint-smpl24-kp25d-v2'


def kp25d_v2_config(spatial_path, unet):
    config = spatial_config(spatial_path, unet)
    config.update(
        format=FORMAT, grid=GRID, channel_order='SMPL24 heat logits, SMPL24 depth maps',
        coordinates='canvas fractions, x right / y down / z forward',
        decoder='spatial softmax expectation and pelvis-relative depth',
        sigma=SIGMA, xy_weight=1., depth_weight=1., hidden_weight=2., heatmap_weight=.1,
        heatmap_loss='Gaussian KL divided by log(grid area)',
        residual_blocks=3, residual_width=128, residual_groups=16,
    )
    return config


class ResidualBlock(nn.Module):
    def __init__(self, width, groups):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.GroupNorm(groups, width), nn.SiLU(),
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.GroupNorm(groups, width),
        )
        nn.init.zeros_(self.layers[-1].weight)

    def forward(self, features):
        return features + self.layers(features)


class KP25DV2Head(nn.Module):
    def __init__(self, config, device):
        super().__init__()
        options = config['aggregation_kwargs']
        allowed = set(inspect.signature(AggregationNetwork.__init__).parameters) - {
            'self', 'feature_dims', 'device', 'projection_dim', 'save_timestep', 'num_timesteps',
            'output_head_channels', 'output_head_act',
        }
        if (config['format'] != FORMAT or config['parents'] != PARENTS.tolist()
                or config['grid'] != GRID or config['use_emb'] is not True
                or config['save_timestep'] != [0] or config['num_timesteps'] != 1000
                or config['residual_blocks'] != 3 or set(options) - allowed
                or options.get('bottleneck_sequential') is not False or options.get('use_output_head') is not False):
            raise ValueError('Invalid time-conditioned SMPL kp25d v2 checkpoint configuration')
        width = config['residual_width']
        self.aggregation = AggregationNetwork(
            feature_dims=config['dims'], device=device, projection_dim=config['projection_dim'],
            save_timestep=config['save_timestep'], num_timesteps=config['num_timesteps'], **options,
        )
        self.output = nn.Sequential(
            nn.Conv2d(config['projection_dim'], width, 3, padding=1), nn.SiLU(),
            *(ResidualBlock(width, config['residual_groups']) for _ in range(3)),
            nn.Conv2d(width, 32, 3, padding=1), nn.SiLU(),
            nn.Conv2d(32, CHANNELS, 1),
        ).to(device=device, dtype=torch.float32)

    def forward(self, features, embedding):
        return self.output(self.aggregation(features.float(), embedding.float()))

    @staticmethod
    def decode(maps):
        return decode_maps(maps)[0]


def load_kp25d_v2_head(path, pipe, *, shared_hooks=None, spatial_path=None):
    saved = torch.load(path, map_location='cpu', weights_only=True)
    config = saved['config']
    indices = feature_indices(pipe.unet, config)
    if indices != config['idxs']:
        raise ValueError('Checkpoint must declare its ordered feature layers')
    if spatial_path is not None:
        expected = kp25d_v2_config(spatial_path, pipe.unet)
        if any(config.get(key) != value for key, value in expected.items()):
            raise ValueError('Kp25d v2 checkpoint differs from the pinned Spatial specification')
    if pipe.unet.config.in_channels != 9 or pipe.unet.dtype != torch.float32:
        raise ValueError('Load the readout against the generation FP32 SDXL inpainting U-Net')
    if config['model_snapshot'] != snapshot_identity(pipe.unet):
        raise ValueError('Kp25d v2 checkpoint belongs to a different U-Net snapshot')
    hooks = Features(pipe.unet, indices) if shared_hooks is None else shared_hooks
    try:
        if len(config['dims']) != len(indices) or hooks.layers != list(zip(indices, config['dims'])):
            raise ValueError('Kp25d v2 checkpoint feature dimensions do not match SDXL hooks')
        head = KP25DV2Head(config, pipe.unet.device)
        head.load_state_dict(saved['head'], strict=True)
        head.eval().requires_grad_(False)
        fixed = saved['fixed_pose'].to(pipe.unet.device)
    except Exception:
        if shared_hooks is None:
            hooks.close()
        raise
    return head, hooks, config, fixed


def captured_features(pipe, hooks, timestep):
    # Keep feature interpolation and the head in FP32 for both U-Net precisions.
    for index, _ in hooks.layers:
        if index in hooks.values:
            hooks.values[index] = hooks.values[index].float()
    time = pipe.unet.time_proj(timestep.reshape(-1)).to(pipe.unet.dtype)
    embedding = pipe.unet.time_embedding(time, None).float()
    return hooks.tensor((GRID, GRID)), embedding


def predict_captured(pipe, hooks, head, timestep):
    return head.decode(head(*captured_features(pipe, hooks, timestep)))


def inpaint_features(pipe, hooks, latent, timestep, mask, masked_latent, context, extra):
    hooks.clear()
    try:
        dtype = pipe.unet.dtype
        sample = torch.cat((pipe.scheduler.scale_model_input(latent, timestep), mask, masked_latent), dim=1)
        if sample.shape[1] != 9 or sample.dtype != torch.float32:
            raise ValueError('Expected FP32 nine-channel conditioning before the U-Net cast')
        unet = getattr(pipe, '_colour_unet_original_forward', pipe.unet)
        unet(sample.to(dtype), timestep, encoder_hidden_states=context.to(dtype),
             added_cond_kwargs={key: value.to(dtype) for key, value in extra.items()}, return_dict=False)
        return captured_features(pipe, hooks, timestep)
    finally:
        hooks.clear()


def decode_maps(maps):
    """Return canvas-space joint coordinates and log spatial probabilities."""
    heat, depth = maps.float().split(JOINTS, dim=1)
    log_prob = heat.flatten(-2).log_softmax(dim=-1).reshape_as(heat)
    prob = log_prob.exp()
    grid = grid_centers(prob)
    u = (prob.sum(dim=-2) * grid).sum(dim=-1)
    v = (prob.sum(dim=-1) * grid).sum(dim=-1)
    d = (prob * depth).sum(dim=(-2, -1))
    return torch.stack((u, v, d - d[..., :1]), dim=-1), log_prob


def kp25d_v2_loss(maps, points, hidden, config):
    predicted, log_prob = decode_maps(maps)
    xy = points[..., :2]
    coords = (predicted[..., :2] - xy).abs().mean(dim=-1)
    depth = (predicted[..., 2] - points[..., 2]).abs()
    weights = 1 + (config['hidden_weight'] - 1) * hidden.to(maps)
    on_canvas = ((xy >= 0) & (xy < 1)).all(dim=-1)
    weights = weights * on_canvas
    main = config['xy_weight'] * coords + config['depth_weight'] * depth

    # Keep truncated Gaussians for on-canvas joints and empty targets beyond the frame.
    target = gaussian_heatmaps(points, config['sigma']) * on_canvas[..., None, None]
    target = target / target.sum(dim=(-2, -1), keepdim=True).clamp_min(1e-8)
    kl = (torch.special.xlogy(target, target) - target * log_prob).sum(dim=(-2, -1))
    denominator = weights.sum().clamp_min(1)
    auxiliary = (weights * kl).sum() / (denominator * math.log(GRID**2))
    return (weights * main).sum() / denominator + config['heatmap_weight'] * auxiliary
