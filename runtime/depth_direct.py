"""Observation and gradient utilities for the depth/Direct experiment."""
import hashlib
from itertools import combinations

import numpy as np
import torch

from spatial_update import mask_rms


def gradient_diagnostics(gradients, mask):
    masked = [torch.where(mask.bool(), gradient.detach().double(), 0.) for gradient in gradients]
    scales = [mask_rms(value, mask) for value in masked]
    if not all(torch.isfinite(scale) for scale in scales):
        raise RuntimeError('Nonfinite masked gradient RMS')
    units = [value / torch.where(scale > 0, scale, 1.) for value, scale in zip(masked, scales)]
    names = ('pose', 'depth', 'direct')
    rms = {name + '_gradient_mask_rms': float(scale) for name, scale in zip(names, scales)}
    count = mask.expand_as(masked[0]).sum().clamp_min(1)
    cosines = {
        f'{names[b]}_{names[a]}_gradient_cosine':
            float(((units[a] * units[b]).sum() / count).clamp(-1., 1.)) if scales[a] > 0 and scales[b] > 0 else None
        for a, b in combinations(range(len(units)), 2)
    }
    return units, dict(rms, **cosines)


def joint_direction(gradients, mask):
    units, details = gradient_diagnostics(gradients, mask)
    return sum(units).to(gradients[0].dtype), details


def save_readouts(folder, step, pose, depth, *, keypoint=None):
    output = folder / 'readout_npz'
    output.mkdir(exist_ok=True)
    readouts = dict(pose=pose, depth=depth)
    if keypoint is not None:
        readouts['keypoint'] = keypoint
    np.savez_compressed(output / f'step_{step:03d}.npz', **{
        name: value.detach().cpu().numpy().astype(np.float16) for name, value in readouts.items()})


def geometry_hash(geometry):
    sha = hashlib.sha256()
    for key in ('body_depth', 'fit', 'limb_depth', 'support'):
        sha.update(geometry[key].detach().contiguous().cpu().numpy().tobytes())
    return sha.hexdigest()


def moving_depth_target(controller, arrays, path):
    from depth_readout import grid_targets
    from geometry import qangles

    mesh, _, _ = controller.client.call('depth_teacher', controller.available,
        target=str(path), limb_joints=controller.depth_direct_limb)
    mask = controller.pixelmask.detach().cpu().numpy().squeeze() > .5
    grids = grid_targets(mesh['inverse_depth'], mesh['limb'], mask,
                         control_range=controller.depth_head[2]['control_range'], allow_empty_limb=True)
    geometry = {key: torch.from_numpy(grids[key]).to(controller.target.device)
                for key in ('body_depth', 'fit', 'limb_depth', 'support')}
    geometry['support_pixels'] = int(grids['support'].sum())
    angles = qangles(arrays['qtarget'], controller.depth_direct_fixed_qtarget)
    return geometry, dict(depth_target_sha256=geometry_hash(geometry),
        qtarget_sha256=hashlib.sha256(arrays['qtarget'].tobytes()).hexdigest(),
        angle_to_fixed_teacher_deg=float(angles.mean()))
