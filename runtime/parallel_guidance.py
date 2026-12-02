"""Annealed Spatial and Direct guidance evaluated at one pre-update latent."""
import hashlib


def combine(origin, spatial, direct, mask, weight, step_size):
    from spatial_update import combine_normalized_gradients, mask_rms, rms_candidate

    direction, diagnostics = combine_normalized_gradients(spatial, direct, mask, weight)
    moved, _ = rms_candidate(origin, direction, mask, step_size)
    return moved, dict(spatial_weight=1., direct_weight=weight, step_size=step_size,
                       gradient_cosine=diagnostics['depth_pose_gradient_cosine'],
                       spatial_gradient_rms=diagnostics['pose_gradient_mask_rms'],
                       direct_gradient_rms=diagnostics['depth_gradient_mask_rms'],
                       update_rms=float(mask_rms(moved-origin, mask)))


def moving_teacher(controller, rgb, step):
    import numpy as np
    from PIL import Image
    from common import digest, write_json

    # The hidden_nrdf r0 teacher uses the standard RDFGrad fit and soft visible anchors.
    # The preview is the very tensor used by the differentiable tracking pass.
    preview = rgb.detach()
    arrays, teacher, _ = controller.client.call(
        'target', preview, nrdf=True, use_fixed_shape=False, include_t4_points=True, render_target=False)
    out = controller.folder / 'hidden_teachers' / f'step_{step:03d}'
    out.parent.mkdir(exist_ok=True)
    pixels = preview[0].float().permute(1, 2, 0).cpu().numpy()
    png, path = out.with_suffix('.png'), out.with_suffix('.npz')
    Image.fromarray(np.rint(pixels.clip(0, 1)*255).astype(np.uint8)).save(png)
    np.savez_compressed(path, **arrays)
    teacher.update(source_step=step, preview_kind='pre_spatial',
                   preview_sha256=digest(png), teacher_npz_sha256=digest(path),
                   qtarget_sha256=hashlib.sha256(arrays['qtarget'].tobytes()).hexdigest(),
                   rotation_indices=controller.input_rotation_indices, teacher_rule='r0')
    write_json(out.with_suffix('.json'), teacher)
    return arrays, teacher, path


def spatial_gradient(controller, origin, t, sigma):
    import torch
    from model import spatial_loss
    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
        value = origin.detach().clone().requires_grad_(True)
        _, readout, _ = controller.evaluate(value, t, sigma)
        loss = spatial_loss(readout, controller.target)
        spatial, = torch.autograd.grad(loss, value)
    return spatial, float(loss.detach())


def advance(controller, origin, t, sigma, step, mode, observed):
    from resource_guard import check as check_resources

    check_resources()
    mask = controller.common['mask'][:1]
    moving_spatial = mode == 'hidden_r2'
    if moving_spatial:
        geometry, teacher, path = controller.hidden_teacher
        expected_hash = teacher['qtarget_sha256']
    else:
        geometry, teacher, path = controller.input_teacher
        expected_hash = controller.input_qtarget_sha256
        spatial, spatial_value = spatial_gradient(controller, origin, t, sigma)

    def select_target(rgb):
        nonlocal geometry, teacher, path, expected_hash
        if moving_spatial:
            controller.build_hidden_teacher(rgb, step, 'pre_spatial')
            geometry, teacher, path = controller.hidden_teacher
            expected_hash = teacher['qtarget_sha256']
        elif mode == 'current_preview':
            geometry, teacher, path = moving_teacher(controller, rgb, step)
            expected_hash = teacher['qtarget_sha256']
        return path, dict(rotation_indices=controller.input_rotation_indices, qtarget_sha256=expected_hash)

    # The teacher for r2 Spatial comes from the same pre-update preview used by tracking.
    # Finish each backward before constructing the other graph to limit peak memory.
    direct, worker, _ = controller.direct_gradient(origin, t, sigma, path, select_target=select_target)
    if worker['qtarget_sha256'] != expected_hash or worker['rotation_indices'] != controller.input_rotation_indices:
        raise RuntimeError('Parallel Direct used a different teacher or occluded rotation set')
    if moving_spatial:
        spatial, spatial_value = spatial_gradient(controller, origin, t, sigma)
    size = getattr(controller, 'spatial_step_scale', 1.) * (1 / step)
    moved, diagnostics = combine(origin, spatial, direct, mask, controller.parallel_direct_weights[step], size)
    diagnostics.update(spatial_loss=spatial_value, direct_loss=worker['loss'],
                       direct_target=mode, qtarget_sha256=expected_hash,
                       rotation_indices=controller.input_rotation_indices, line_search=False)
    if mode != 'fixed_input':
        diagnostics['teacher'] = teacher
    if moving_spatial:
        return moved, diagnostics, geometry
    arrays = dict(observed, qtarget=geometry['qtarget'], uvtarget=geometry['uvtarget'])
    if mode == 'current_preview':
        arrays.update(q0=geometry['q0'], uv0=geometry['uv0'])
    return moved, diagnostics, arrays
