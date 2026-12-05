"""Depth raster, checkpoint and Spatial recipes for skeleton-map readout."""

from copy import deepcopy
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from geometry import LANDMARKS
from hybrik_service import render_pose
from kp25d_oracle import RECIPES as ORACLE_RECIPES, GRID, SIZE
from t4_geometry import FACE_OPENPOSE

FORMAT = 'sdxl-inpaint-skeleton-depth-v1'
CHANNELS = {'S25a': 1, 'S25b': 4}
LINKS = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9),
         (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17))
BODY_LINKS = np.array(LINKS[:12])
STEP_RULE = ORACLE_RECIPES['T4o_off']
CELL = SIZE // GRID


@dataclass(frozen=True)
class Recipe:
    rgb: str | None
    depth: str | None = None

    def protocol(self):
        return dict(STEP_RULE.protocol(), head=self.rgb, depth_head=self.depth,
                    loss=('full RGB MSE (both CFG branches)' if not self.depth else
                          'Z1n visible-body alignment and masked scene depth' if self.depth == 'scene' else
                          'full skeleton depth MSE (both CFG branches)' if not self.rgb else
                          'full RGB and skeleton depth MSE (both CFG branches)'),
                    normalize_components=bool(self.rgb and self.depth), depth_weight=1. if self.depth else 0.)


RECIPES = {'S25a': Recipe('official', 'S25a'), 'S25a_d': Recipe(None, 'S25a'),
           'S25b': Recipe('S25b', 'S25b'), 'S25b_rgb': Recipe('S25b'),
           'Z1o': Recipe('official', 'scene'), 'P2bo': Recipe('P2b')}


def openpose_depth(smpl_z, face_z=None):
    """Use kp25d canvas units and +z forward, with the hip midpoint at zero."""
    smpl_z = np.asarray(smpl_z)
    result = np.full(18, np.nan, dtype=float)
    for joint, point in LANDMARKS:
        result[point] = smpl_z[joint]
    result[1] = (smpl_z[16] + smpl_z[17]) / 2
    if face_z is not None:
        result[list(FACE_OPENPOSE)] = face_z
    return result - (smpl_z[1] + smpl_z[2]) / 2


def raster_depth(points, depths, scale, *, clip_joints=True):
    """Rasterize the native-width strokes, resolve depth, then pool onto the RGB ink."""
    points, depths = np.asarray(points, dtype=float), np.asarray(depths, dtype=float)
    if points.shape != (18, 2) or depths.shape != (18,) or not np.isfinite(scale) or scale <= 0:
        raise ValueError('Expected OpenPose18 points and depths with a positive fixed scale')
    valid = np.isfinite(points).all(axis=1)
    if clip_joints:
        valid &= ((points >= 0) & (points < SIZE)).all(axis=1)
    if not np.isfinite(depths[valid]).all():
        raise ValueError('Missing depth for a drawn OpenPose joint')
    rgb_ink = render_pose([point.tolist() if keep else None for point, keep in zip(points, valid)]).any(axis=-1)
    depth = np.full((SIZE, SIZE), np.inf, np.float32)
    owner = np.full((SIZE, SIZE), -1, np.int8)

    def paint(bounds, draw, values, joint):
        left, top = np.maximum(bounds[:2], 0)
        right, bottom = np.minimum(bounds[2:], SIZE)
        if left >= right or top >= bottom:
            return
        shape = (right - left, bottom - top)
        stencil = Image.new('1', shape)
        draw(ImageDraw.Draw(stencil), np.array([left, top]))
        y, x = np.nonzero(np.asarray(stencil))
        y, x = y + top, x + left
        z = np.asarray(values(x, y), dtype=np.float32)
        replace = z <= depth[y, x]
        depth[y[replace], x[replace]] = np.broadcast_to(z, x.shape)[replace]
        owner[y[replace], x[replace]] = joint

    for start, end in LINKS:
        if not (valid[start] and valid[end]):
            continue
        p, q = points[[start, end]]
        a, b = p.astype(int), q.astype(int)
        axis = q - p
        length = max(float(axis @ axis), 1e-12)
        bounds = np.r_[np.minimum(a, b) - 8, np.maximum(a, b) + 9]
        paint(bounds, lambda draw, offset: draw.line([tuple(a - offset), tuple(b - offset)], fill=1, width=8),
              lambda x, y: depths[start] + (depths[end] - depths[start]) *
              np.clip(((x - p[0]) * axis[0] + (y - p[1]) * axis[1]) / length, 0, 1), end)

    for joint in np.flatnonzero(valid):
        point = points[joint]
        corners = np.array([point - 7, point + 7]).astype(int)
        paint(np.r_[corners[0], corners[1] + 1],
              lambda draw, offset: draw.ellipse([tuple(p - offset) for p in corners], fill=1),
              lambda x, y: depths[joint], joint)

    output = np.zeros((GRID, GRID), np.float32)
    grid_owner = np.full((GRID, GRID), -1, np.int8)
    if rgb_ink.any():
        def tiles(array):
            return array.reshape(GRID, CELL, GRID, CELL).transpose(0, 2, 1, 3).reshape(GRID, GRID, -1)

        native_z, native_owner = tiles(depth), tiles(owner)
        front = native_z.argmin(axis=-1)[..., None]
        contributors = np.take_along_axis(native_owner, front, axis=-1)[..., 0]
        # Pool only the winning stroke within a cell, so crossing bones keep their depth order.
        occupancy = (native_owner == contributors[..., None]) & (native_owner >= 0)
        count = occupancy.sum(axis=-1)
        pooled = np.where(occupancy, native_z, 0).sum(axis=-1) / np.maximum(count, 1)
        fringe = np.argwhere(rgb_ink & (count == 0))
        if len(fringe):
            dense = np.argwhere(count > 0)
            closest = dense[((fringe[:, None] - dense) ** 2).sum(axis=-1).argmin(axis=-1)]
            pooled[tuple(fringe.T)] = pooled[tuple(closest.T)]
            contributors[tuple(fringe.T)] = contributors[tuple(closest.T)]
        output[rgb_ink] = np.clip(pooled[rgb_ink] * scale, -.999, .999)
        grid_owner[rgb_ink] = contributors[rgb_ink]
    return output, rgb_ink, grid_owner


