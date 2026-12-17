"""Recipes and masked 1:1 pose/depth updates for the December 9 experiment."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib

import numpy as np
import torch

from depth_direct import geometry_hash
from depth_readout import depth_loss, fit_alignment
from model import spatial_loss
from seq_depth import RGB, DepthLoss, project_depth
from spatial_update import mask_rms, rms_candidate


@dataclass(frozen=True)
class Recipe:
    update: str = 'sequential'
    project: bool = True
    target: str = 'fixed'
    head: str = 'official'
    teacher: str = 'or'

    def protocol(self):
        return dict(asdict(self), steps=list(RGB.steps), step_size='1/s', depth_multiplier=1.,
                    preview={'fixed': None, 'depth': 'post_pose' if self.update == 'sequential' else 'pre_update',
                             'both': 'pre_update from step 10'}[self.target])


VARIANTS = {
    'Y1': Recipe(),
    'Y1x': Recipe(project=False),
    'Y1p': Recipe(update='simultaneous'),
    'Y1px': Recipe(update='simultaneous', project=False),
    'Y2': Recipe(target='depth'),
    'Y2p': Recipe(target='depth', update='simultaneous'),
    'Y3': Recipe(target='both'),
    'Y3p': Recipe(target='both', update='simultaneous'),
    'K3': Recipe(target='both', head='kp25d'),
    'K3p': Recipe(target='both', head='kp25d', update='simultaneous'),
}
RECIPES = {f'{name}_{teacher}': replace(recipe, teacher=teacher)
           for teacher in ('or', 'oc') for name, recipe in VARIANTS.items()}


def array_hash(value):
    if isinstance(value, torch.Tensor):
        value = value.detach().cpu().numpy()
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


@dataclass
class Target:
    source_step: int
    pose: torch.Tensor
    pose_sha256: str
    points: np.ndarray
    hidden: np.ndarray
    relative_depth: np.ndarray
    joints3d: np.ndarray
    qtarget: np.ndarray | None = None
    scene: dict | None = None

    def depth_sha256(self, head):
        if head == 'official':
            return geometry_hash(self.scene)
        return array_hash(np.column_stack((self.points, self.hidden)))

    def depth_objective(self, head, prediction):
        if head == 'kp25d':
            active = int(self.hidden.sum())
            sample = DepthLoss(self.points, self.hidden, prediction.device) if active else None
            return (lambda value: sample(value, self.relative_depth) if sample else value.sum() * 0,
                    dict(depth_target_bones=active, target_children=np.flatnonzero(self.hidden).tolist(),
                         target_relative_depth=self.relative_depth.tolist()))
        geometry = self.scene
        goal, details = fit_alignment(prediction, geometry['body_depth'], geometry['fit'], geometry['limb_depth'])
        support = geometry['support']
        pixels = int(support.sum())
        return (lambda value: depth_loss(value, goal, support) if pixels else value.sum() * 0,
                dict(details, depth_target_pixels=pixels))


def update(origin, mask, step, recipe, evaluate, fixed, preview, *, depth_enabled=True):
    """Evaluate returns epsilon, RGB and depth maps. Preview builds a detached target once."""
    if step not in RGB.steps:
        eps, pose, _ = evaluate(origin, depth=False)
        return origin, dict(depth_active=False), eps, pose, None

    lr = RGB.step_size(step)
    sequential = recipe.update == 'sequential'
    full_preview = recipe.target == 'both' and step > RGB.steps[0]
    pose_target = fixed
    depth_target = fixed
    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
        value = origin.detach().clone().requires_grad_(True)
        joint = depth_enabled and not sequential
        eps, pose, maps = evaluate(value, depth=joint)
        if full_preview or (joint and recipe.target == 'depth'):
            with torch.no_grad():
                depth_target = preview(value.detach(), eps.detach(), step)
            if full_preview:
                pose_target = depth_target
        pose_before = spatial_loss(pose, pose_target.pose)
        pose_gradient, = torch.autograd.grad(pose_before, value, retain_graph=joint)
        pose_moved, pose_rms = rms_candidate(origin, pose_gradient, mask, lr)
        details = dict(spatial_before=float(pose_before.detach()), spatial_step_size=lr,
                       gradient_mask_rms=float(pose_rms), depth_active=depth_enabled,
                       pose_target_sha256=pose_target.pose_sha256, pose_target_step=pose_target.source_step,
                       pose_target_source='preview' if pose_target.source_step else recipe.teacher)
        moved = pose_moved
        if depth_enabled:
            if sequential:
                value = pose_moved.clone().requires_grad_(True)
                eps, pose, maps = evaluate(value, depth=True)
                if recipe.target == 'depth':
                    with torch.no_grad():
                        depth_target = preview(value.detach(), eps.detach(), step)
            objective, alignment = depth_target.depth_objective(recipe.head, maps.detach())
            depth_before = objective(maps)
            depth_gradient, = torch.autograd.grad(depth_before, value)
            before_maps = maps.detach()
            direction, projection = project_depth(depth_gradient, pose_gradient, mask, recipe.project)
            scale = mask_rms(direction, mask)
            raw_rms = mask_rms(torch.where(mask.bool(), depth_gradient.detach().double(), 0.), mask)
            direction = (direction / torch.where(scale > 0, scale, 1.)).to(origin.dtype)
            moved = torch.where(mask.bool(), pose_moved - lr * direction, origin)
            if not bool(torch.isfinite(moved).all()):
                raise RuntimeError('Nonfinite latent after depth update')
            details.update(alignment, **projection, depth_projected=projection['projected_fraction'] > 0,
                           depth_step_size=lr, depth_gradient_mask_rms=float(raw_rms),
                           depth_projected_gradient_mask_rms=float(scale),
                           depth_before=float(depth_before.detach()),
                           depth_target_sha256=depth_target.depth_sha256(recipe.head),
                           depth_target_step=depth_target.source_step,
                           depth_target_source='preview' if depth_target.source_step else recipe.teacher,
                           target_preview_state=('post_pose' if sequential and recipe.target == 'depth'
                                                 else 'pre_update') if depth_target.source_step else None)
            if depth_target.qtarget is not None:
                details['qtarget_sha256'] = array_hash(depth_target.qtarget)

    with torch.no_grad():
        eps, pose, maps_after = evaluate(moved, depth=depth_enabled)
        details['spatial_after'] = float(spatial_loss(pose, pose_target.pose))
        if depth_enabled:
            # Use the same detached alignment when measuring the effect of this update.
            details['depth_after'] = float(objective(maps_after))
    return moved, details, eps, pose, (before_maps, maps_after, depth_target) if depth_enabled else None
