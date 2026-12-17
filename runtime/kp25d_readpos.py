"""Depth sampling recipes and diagnostics for the F1 and F1pD comparisons."""

from dataclasses import dataclass
import numpy as np
import torch
import torch.nn.functional as F

from geometry import LANDMARKS, PARENTS
from kp25dF_direct import direct_protocol
from kp25dF_guidance import protocol as ef_protocol
from seq_depth import DepthLoss, relative_depth


@dataclass(frozen=True)
class Recipe:
    teacher: str
    head: str
    sampling: str
    direct: bool

    @property
    def base(self):
        return f'F1pkFD_{self.teacher}' if self.direct else f'F1kF_{self.teacher}'

    @property
    def control(self):
        if self.head == 'kp25dF':
            return self.base
        prefix = 'F1pD' if self.direct else 'F1'
        return f'{prefix}_{self.teacher}'

    def protocol(self):
        parent = direct_protocol(self.base) if self.direct else ef_protocol(self.base)
        return dict(parent, depth_head=self.head, depth_sampling=self.sampling)


RECIPES = {}
for teacher in ('or', 'oc'):
    for direct, prefix, suffix in ((False, 'F1', ''), (True, 'F1p', 'D')):
        for marker, sampling in (('', 'teacher'), ('H', 'H'), ('R', 'R')):
            for name, head in (('', 'kp25d_v2'), ('kF', 'kp25dF')):
                if marker or not name:
                    RECIPES[f'{prefix}{marker}{name}{suffix}_{teacher}'] = Recipe(teacher, head, sampling, direct)


def heat_weights(maps):
    heat = maps[0, :24].detach().float()
    # Match the trained decoder, including its log-softmax then exp.
    return heat.flatten(-2).log_softmax(dim=-1).exp().reshape_as(heat)


def weighted_depth(depth, weights):
    return (weights.detach() * depth).sum(dim=(-2, -1))


def sample_depth(maps, grid):
    return F.grid_sample(maps[0, 24:, None], grid, mode='bilinear',
                         padding_mode='border', align_corners=False).reshape(24)


# Match the segment drawing order in hybrik_service.render_pose.
# Include the face and keypoint palette entries when assigning the nearest color.
COLORED_LIMBS = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7),
                 (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13))
PALETTE = np.array([(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0),
                    (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85),
                    (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255),
                    (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255),
                    (255, 0, 170), (255, 0, 85)], dtype=np.float32) / 255
SMPL_FOR_OP = dict((op, smpl) for smpl, op in LANDMARKS)


def color_segments(hits, strength):
    """Find elongated 8-connected components in one color band."""
    pixels = set(map(tuple, np.argwhere(hits)))
    while pixels:
        start = min(pixels)
        pixels.remove(start)
        component = [start]
        for y, x in component:
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                neighbor = (y + dy, x + dx)
                if neighbor in pixels:
                    pixels.remove(neighbor)
                    component.append(neighbor)
        if len(component) < 3:
            continue
        y, x = np.asarray(component).T
        weight = strength[y, x].astype(np.float64)
        xy = np.column_stack((x, y)) + .5
        center = np.average(xy, axis=0, weights=weight)
        centered = xy - center
        variance, axes = np.linalg.eigh((centered * weight[:, None]).T @ centered / weight.sum())
        if variance[1] < .6 or variance[1] < 2 * variance[0]:
            continue
        proj = centered @ axes[:, 1]
        order = np.argsort(proj, kind='stable')
        limits = np.searchsorted(np.cumsum(weight[order]), [.035 * weight.sum(), .965 * weight.sum()])
        ends = center + proj[order[limits], None] * axes[:, 1]
        yield weight.sum(), ends


def rgb_positions(rgb, mask, teacher, used):
    """Return canvas-fraction endpoints and a per-joint fallback mask."""
    rgb = np.clip(np.asarray(rgb, dtype=np.float32), 0, 1)
    height, width = mask.shape
    size = np.array([width, height])
    coords = teacher.copy()
    fallback = np.ones(24, dtype=bool)
    if not mask.any():
        return coords, fallback
    low, high = rgb.min(axis=-1), rgb.max(axis=-1)
    strength = high - low
    cutoff = max(.035, .12 * np.quantile(strength[mask], .998))
    y, x = np.nonzero(mask & (strength >= cutoff) & (strength >= .32 * high))
    hue = (rgb[y, x] - low[y, x, None]) / strength[y, x, None]
    distance = ((hue[:, None] - PALETTE) ** 2).sum(axis=-1)
    closest = distance.argmin(axis=1)
    close = distance[np.arange(len(y)), closest] <= .09
    bands = np.full(mask.shape, -1)
    bands[y[close], x[close]] = closest[close]
    candidates = {}
    for color, (op_parent, op_child) in enumerate(COLORED_LIMBS):
        parent, child = SMPL_FOR_OP.get(op_parent), SMPL_FOR_OP[op_child]
        endpoints = (parent, child)
        if not any(joint in used for joint in endpoints):
            continue
        segment = max(color_segments(bands == color, strength), key=lambda item: item[0], default=None)
        if segment is None:
            continue
        weight, ends = segment
        forward = sum(np.linalg.norm(ends[i] - teacher[joint] * size)
                      for i, joint in enumerate(endpoints) if joint is not None)
        reverse = sum(np.linalg.norm(ends[1-i] - teacher[joint] * size)
                      for i, joint in enumerate(endpoints) if joint is not None)
        if reverse < forward:
            ends = ends[::-1]
        for joint, point in zip(endpoints, ends):
            if joint not in used:
                continue
            px, py = np.floor(point).astype(int)
            if not (0 <= px < width and 0 <= py < height and mask[py, px]):
                continue
            # Prefer the joint's own incoming anatomical edge over neighbor edges.
            rank = (joint == child and parent is not None and PARENTS[child] == parent, weight)
            if joint not in candidates or rank > candidates[joint]:
                candidates[joint] = rank
                coords[joint], fallback[joint] = point / size, False
    return coords, fallback


