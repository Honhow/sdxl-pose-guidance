"""RGB/depth, Direct and post-Direct teacher update, in denoising order."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from common import digest
from depth_readout import grid_targets, limb_geometry
from engine import differentiable_rgb
from geometry import PARENTS, qangles
from hybrik_service import render_pose
from kp25dF_direct import D0Controller, archive_arrays, observe_passes
from kp25d_oracle import bone_angles
from model import spatial_loss
from moving_teacher import assert_pinned, joints_for
from official_depth_order import RECIPES as SCENE_RECIPES, Target, array_hash, update
from official_readpos import SceneBands
from run_case_kp25dF_guidance import ef_step
from run_case_official_depth_order import evaluator
from run_case_official_readpos import SceneTarget
from run_case_seq_depth import build_controller
from seq_depth import RGB, DepthLoss, canvas_depth, relative_depth
from t4_geometry import stitch


def target_identity(path, arrays):
    return SimpleNamespace(record=dict(P_star_sha256=digest(path),
                                       P_star_qtarget_sha256=array_hash(arrays['qtarget'])))


class MovingSceneBands(SceneBands):
    def objective(self, prediction, readout, sampling, dest, step):
        if self.scene['support'].any():
            return super().objective(prediction, readout, sampling, dest, step)
        # A projected limb can move completely outside the hole. RGB and
        # Direct still apply, and a zero depth gradient preserves the schedule.
        support, goal = self.scene['support'], self.scene['limb_depth']
        folder = dest / 'scene_maps'
        folder.mkdir(exist_ok=True)
        np.savez_compressed(folder / f'step_{step:03d}.npz', prediction=prediction[1].mean(0).cpu().numpy(),
                            teacher_support=support.cpu().numpy(), teacher_target=goal.cpu().numpy(),
                            r_support=support.cpu().numpy(), r_target=goal.cpu().numpy())
        return (lambda value: value.sum() * 0,
                dict(depth_target_pixels=0, read_positions=dict(sampling=sampling, empty_support=True)))


def updated_target(arrays, step, initial, fixed, available, mask, anchors, bones, client, path, recipe):
    assert_pinned(initial, arrays, fixed.free)
    stitched, _ = stitch(anchors, arrays['openposetarget'])
    raster = render_pose(stitched)
    pose = torch.from_numpy(raster.transpose(2, 0, 1)[None] - .5).to(fixed.target.pose).detach()
    xyz = arrays['joints3d_teacher']
    xy = arrays['uvtarget'] / 1024
    depth = canvas_depth(xyz, arrays['focal'][0])
    hidden = fixed.target.hidden.copy()
    if not recipe.scene:
        valid = ((xy >= 0) & (xy < 1)).all(axis=1)
        hidden &= valid & valid[PARENTS]
    target = Target(step, pose, array_hash(pose), np.column_stack((xy, depth)), hidden,
                    relative_depth(depth, np.flatnonzero(hidden)), xyz, arrays['qtarget'])
    bands = None
    if recipe.scene:
        _, limb = limb_geometry(bones)
        mesh, _, _ = client.call('depth_teacher', available, target=str(path), limb_joints=limb)
        grid = grid_targets(mesh['inverse_depth'], mesh['limb'], np.asarray(mask) > 127, allow_empty_limb=True)
        target.scene = {key: torch.as_tensor(grid[key], device=pose.device).detach()
                        for key in ('body_depth', 'fit', 'limb_depth', 'support')}
        bands = MovingSceneBands(target.scene, mask, bones, arrays['openposetarget'] / 1024)
    return target, bands


def bind_step(recipe, pipe, common, heads, frozen_target, source, mask, observations, identity, *,
              teacher, client, bands, anchors, bones, free):
    official, hooks, spec, _, learned, kp = heads
    rgb_head = official if recipe.scene else learned
    available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].to(frozen_target.pose) / 255
    pixelmask = torch.from_numpy(np.array(mask) > 127)[None, None].to(frozen_target.pose)
    d0 = D0Controller(pipe, rgb_head, hooks, spec, common, available, pixelmask, frozen_target.pose,
                      client, 'direct_nrdf', observations)
    original_path = teacher.folder / 'P_star.npz'
    d0.set_input_teacher(original_path, teacher.record, rotation_indices=list(range(21)))
    initial = archive_arrays(original_path)
    folder = Path(observations) / 'moving_teacher'
    folder.mkdir()
    initial_path = folder / 'initial.npz'
    initial_path.write_bytes(original_path.read_bytes())
    initial_hash = teacher.record['P_star_sha256']
    if digest(initial_path) != initial_hash:
        raise ValueError('Initial moving teacher differs from the black-input archive')

    q = initial['qtarget']
    xyz0 = xyz = joints_for(initial, q)
    uv = initial['uvtarget']
    target, target_bands = frozen_target, bands
    current_path, current_teacher = original_path, teacher
    fixed = SimpleNamespace(target=frozen_target, free=free)
    controller = evaluate = point_loss = None
    if recipe.scene:
        evaluate = evaluator(pipe, common, heads, 'official')

    def configure_points():
        return (*build_controller(pipe, common, (rgb_head, hooks, spec, kp), target.pose,
                                  source, mask, observations),
                DepthLoss(target.points, target.hidden, target.pose.device) if target.hidden.any()
                else lambda maps, _: maps.sum() * 0)

    if not recipe.scene:
        controller, evaluate, point_loss = configure_points()

    def angles(a, b):
        return bone_angles(a, b, frozen_target.hidden)['hybrik_hidden_to_oracle_deg']

    def apply(origin, t, sigma, step):
        nonlocal q, xyz, uv, target, target_bands, current_path, current_teacher, controller, evaluate, point_loss
        if step not in RGB.steps:
            eps, pose, _ = d0.evaluate(origin, t, sigma)
            hooks.clear()
            return origin, dict(depth_active=False), eps, pose, None

        gradients, losses = [], []
        if recipe.scene:
            scene = SceneTarget(target, target_bands, 'R', observations)
            scene.step = step

            def forward(value, *, depth):
                result = evaluate(value, t, depth=depth)
                if depth and value.requires_grad:
                    scene.readout = result[1].detach()
                return result

            observe = observe_passes(forward, gradients, losses, lambda result: spatial_loss(result[1], target.pose))
            moved, details, eps, pose, maps = update(origin, common['mask'][:1], step, SCENE_RECIPES['Y1p_oc'],
                                                    observe, scene, None)
            maps = maps[:2]
        else:
            point_teacher = SimpleNamespace(fixed=dict(relative_depth=target.relative_depth))
            observe = observe_passes(evaluate, gradients, losses, lambda result: result[1])
            moved, details, eps, pose, maps, _ = ef_step(
                'F1pkF_oc', origin, t, sigma, step, controller, observe, point_teacher, point_loss, None,
                dict(identity, fixed_depth_sha256=target.depth_sha256('kp25d'), fixed_target_sha256=target.pose_sha256))
            details.update(pose_target_step=target.source_step, depth_target_step=target.source_step)
            if target.source_step:
                details.update(pose_target_source='preview', depth_target_source='preview')
        hooks.clear()

        def preview(value, noise):
            return differentiable_rgb(pipe, value - sigma * noise, available, pixelmask)

        before, _, _ = client.call('moving_read', preview(moved, eps),
                                   kind='prior' if recipe.direct == 'b' else 'read', free_rotations=free)
        goal, direct_path = current_teacher, current_path
        if recipe.direct == 'b':
            direct_path = folder / f'direct_{step:03d}.npz'
            np.savez_compressed(direct_path, **{key: before[key] for key in
                                ('qtarget', 'uv0', 'known_smpl_indices', 'known_anchors_px')})
            goal = target_identity(direct_path, before)
        d0.set_input_teacher(direct_path, goal.record, rotation_indices=list(range(21)))
        moved, direct = d0.advance(moved, t, sigma, goal, gradients)
        if direct['direct_accepted']:
            eps, pose, _ = d0.evaluate(moved, t, sigma)
        hooks.clear()

        after, projection, _ = client.call('moving_read', preview(moved, eps), kind='update', free_rotations=free,
                                           initial=str(initial_path), initial_sha256=initial_hash, rule=recipe.rule,
                                           alpha=recipe.alpha, current_q=q.tolist())
        next_q = after['qtarget']
        next_xyz = after.get('joints3d_teacher', xyz0)
        next_uv = after.get('uvtarget', initial['uvtarget'])
        # Keep a snapshot of the teacher actually used as well as the update
        # which only takes effect on the following guidance step.
        snapshot = folder / f'step_{step:03d}.npz'
        np.savez_compressed(snapshot, q_used=q, q_next=next_q, xyz_used=xyz, xyz_next=next_xyz, uv_used=uv,
                            uv_spatial_used=(target.points[:, :2] * 1024),
                            theta_q=before['reading_q'], theta_xyz=before['reading_xyz'],
                            theta_uv=before['reading_uv'], theta_prime_q=after['reading_q'],
                            theta_prime_xyz=after['reading_xyz'], theta_prime_uv=after['reading_uv'])
        details.update(direct, direct_loss_drop=direct['direct_before'] - direct['direct_after'],
                       direct_loss_drop_pct=(100 * (1 - direct['direct_after'] / direct['direct_before'])
                                             if direct['direct_before'] > 0 else None),
                       q_used_sha256=array_hash(q), q_next_sha256=array_hash(next_q),
                       q_initial_sha256=array_hash(initial['qtarget']), teacher_snapshot_sha256=digest(snapshot),
                       q_used_to_initial_deg=angles(xyz, xyz0), q_next_to_initial_deg=angles(next_xyz, xyz0),
                       q_used_to_initial_rotation_deg=float(qangles(q[free], initial['qtarget'][free]).mean()),
                       theta_to_q_used_deg=angles(before['reading_xyz'], xyz),
                       theta_prime_to_q_used_deg=angles(after['reading_xyz'], xyz),
                       theta_prime_to_q_next_deg=angles(after['reading_xyz'], next_xyz),
                       projection_iterations=projection.get('teacher_iterations', 0))
        if not (recipe.rule == 'm0' and recipe.alpha == 0):
            current_path = folder / f'teacher_{step:03d}.npz'
            np.savez_compressed(current_path, **{key: value for key, value in after.items()
                                                if not key.startswith('reading_')})
            current_teacher = target_identity(current_path, after)
            target, target_bands = updated_target(after, step, initial, fixed, available, mask, anchors,
                                                  bones, client, current_path, recipe)
            q, xyz, uv = next_q, next_xyz, next_uv
            if not recipe.scene:
                controller, evaluate, point_loss = configure_points()
        return moved, details, eps, pose, maps

    return apply
