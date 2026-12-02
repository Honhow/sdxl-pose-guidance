"""Fixed SMPL depth geometry and the masked Spatial depth objective."""
import numpy as np


MIN_ALIGNMENT_PIXELS = 16


def limb_geometry(masked_bones):
    from geometry import LANDMARKS, PARENTS

    smpl = {op: joint for joint, op in LANDMARKS}
    # The OpenPose neck is a shoulder midpoint in T4. Its shoulder edge
    # corresponds to the ipsilateral collar-to-shoulder edge in SMPL.
    bones = [(smpl[a] if a in smpl else int(PARENTS[smpl[b]]), smpl[b])
             for a, b in masked_bones]
    starts = {a if a in smpl.values() else b for a, b in bones}
    limb = set(starts)
    for j, parent in enumerate(PARENTS):
        if parent in limb:
            limb.add(j)
    return bones, sorted(limb)


def rasterize_inverse_depth(vertices, faces, limb_weights, focal, principal, shape):
    """Rasterize the nearest surface and its interpolated limb skinning weight."""
    vertices = np.asarray(vertices, dtype=np.float64)
    if not np.isfinite(vertices).all() or (vertices[:, 2] <= 0).any():
        raise ValueError('Teacher mesh must be in front of the HybrIK camera')
    inverse_z = 1 / vertices[:, 2]
    uv = (vertices[:, :2] * inverse_z[:, None]) * focal + principal
    depth = np.zeros(shape, dtype=np.float32)
    limb = np.zeros(shape, dtype=bool)
    for face in faces:
        xy = uv[face]
        lo = np.maximum(np.ceil(xy.min(0) - .5).astype(int), 0)
        hi = np.minimum(np.floor(xy.max(0) - .5).astype(int) + 1, shape[::-1])
        if (lo >= hi).any():
            continue
        u, v = xy[1:] - xy[0]
        det = u[0] * v[1] - u[1] * v[0]
        if abs(det) < 1e-10:
            continue
        x = np.arange(lo[0], hi[0])[None, :] + .5 - xy[0, 0]
        y = np.arange(lo[1], hi[1])[:, None] + .5 - xy[0, 1]
        b = (x * v[1] - y * v[0]) / det
        c = (y * u[0] - x * u[1]) / det
        a = 1 - b - c
        iz = inverse_z[face]
        candidate = (a * iz[0] + b * iz[1] + c * iz[2]).astype(np.float32)
        region = np.s_[lo[1]:hi[1], lo[0]:hi[0]]
        update = (a >= -1e-8) & (b >= -1e-8) & (c >= -1e-8) & (candidate > depth[region])
        weighted = iz * limb_weights[face]
        is_limb = (a * weighted[0] + b * weighted[1] + c * weighted[2]) >= .5 * candidate
        depth[region][update] = candidate[update]
        limb[region][update] = is_limb[update]
    return depth, limb


