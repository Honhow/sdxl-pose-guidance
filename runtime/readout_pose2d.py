"""Checkpoint and loss for the RGB Spatial heads used by the Pose2D batch."""

import torch

from aggregation_network import AggregationNetwork
from readout_bone3d import spatial_config

FORMAT = 'sdxl-inpaint-rgb-pose2d-v1'
GRID = 128
HEADS = ('P2b', 'P2f')
CONTROL_RANGE = [-.5, .5]


def head_config(official, unet):
    features = spatial_config(official, unet)
    keys = ('idxs', 'dims', 'projection_dim', 'save_timestep', 'num_timesteps',
            'use_emb', 'spatial_sha256', 'model_snapshot')
    return dict({key: features[key] for key in keys}, format=FORMAT, grid=GRID,
                aggregation_kwargs=dict(features['aggregation_kwargs'], use_output_head=True,
                                        output_head_channels=3, output_head_act=True),
                dataset_args=dict(control_type='pose', sparse_loss=True, control_range=CONTROL_RANGE))


def make_head(config, device):
    return AggregationNetwork(feature_dims=config['dims'], device=device,
                              projection_dim=config['projection_dim'],
                              save_timestep=config['save_timestep'], num_timesteps=config['num_timesteps'],
                              **config['aggregation_kwargs']).float()


def verify_checkpoint(path, official, unet, variant):
    saved = torch.load(path, map_location='cpu', weights_only=True)
    expected = head_config(official, unet)
    if (variant not in HEADS or saved['variant'] != variant
            or any(saved['config'].get(key) != value for key, value in expected.items())):
        raise ValueError(f'Pose2D checkpoint or official architecture mismatch: {path}')
    return saved


def foreground(target):
    # Official loss classifies RGB channel values individually at the lower bound.
    return target != CONTROL_RANGE[0]


def sparse_sums(prediction, target):
    error = (prediction - target).square()
    ink = foreground(target)
    return error.masked_fill(~ink, 0).sum(), error.masked_fill(ink, 0).sum()


def sparse_weights(ink, background):
    # A completely clipped target only has a background term.
    return (.5 / ink, .5 / background) if ink and background else (
        (1. / ink, 0.) if ink else (0., 1. / background))


def sparse_loss(prediction, target):
    ink = int(foreground(target).sum())
    weights = sparse_weights(ink, target.numel() - ink)
    return sum(total * weight for total, weight in zip(sparse_sums(prediction, target), weights))
