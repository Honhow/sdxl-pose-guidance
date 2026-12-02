"""FP32 SDXL inpainting readout of camera-space SMPL bone directions."""

import inspect
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

from aggregation_network import AggregationNetwork
from common import digest
from geometry import PARENTS
from model import Features

FORMAT = 'sdxl-inpaint-smpl24-directions-v1'
BONES = 23
GRID = 64


def feature_indices(unet, config):
    count = sum(len(block.resnets) for block in unet.up_blocks)
    indices = list(range(count)) if config.get('idxs') is None else list(config['idxs'])
    if not indices or len(set(indices)) != len(indices) or any(type(i) is not int or not 0 <= i < count for i in indices):
        raise ValueError('Invalid SDXL readout layer indices')
    return indices


def snapshot_identity(unet):
    path = getattr(unet.config, '_name_or_path', None)
    if path is None:
        return None
    normalized = str(path).replace(chr(92), '/')
    if '/snapshots/' in normalized:
        return normalized.split('/snapshots/', 1)[1].split('/', 1)[0]
    return normalized


def spatial_config(path, unet):
    # The pinned local official checkpoint supplies the precise layer order and architecture.
    official = torch.load(path, map_location='cpu', weights_only=False)['config']
    options = dict(official.get('aggregation_kwargs', {}))
    if (not official.get('use_emb', True) or options.get('bottleneck_sequential', True)
            or not options.get('use_output_head') or options.get('output_head_channels', 3) != 3):
        raise ValueError('Expected the time-conditioned official RGB SDXL Spatial head')
    options.pop('output_head_channels', None)
    options.pop('output_head_act', None)
    options['use_output_head'] = False
    raw_indices = official.get('idxs')
    indices = feature_indices(unet, {'idxs': None if raw_indices is None else list(map(int, raw_indices))})
    return dict(format=FORMAT, parents=PARENTS.tolist(), grid=GRID, use_emb=True,
                idxs=indices, dims=list(map(int, official['dims'])),
                projection_dim=int(official['projection_dim']), save_timestep=list(map(int, official['save_timestep'])),
                num_timesteps=int(official['num_timesteps']), aggregation_kwargs=options,
                spatial_sha256=digest(path), model_snapshot=snapshot_identity(unet))


class Bone3DHead(nn.Module):
    def __init__(self, config, device):
        super().__init__()
        options = config['aggregation_kwargs']
        allowed = set(inspect.signature(AggregationNetwork.__init__).parameters) - {
            'self', 'feature_dims', 'device', 'projection_dim', 'save_timestep', 'num_timesteps',
            'output_head_channels', 'output_head_act'}
        if (config['format'] != FORMAT or config['parents'] != PARENTS.tolist()
                or config['grid'] != GRID or config['use_emb'] is not True
                or config['save_timestep'] != [0] or config['num_timesteps'] != 1000
                or set(options) - allowed or options.get('bottleneck_sequential') is not False
                or options.get('use_output_head') is not False):
            raise ValueError('Invalid time-conditioned SMPL bone3d checkpoint configuration')
        width = config['projection_dim']
        self.aggregation = AggregationNetwork(
            feature_dims=config['dims'], device=device, projection_dim=width,
            save_timestep=config['save_timestep'], num_timesteps=config['num_timesteps'], **options)
        self.regression = nn.Sequential(
            nn.Conv2d(width, 32, kernel_size=1), nn.SiLU(),
            nn.AdaptiveAvgPool2d(8), nn.Flatten(),
            nn.Linear(32 * 8 * 8, 128), nn.SiLU(), nn.Linear(128, BONES * 3)).to(device)

    def forward(self, features, embedding):
        values = self.aggregation(features.float(), embedding)
        result = self.regression(values).reshape(-1, BONES, 3)
        return F.normalize(result, dim=-1)


def load_bone3d_head(path, pipe, *, shared_hooks=None, spatial_path=None):
    saved = torch.load(Path(path), map_location='cpu', weights_only=True)
    config = saved['config']
    indices = feature_indices(pipe.unet, config)
    if indices != config['idxs']:
        raise ValueError('Checkpoint must explicitly declare its ordered feature layers')
    if spatial_path is not None:
        if config['spatial_sha256'] != digest(spatial_path):
            raise ValueError('Official Spatial checkpoint hash differs from training')
        expected = spatial_config(spatial_path, pipe.unet)
        if any(config[key] != value for key, value in expected.items() if key != 'model_snapshot'):
            raise ValueError('Bone3d checkpoint and official Spatial feature specification differ')
    if getattr(pipe.unet.config, 'in_channels', None) != 9 or pipe.unet.dtype != torch.float32:
        raise ValueError('Expected the FP32 SDXL inpainting U-Net')
    if config['model_snapshot'] != snapshot_identity(pipe.unet):
        raise ValueError('Bone3d checkpoint belongs to a different U-Net snapshot')
    hooks = shared_hooks if shared_hooks is not None else Features(pipe.unet, indices)
    try:
        if hooks.layers != list(zip(indices, config['dims'])) or len(config['dims']) != len(indices):
            raise ValueError('Bone3d checkpoint feature dimensions do not match SDXL hooks')
        head = Bone3DHead(config, pipe.unet.device)
        head.load_state_dict(saved['head'], strict=True)
        head.eval().requires_grad_(False)
    except Exception:
        if shared_hooks is None:
            hooks.close()
        raise
    return head, hooks, config


def captured_features(pipe, hooks, timestep):
    time = pipe.unet.time_proj(timestep.reshape(-1)).to(torch.float32)
    return hooks.tensor((GRID, GRID)).float(), pipe.unet.time_embedding(time, None)


def predict_captured(pipe, hooks, head, timestep):
    """Call from model.forward's conditional feature_sink, without another U-Net call."""
    return head(*captured_features(pipe, hooks, timestep))


def inpaint_features(pipe, hooks, latent, timestep, mask, masked_latent, context, extra):
    """One conditional branch with the same scheduler and 4+1+4 layout as model.forward."""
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


def cosine_loss(prediction, target, hidden, hidden_weight=2.):
    weights = 1 + (hidden_weight - 1) * hidden.to(prediction)
    loss = 1 - (prediction * target).sum(dim=-1).clamp(-1, 1)
    return ((loss * weights).sum(dim=-1) / weights.sum(dim=-1)).mean()


def angle_deg(prediction, target):
    # The chord formula is well conditioned at both 0 and 180 degrees.
    return torch.rad2deg(2 * torch.atan2((prediction - target).norm(dim=-1),
                                        (prediction + target).norm(dim=-1)))