def sample_depth(depth_map, points, support):
    """Bilinear samples at true joints, renormalized over foreground cells."""
    xy = np.asarray(points) / CELL - .5
    low = np.floor(xy).astype(int)
    fraction = xy - low
    values, weights = np.zeros(len(xy)), np.zeros(len(xy))
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        x, y = (low + (dx, dy)).T
        inside = (x >= 0) & (x < GRID) & (y >= 0) & (y < GRID)
        x, y = x.clip(0, GRID - 1), y.clip(0, GRID - 1)
        weight = (fraction[:, 0] if dx else 1 - fraction[:, 0]) * (fraction[:, 1] if dy else 1 - fraction[:, 1])
        weight *= inside & support[y, x]
        values += weight * depth_map[y, x]
        weights += weight
    return np.divide(values, weights, out=np.full_like(values, np.nan), where=weights > 0)


def bone_errors(xy, estimated, truth, box, common=None):
    a, b = BODY_LINKS.T
    inside = ((xy >= 0) & (xy < SIZE)).all(axis=-1)
    hidden = ((xy >= box[:2]) & (xy < box[2:])).all(axis=-1)
    support = inside[a] & inside[b] & hidden[b]
    if common is not None:
        support &= common
    planar = (xy[b] - xy[a]) / SIZE
    wanted = np.column_stack((planar, truth[b] - truth[a]))
    found = np.column_stack((planar, estimated[b] - estimated[a]))
    norm = np.linalg.norm(wanted, axis=-1) * np.linalg.norm(found, axis=-1)
    valid = support & np.isfinite(norm) & (norm > 1e-12)
    similarity = (wanted[valid] * found[valid]).sum(axis=-1) / norm[valid]
    return np.degrees(np.arccos(similarity.clip(-1, 1))), int(support.sum())


def training_config(p2b_config, variant):
    config = deepcopy(p2b_config)
    config['aggregation_kwargs']['output_head_channels'] = CHANNELS[variant]
    return config


def batch_sparse_weights(targets):
    import torch
    from readout_pose2d import sparse_weights

    count = sum(ink.sum((0, 2, 3)) for _, ink in targets)
    pixels = sum(ink.shape[0] * ink.shape[-2] * ink.shape[-1] for _, ink in targets)
    return torch.tensor([sparse_weights(int(n), pixels - int(n)) for n in count]).T[..., None, None]


def channel_sparse_loss(prediction, target, ink, weights):
    error = (prediction - target).square()
    return (error * weights[0].where(ink, weights[1])).sum((0, 2, 3))


def load_head(path, variant, pipe, hooks, official, calibration):
    import torch
    from readout_pose2d import head_config, make_head

    saved = torch.load(path, map_location='cpu', weights_only=True)
    config = saved['config']
    expected = training_config(head_config(official, pipe.unet), variant)
    if (saved['format'] != FORMAT or saved['variant'] != variant or saved['depth'] != calibration
            or any(config.get(key) != value for key, value in expected.items())
            or hooks.layers != list(zip(config['idxs'], config['dims']))):
        raise ValueError(f'Skeleton depth checkpoint mismatch: {path}')
    head = make_head(config, pipe.unet.device)
    head.load_state_dict(saved['aggregation_network'], strict=True)
    return head.eval().requires_grad_(False)