def grid_targets(inverse_depth, limb, missing, grid=128, control_range=(-1., 1.), *, allow_empty_limb=False):
    """Average covered pixels, then extend limb depths by one grid cell."""
    h, w = inverse_depth.shape
    if h % grid or w % grid:
        raise ValueError('Image dimensions must be divisible by the readout grid')

    def pool(values):
        return values.reshape(grid, h // grid, grid, w // grid).sum((1, 3))

    body = inverse_depth > 0
    if not body.any():
        raise ValueError('Teacher mesh does not cover the image')
    low, high = inverse_depth[body].min(), inverse_depth[body].max()
    start, end = control_range
    normalized = start + (end - start) * (inverse_depth - low) / max(float(high - low), 1e-8)
    covered = pool(body)
    body_grid = pool(np.where(body, normalized, 0)) / np.maximum(covered, 1)
    hidden = pool(missing) > 0
    fit = (covered > 0) & ~hidden

    limb_pixels = limb & missing
    counts = pool(limb_pixels)
    source = counts > 0
    limb_grid = pool(np.where(limb_pixels, normalized, 0)) / np.maximum(counts, 1)
    if not source.any() and not allow_empty_limb:
        raise ValueError('Teacher limb does not cover any masked pixels')
    padded_source = np.pad(source, 1)
    padded_depth = np.pad(limb_grid, 1)
    support = source.copy()
    target = limb_grid.copy()
    for dy, dx in ((-1, 0), (0, -1), (0, 1), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
        region = np.s_[1+dy:1+dy+grid, 1+dx:1+dx+grid]
        new = padded_source[region] & hidden & ~support
        target[new] = padded_depth[region][new]
        support |= new
    return dict(body_depth=body_grid.astype(np.float32), limb_depth=target.astype(np.float32),
                fit=fit, support=support, limb_core=source)


def fit_alignment(prediction, body_depth, fit, limb_depth):
    """Fit one detached affine transform to the conditional RGB channel mean."""
    import torch

    with torch.no_grad():
        d = body_depth[fit].double()
        observed = prediction.detach()[1][:, fit].double()
        y = observed.mean(dim=0)
        count = d.numel()
        a, b = 1., 0.
        mode = 'no_visible_body'
        residual = None
        if count:
            centered = d - d.mean()
            variance = centered.square().mean()
            if count >= MIN_ALIGNMENT_PIXELS and float(variance) > 1e-8:
                a = float((centered * (y - y.mean())).mean() / variance)
                mode = 'scale_and_offset'
            else:
                mode = 'offset_only_few_pixels' if count < MIN_ALIGNMENT_PIXELS else 'offset_only_flat_depth'
            b = float((y - a * d).mean())
            residual = float((y - (a * d + b)).square().mean().sqrt())
        target = a * limb_depth + b
        return target, dict(depth_alignment_a=a, depth_alignment_b=b, depth_alignment_rmse=residual,
                            depth_alignment_pixels=count, depth_alignment_mode=mode)


def depth_loss(prediction, target, support):
    # Mean RGB error over supported pixels per branch, summed as in T4a.
    error = prediction.float()[..., support] - target.detach()[support]
    return error.square().mean((1, 2)).sum()


def loss_terms(pose_readout, pose_target, depth_readout, depth_target, support, pose_weight, depth_weight):
    from model import spatial_loss

    depth = depth_loss(depth_readout, depth_target, support)
    pose = spatial_loss(pose_readout, pose_target) if pose_weight else depth.new_zeros(())
    return pose + depth_weight * depth, pose, depth


def check_image(path, rgb, missing, inverse_depth, geometry, prediction, aligned, control_range):
    from PIL import Image, ImageDraw

    def gray(data, lo, hi, covered=None):
        scaled = np.clip((data - lo) / max(float(hi - lo), 1e-8), 0, 1)
        if covered is not None:
            scaled = np.where(covered, scaled, 0)
        return Image.fromarray(np.rint(scaled * 255).astype(np.uint8))

    shaded = rgb.copy()
    shaded[missing] = .5 * shaded[missing] + np.array([104, 24, 24])
    coverage = np.zeros((*geometry['support'].shape, 3), dtype=np.uint8)
    coverage[geometry['fit']] = (72, 122, 172)
    coverage[geometry['support']] = (129, 84, 26)
    coverage[geometry['limb_core']] = (255, 209, 70)
    covered = inverse_depth > 0
    depth = gray(inverse_depth, inverse_depth[covered].min(), inverse_depth[covered].max(), covered)
    lo, hi = control_range
    observed = gray(prediction[1].mean(0), lo, hi)
    target = gray(aligned, lo, hi, geometry['support'])
    panels = [('Masked input', Image.fromarray(shaded)),
              ('Fit (blue) / loss (gold)', Image.fromarray(coverage)),
              ('SMPL inverse depth', depth), ('B0 depth readout at step 50', observed),
              ('Teacher aligned to B0', target)]
    size = 320
    board = Image.new('RGB', (size * len(panels), size + 24), '#171c23')
    draw = ImageDraw.Draw(board)
    for i, (title, panel) in enumerate(panels):
        draw.text((size * i + 8, 5), title, fill='white')
        board.paste(panel.resize((size, size), Image.Resampling.NEAREST), (size * i, 24))
    board.save(path)


def prepare_checks(root, package, client, pipe, scheduler, pose_hooks, depth_head, common,
                   noise, available, rgb, missing, baseline_records, baseline_case, study, tensor_sha,
                   *, save_probe_geometry=False):
    """Render the fixed teachers and replay just enough unguided SDXL for the depth checks."""
    import torch
    from common import read_json, write_json
    from model import forward

    folder = root / 'depth_checks'
    folder.mkdir()
    results = {}
    conditions = {key: common[key] for key in ('text_embeds', 'time_ids')}
    control_range = depth_head[2]['control_range']
    for seed, reference in baseline_records.items():
        target = read_json(package / 'inputs' / f't4_target_seed{seed}.json')
        _, limb = limb_geometry(target['masked_bones'])
        mesh, render_info, _ = client.call('depth_teacher', available,
            target=str(package / 'inputs' / f'depth_teacher_seed{seed}.npz'), limb_joints=limb)
        grids = grid_targets(mesh['inverse_depth'], mesh['limb'], missing, control_range=control_range)
        if save_probe_geometry:
            body = mesh['inverse_depth'] > 0
            inverse_range = [mesh['inverse_depth'][body].min(), mesh['inverse_depth'][body].max()]
            np.savez_compressed(folder / f'probe_geometry_seed{seed}.npz',
                body_depth=grids['body_depth'], fit=grids['fit'], inverse_range=inverse_range,
                control_range=control_range)
        geometry = {key: torch.from_numpy(grids[key]).to(available.device)
                    for key in ('body_depth', 'fit', 'limb_depth', 'support')}
        geometry['support_pixels'] = int(grids['support'].sum())
        results[seed] = geometry
        s = scheduler(100)
        z = noise[seed].clone() * s.init_noise_sigma
        if tensor_sha(z) != reference['initial_sha256']:
            raise ValueError('B0 depth replay initial latent differs')
        with torch.no_grad():
            for index, t in enumerate(s.timesteps[:50]):
                inputs = (pipe, z, t, common['mask'], common['masked_image_latent'], common['context'], conditions)
                if index == 49:
                    eps, _, prediction = forward(*inputs, depth=depth_head)
                else:
                    # Preserve native sequential CFG without evaluating either readout.
                    eps, _ = forward(*inputs, feature_sink=lambda: None)
                z = s.step(eps, t, z).prev_sample
            pose_hooks.clear()
            aligned, fit = fit_alignment(prediction, geometry['body_depth'], geometry['fit'], geometry['limb_depth'])
        replay_hash = tensor_sha(z)
        matches = replay_hash == reference['step50_latent_sha256']
        prediction = prediction.cpu().numpy()
        aligned = aligned.cpu().numpy()
        check_image(folder / f'seed{seed}.png', rgb, missing, mesh['inverse_depth'], grids,
                    prediction, aligned, control_range)
        np.savez_compressed(folder / f'seed{seed}.npz', **grids, **mesh,
                            b0_depth_readout=prediction, aligned_depth=aligned)
        write_json(folder / f'seed{seed}.json', dict(render_info, **fit,
            depth_target_pixels=geometry['support_pixels'], teacher_npz_sha256=study['teacher_npz_sha256'][str(seed)],
            baseline_source=str(baseline_case), baseline_step=50, step50_latent_sha256=replay_hash,
            archived_step50_latent_sha256=reference['step50_latent_sha256'], exact_latent_match=matches))
        print('DEPTH CHECK', seed, 'B0 step 50 latent matches archive:', matches, flush=True)
    return results
