"""RGB/depth and b Direct, then update the teacher from the pre-Direct reading."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
import torch

from common import digest
from engine import differentiable_rgb
from geometry import qangles
from kp25dF_direct import D0Controller, archive_arrays, observe_passes
from kp25d_oracle import bone_angles
from model import spatial_loss
from moving_teacher import joints_for
from moving_teacher_n import INSPECTION_STEPS
from moving_teacher_steps import target_identity, updated_target
from official_depth_order import RECIPES as SCENE_RECIPES, array_hash, update
from run_case_kp25dF_guidance import ef_step
from run_case_official_depth_order import evaluator
from run_case_official_readpos import SceneTarget
from run_case_seq_depth import build_controller
from seq_depth import RGB, DepthLoss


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
        nonlocal q, xyz, uv, target, target_bands, controller, evaluate, point_loss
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

        preview = differentiable_rgb(pipe, moved - sigma * eps, available, pixelmask)
        before, _, _ = client.call('moving_read', preview, kind='prior', free_rotations=free)
        preview_sha = None
        if step in INSPECTION_STEPS:
            path = folder / f'preview_{step:03d}.png'
            rgb8 = (preview[0].detach().permute(1, 2, 0).clamp(0, 1) * 255).round().byte().cpu().numpy()
            Image.fromarray(rgb8).save(path)
            preview_sha = digest(path)
        del preview
        theta_sha = array_hash(before['reading_q'])
        direct_path = folder / f'direct_{step:03d}.npz'
        np.savez_compressed(direct_path, **{key: before[key] for key in
                            ('qtarget', 'uv0', 'known_smpl_indices', 'known_anchors_px')})
        goal = target_identity(direct_path, before)
        d0.set_input_teacher(direct_path, goal.record, rotation_indices=list(range(21)))
        moved, direct = d0.advance(moved, t, sigma, goal, gradients)
        if direct['direct_accepted']:
            eps, pose, _ = d0.evaluate(moved, t, sigma)
        hooks.clear()

        next_q, next_xyz, next_uv = q, xyz, uv
        projection = {}
        if recipe.updates_teacher:
            # The worker only needs these rotations and the pinned step-zero
            # geometry. The empty image is a placeholder for the existing IPC.
            projected, projection, _ = client.call(
                'moving_update_from_read', np.empty(0, dtype=np.float32), free_rotations=free,
                initial=str(initial_path), initial_sha256=initial_hash, rule=recipe.rule,
                alpha=recipe.alpha, current_q=q.tolist(), reading_q=before['reading_q'].tolist(),
                reading_sha256=theta_sha)
            if projection['teacher_update_input_sha256'] != theta_sha:
                raise ValueError('Teacher update did not use the Direct preview reading')
            next_q, next_xyz, next_uv = (projected[key] for key in ('qtarget', 'joints3d_teacher', 'uvtarget'))
        # Keep a snapshot of the teacher actually used as well as the update
        # which only takes effect on the following guidance step.
        snapshot = folder / f'step_{step:03d}.npz'
        np.savez_compressed(snapshot, q_used=q, q_next=next_q, xyz_used=xyz, xyz_next=next_xyz, uv_used=uv,
                            uv_spatial_used=(target.points[:, :2] * 1024),
                            theta_q=before['reading_q'], theta_xyz=before['reading_xyz'],
                            theta_uv=before['reading_uv'])
        details.update(direct, direct_loss_drop=direct['direct_before'] - direct['direct_after'],
                       direct_loss_drop_pct=(100 * (1 - direct['direct_after'] / direct['direct_before'])
                                             if direct['direct_before'] > 0 else None),
                       q_used_sha256=array_hash(q), q_next_sha256=array_hash(next_q),
                       q_initial_sha256=array_hash(initial['qtarget']), teacher_snapshot_sha256=digest(snapshot),
                       q_used_to_initial_deg=angles(xyz, xyz0), q_next_to_initial_deg=angles(next_xyz, xyz0),
                       q_used_to_initial_rotation_deg=float(qangles(q[free], initial['qtarget'][free]).mean()),
                       theta_to_q_used_deg=angles(before['reading_xyz'], xyz),
                       theta_to_q_next_deg=angles(before['reading_xyz'], next_xyz),
                       theta_sha256=theta_sha, preview_hybrik_reads=1,
                       pre_direct_preview_sha256=preview_sha,
                       teacher_update_input_sha256=projection.get('teacher_update_input_sha256'),
                       projection_iterations=projection.get('teacher_iterations', 0))
        if recipe.updates_teacher:
            current_path = folder / f'teacher_{step:03d}.npz'
            np.savez_compressed(current_path, **projected)
            target, target_bands = updated_target(projected, step, initial, fixed, available, mask, anchors,
                                                  bones, client, current_path, recipe)
            q, xyz, uv = next_q, next_xyz, next_uv
            if not recipe.scene:
                controller, evaluate, point_loss = configure_points()
        return moved, details, eps, pose, maps

    return apply
