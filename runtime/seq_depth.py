"""Step schedules, relative joint depth, and the two guidance update paths."""

from dataclasses import dataclass
import math

import numpy as np
import torch
import torch.nn.functional as F

from geometry import PARENTS
from kp25d_oracle import EVERY5, RECIPES as ORACLE_RECIPES, SIZE
from spatial_update import mask_rms, rms_candidate


RGB = ORACLE_RECIPES['T4o_off']
DEPTH_CONVENTION = '(z-z_pelvis) * canvas_focal_x / pelvis_camera_z / 1024'


@dataclass(frozen=True)
class Recipe:
    target: str = 'fixed'
    update: str = 'sequential'
    schedule: str = 'late'
    project: bool = True
    dose: float = .15

    def protocol(self):
        if self.schedule == 'late':
            weights = {step: 1 for step in EVERY5 if step >= 30}
        else:
            weights = {step: 6 if step <= 15 else 3 if step <= 35 else 1 for step in EVERY5}
        total = self.dose * math.fsum(map(RGB.step_size, EVERY5))
        normalizer = total / math.fsum(RGB.step_size(step) * weight for step, weight in weights.items())
        multipliers = {str(step): normalizer * weight for step, weight in weights.items()}
        return dict(target=self.target, update=self.update, schedule=self.schedule, project=self.project,
                    dose=self.dose, nominal_total=total, depth_multipliers=multipliers)


RECIPES = dict(
    Q1=Recipe(),
    Q1s=Recipe(schedule='tapered'),
    Q1x=Recipe(project=False),
    Q1p=Recipe(update='simultaneous'),
    Q2=Recipe(target='moving'),
    Q2s=Recipe(target='moving', schedule='tapered'),
    Q2p=Recipe(target='moving', update='simultaneous'),
    Q1_lo=Recipe(dose=.075),
    Q1_hi=Recipe(dose=.30),
)


def batch_config():
    from plan import TEACHER_ETA, TEACHER_STEPS, VISIBLE_SCALE_PX, VISIBLE_SLACK_PX, VISIBLE_WEIGHT

    return dict(rgb=RGB.protocol(), recipes={label: recipe.protocol() for label, recipe in RECIPES.items()},
                depth_convention=DEPTH_CONVENTION, depth_readout_branch='conditional',
                depth_sampling='bilinear at fixed original HybrIK 2D joints',
                depth_objective='L1 of child minus parent depth for hidden children',
                nrdf=dict(steps=TEACHER_STEPS, eta=TEACHER_ETA, visible_weight=VISIBLE_WEIGHT,
                          visible_scale_px=VISIBLE_SCALE_PX, visible_slack_px=VISIBLE_SLACK_PX))


def relative_depth(depth, children):
    return depth[..., children] - depth[..., PARENTS[children]]


def canvas_depth(joints, focal):
    """Convert camera-space SMPL joints using the same scale as K25o."""
    joints = np.asarray(joints, dtype=np.float64)
    if (joints.shape != (24, 3) or not np.isfinite(joints).all()
            or np.any(joints[:, 2] <= 0) or not np.isfinite(focal) or focal <= 0):
        raise ValueError('Invalid HybrIK camera geometry for kp25d depth')
    return ((joints[:, 2] - joints[0, 2]) * focal / joints[0, 2] / SIZE).astype(np.float32)


class DepthLoss:
    def __init__(self, points, hidden, device):
        self.children = np.flatnonzero(hidden[1:]) + 1
        if not len(self.children):
            raise ValueError('No hidden child joints in the original oracle')
        # Training grid centers are (i + .5) / grid, the align_corners=False convention.
        xy = torch.as_tensor(points[:, :2], dtype=torch.float32, device=device)
        used = np.r_[self.children, PARENTS[self.children]]
        if not bool(torch.isfinite(xy).all() and ((xy[used] >= 0) & (xy[used] < 1)).all()):
            raise ValueError('A hidden bone endpoint is outside the depth readout canvas')
        self.grid = (xy * 2 - 1).view(24, 1, 1, 2)

    def __call__(self, maps, target):
        # Each joint is sampled only in its own depth channel at the fixed 2D coordinate.
        sampled = F.grid_sample(maps[0, 24:, None], self.grid, mode='bilinear',
                                padding_mode='border', align_corners=False).reshape(24)
        goal = torch.as_tensor(target, dtype=sampled.dtype, device=sampled.device)
        return (relative_depth(sampled, self.children) - goal).abs().mean()