class ReadPositionLoss(DepthLoss):
    def __init__(self, points, hidden, pixel_mask, device, sampling):
        super().__init__(points, hidden, device)
        self.used = np.unique(np.r_[self.children, PARENTS[self.children]])
        self.teacher_xy = np.asarray(points[:, :2], dtype=np.float32)
        self.mask = np.asarray(pixel_mask) > 127
        self.rgb_masks = {}
        self.sampling = sampling
        self.r_grid = None

    def positions(self, readout):
        rgb = readout[1].detach().float().permute(1, 2, 0).cpu().numpy() + .5
        shape = rgb.shape[:2]
        if shape not in self.rgb_masks:
            # Select RGB grid cells by their center in the original binary mask.
            h, w = self.mask.shape
            y = ((np.arange(shape[0]) + .5) * h / shape[0]).astype(int)
            x = ((np.arange(shape[1]) + .5) * w / shape[1]).astype(int)
            self.rgb_masks[shape] = self.mask[np.ix_(y, x)]
        xy, fallback = rgb_positions(rgb, self.rgb_masks[shape], self.teacher_xy, self.used)
        grid = (torch.as_tensor(xy, device=self.grid.device) * 2 - 1).view(24, 1, 1, 2)
        return xy, fallback, grid

    def __call__(self, maps, target):
        if self.sampling == 'teacher':
            return super().__call__(maps, target)
        if self.sampling == 'H':
            sampled = weighted_depth(maps[0, 24:].float(), heat_weights(maps))
        else:
            sampled = sample_depth(maps, self.r_grid)
        goal = torch.as_tensor(target, dtype=sampled.dtype, device=sampled.device)
        return (relative_depth(sampled, self.children) - goal).abs().mean()

    @torch.no_grad()
    def diagnostics(self, maps, readout, dest, step):
        maps = maps.detach()
        xy, fallback, self.r_grid = self.positions(readout)
        prob = heat_weights(maps)
        depth = maps[0, 24:].detach().float()
        h, w = prob.shape[-2:]
        peak = prob[self.used].flatten(-2).argmax(-1).cpu().numpy()
        peak_xy = (np.column_stack((peak % w, peak // w)) + .5) / [w, h]
        teacher = self.teacher_xy[self.used]
        weights = prob[self.used].cpu().numpy()
        mass = []
        for weight, (x, y) in zip(weights, np.floor(teacher * [w, h]).astype(int)):
            mass.append(float(weight[max(0, y-1):y+2, max(0, x-1):x+2].sum()))
        found = ~fallback[self.used]
        r_distance = np.linalg.norm((xy[self.used] - teacher) * 1024, axis=-1)
        arrays = dict(joints=self.used, hidden_children=self.children, heat_logits=maps[0, self.used].cpu().numpy(),
                      heat_weights=weights, depth=depth[self.used].cpu().numpy(), teacher_xy=teacher,
                      heat_peak_xy=peak_xy, rgb_xy=xy[self.used], rgb_fallback=~found)
        folder = dest / 'kp25d_maps'
        folder.mkdir(exist_ok=True)
        np.savez_compressed(folder / f'step_{step:03d}.npz', **arrays)
        values = {'teacher': sample_depth(maps, self.grid), 'H': weighted_depth(depth, prob),
                  'R': sample_depth(maps, self.r_grid)}
        return dict(sampling=self.sampling, hidden_children=self.children.tolist(), joints=self.used.tolist(),
                    relative_depth={key: relative_depth(value, self.children).cpu().tolist()
                                    for key, value in values.items()},
                    teacher_heat_mass_3x3=mass,
                    heat_peak_to_teacher_px=np.linalg.norm((peak_xy - teacher) * 1024, axis=-1).tolist(),
                    rgb_to_teacher_px=[float(value) if available else None for value, available in zip(r_distance, found)],
                    rgb_fallback_joints=self.used[~found].tolist(), rgb_fallback_count=int((~found).sum()),
                    rgb_fallback_fraction=float((~found).mean()))