def project_depth(gradient, rgb_gradient, mask, enabled):
    depth = torch.where(mask.bool(), gradient.detach().double(), 0.)
    rgb = torch.where(mask.bool(), rgb_gradient.detach().double(), 0.)
    if not bool(torch.isfinite(depth).all() and torch.isfinite(rgb).all()):
        raise RuntimeError('Nonfinite masked RGB or depth gradient')
    depth_norm = depth.norm()
    rgb_norm2 = rgb.square().sum()
    dot = (depth * rgb).sum()
    cosine = None
    removed = 0.
    if bool((depth_norm > 0) & (rgb_norm2 > 0)):
        cosine = float((dot / (depth_norm * rgb_norm2.sqrt())).clamp(-1, 1))
        if enabled and bool(dot < 0):
            component = (dot / rgb_norm2) * rgb
            removed = float((component.norm() / depth_norm).clamp(0, 1))
            depth = depth - component
            # A collinear conflict leaves only floating-point roundoff.
            if bool(depth.norm() <= 16 * torch.finfo(depth.dtype).eps * depth_norm):
                depth.zero_()
    return depth, dict(rgb_depth_cosine=cosine, projected_fraction=removed)


def guided_update(origin, mask, rgb_lr, depth_lr, recipe, evaluate, teacher):
    """Evaluate consumes a latent and returns epsilon, RGB loss, depth maps and RGB readout."""
    sequential = recipe['update'] == 'sequential'
    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
        value = origin.detach().clone().requires_grad_(True)
        eps, rgb_before, maps, _ = evaluate(value, depth=not sequential)
        rgb_gradient, = torch.autograd.grad(rgb_before, value, retain_graph=not sequential)
        rgb_moved, rgb_rms = rms_candidate(origin, rgb_gradient, mask, rgb_lr)
        if sequential:
            value = rgb_moved.detach().clone().requires_grad_(True)
            eps, rgb_before_depth, maps, _ = evaluate(value, depth=True)
        else:
            rgb_before_depth = rgb_before
        objective, details = teacher(value.detach(), eps.detach())
        depth_before = objective(maps)
        depth_gradient, = torch.autograd.grad(depth_before, value)
    del maps, eps

    direction, projection = project_depth(depth_gradient, rgb_gradient, mask, recipe['project'])
    depth_rms = mask_rms(direction, mask)
    if not bool(torch.isfinite(depth_rms)):
        raise RuntimeError('Nonfinite depth gradient RMS')
    if bool(depth_rms > 0):
        normalized = (direction / depth_rms).to(origin.dtype)
        moved = torch.where(mask.bool(), rgb_moved - depth_lr * normalized, origin)
    else:
        moved = rgb_moved
    if not bool(torch.isfinite(moved).all()):
        raise RuntimeError('Nonfinite latent after depth update')

    with torch.no_grad():
        # For simultaneous updates this RGB-only counterfactual isolates the effect of adding depth.
        rgb_only = rgb_before_depth if sequential else evaluate(rgb_moved, depth=False)[1]
        eps_after, rgb_after, maps_after, readout = evaluate(moved, depth=True)
        depth_after = objective(maps_after)
    details.update(projection, spatial_before=float(rgb_before.detach()), spatial_step_size=rgb_lr,
                   gradient_mask_rms=float(rgb_rms), depth_step_size=depth_lr, depth_active=True,
                   depth_gradient_mask_rms=float(depth_rms), rgb_before_depth=float(rgb_before_depth.detach()),
                   rgb_after_rgb_only=float(rgb_only.detach()), rgb_after_depth=float(rgb_after),
                   rgb_depth_effect=float(rgb_after - rgb_only.detach()),
                   depth_before=float(depth_before.detach()), depth_after=float(depth_after))
    return moved, details, (eps_after, readout)
