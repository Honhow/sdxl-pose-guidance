"""Official pose read-position recipes and scene-depth support transport."""

from dataclasses import dataclass

import numpy as np
import torch
import torch.nn.functional as F

from depth_readout import depth_loss, fit_alignment
from kp25dF_direct import direct_protocol
from kp25d_readpos import COLORED_LIMBS, PALETTE, color_segments
from official_depth_order import RECIPES as SCENE_RECIPES
from seq_depth_1to1 import RECIPES as POINT_RECIPES


@dataclass(frozen=True)
class Recipe:
    teacher: str
    head: str
    sampling: str
    direct: bool

    @property
    def control(self):
        prefix = ('Y1pD' if self.direct else 'Y1') if self.head == 'scene' else ('E1pD' if self.direct else 'E1')
        return f'{prefix}_{self.teacher}'

    @property
    def scene_base(self):
        return SCENE_RECIPES[f'Y1{"p" if self.direct else ""}_{self.teacher}']

    def protocol(self):
        if self.head == 'scene':
            base = direct_protocol(self.control) if self.direct else self.scene_base.protocol()
        else:
            rgb_depth = dict(POINT_RECIPES['E1p' if self.direct else 'E1'].protocol(), teacher=self.teacher)
            base = dict(direct_protocol(f'F1pkFD_{self.teacher}'), rgb_depth=rgb_depth) if self.direct else rgb_depth
        return dict(base, depth_head=self.head, depth_sampling=self.sampling)


RECIPES = {'E1_oc': Recipe('oc', 'kp25d_v2', 'teacher', False)}
for kind in ('or', 'oc'):
    for suffix, sampling in (('', 'teacher'), ('H', 'H'), ('R', 'R')):
        if suffix:
            RECIPES[f'E1{suffix}_{kind}'] = Recipe(kind, 'kp25d_v2', sampling, False)
        RECIPES[f'E1p{suffix}D_{kind}'] = Recipe(kind, 'kp25d_v2', sampling, True)
    RECIPES[f'Y1R_{kind}'] = Recipe(kind, 'scene', 'R', False)
    RECIPES[f'Y1pRD_{kind}'] = Recipe(kind, 'scene', 'R', True)


def read_segments(readout, missing, bones, teacher):
    """Localize the same colored components as kp25d R, retaining each bone's own endpoints."""
    rgb = np.clip(readout[1].detach().float().permute(1, 2, 0).cpu().numpy() + .5, 0, 1)
    height, width = rgb.shape[:2]
    h, w = missing.shape
    y = ((np.arange(height) + .5) * h / height).astype(int)
    x = ((np.arange(width) + .5) * w / width).astype(int)
    mask = missing[np.ix_(y, x)]
    if not mask.any():
        return [None] * len(bones)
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
    colors = {bone: index for index, bone in enumerate(COLORED_LIMBS)}
    size = np.array([width, height])
    found = []
    for bone, reference in zip(bones, teacher):
        color = colors.get(bone)
        segment = (max(color_segments(bands == color, strength), key=lambda item: item[0], default=None)
                   if color is not None else None)
        if segment is None:
            found.append(None)
            continue
        ends = segment[1]
        reverse = np.linalg.norm(ends[::-1] - reference * size, axis=1).sum()
        forward = np.linalg.norm(ends - reference * size, axis=1).sum()
        if reverse < forward:
            ends = ends[::-1]
        px, py = np.floor(ends).astype(int).T
        inside = ((0 <= px) & (px < width) & (0 <= py) & (py < height)).all()
        found.append(ends / size if inside and mask[py, px].all() else None)
    return found


def segment_coordinates(cells, ends):
    vector = ends[1] - ends[0]
    length = torch.linalg.vector_norm(vector).clamp_min(1e-6)
    unit = vector / length
    normal = torch.stack((-unit[1], unit[0]))
    offset = cells - ends[0]
    return (offset @ unit) / length, offset @ normal, normal


class SceneBands:
    """Warp each masked SMPL strip in longitudinal t and signed transverse pixels."""

    def __init__(self, scene, pixel_mask, bones, teacher_xy):
        self.scene = scene
        self.bones = tuple(map(tuple, bones))
        self.reference = np.asarray(teacher_xy, dtype=np.float64)[np.asarray(self.bones)]
        if not len(self.bones) or not np.isfinite(self.reference).all():
            raise ValueError('Expected finite teacher endpoints for masked bones')
        self.missing = np.asarray(pixel_mask) > 127
        depth, support = scene['limb_depth'], scene['support']
        height, width = support.shape
        self.size = depth.new_tensor([width, height])
        ys, xs = torch.meshgrid(torch.arange(height, device=depth.device) + .5,
                                torch.arange(width, device=depth.device) + .5, indexing='ij')
        self.cells = torch.stack((xs, ys), dim=-1).to(depth)
        self.hole = torch.as_tensor(
            self.missing.reshape(height, self.missing.shape[0] // height,
                                 width, self.missing.shape[1] // width).any(axis=(1, 3)),
            device=depth.device)
        self.ends = torch.as_tensor(self.reference, dtype=depth.dtype, device=depth.device) * self.size
        distance = torch.stack([self.distance(ends) for ends in self.ends])
        self.owner = distance.argmin(dim=0)

    def distance(self, ends):
        t, _, _ = segment_coordinates(self.cells, ends)
        closest = ends[0] + t.clamp(0, 1)[..., None] * (ends[1] - ends[0])
        return (self.cells - closest).square().sum(dim=-1)

    @torch.no_grad()
    def transport(self, detected):
        depth, support = self.scene['limb_depth'], self.scene['support']
        if all(ends is None or np.array_equal(ends, reference) for ends, reference in zip(detected, self.reference)):
            return support, depth, [ends is None for ends in detected]

        best = torch.full_like(depth, torch.inf)
        output = torch.zeros_like(depth)
        fallback = []
        for index, found in enumerate(detected):
            reference = self.ends[index]
            region = support & (self.owner == index)
            ends = torch.as_tensor(found, device=depth.device, dtype=depth.dtype) * self.size if found is not None else reference
            moved = (found is not None and not np.array_equal(found, self.reference[index])
                     and np.linalg.norm(found[1] - found[0]) > 1e-6)
            if moved:
                # Inverse warp preserves the band's perpendicular width and the parent-to-child t.
                t, across, _ = segment_coordinates(self.cells, ends)
                _, _, normal = segment_coordinates(self.cells, reference)
                points = reference[0] + t[..., None] * (reference[1] - reference[0]) + across[..., None] * normal
                grid = (2 * points / self.size - 1)[None]
                planes = torch.stack((region.to(depth.dtype), torch.where(region, depth, 0.)))[None]
                band = (F.grid_sample(planes[:, :1], grid, mode='nearest', align_corners=False)[0, 0] > .5) & self.hole
                weights, weighted_depth = F.grid_sample(planes, grid, align_corners=False)[0]
                values = weighted_depth / weights.clamp_min(1e-8)
                moved = bool(band.any()) or not bool(region.any())
            if not moved:
                band, values, ends = region, depth, reference
            fallback.append(found is None or (not moved and not np.array_equal(found, self.reference[index])))
            distance = self.distance(ends)
            take = band & (distance < best)
            output = torch.where(take, values, output)
            best = torch.where(take, distance, best)
        return torch.isfinite(best), output, fallback

    @torch.no_grad()
    def objective(self, prediction, readout, sampling, dest, step):
        scene = self.scene
        teacher_goal, alignment = fit_alignment(prediction, scene['body_depth'], scene['fit'], scene['limb_depth'])
        found = read_segments(readout, self.missing, self.bones, self.reference)
        r_support, r_depth, fallback = self.transport(found)
        r_goal = alignment['depth_alignment_a'] * r_depth + alignment['depth_alignment_b']
        conditional = prediction[1].float().mean(0)
        supports = {'teacher': scene['support'], 'R': r_support}
        goals = {'teacher': teacher_goal, 'R': r_goal}
        readings = {}
        for method, support in supports.items():
            values, target = conditional[support], goals[method][support]
            readings[method] = dict(pixels=int(support.sum()), prediction_mean=float(values.mean()),
                                    target_mean=float(target.mean()), bias=float((values - target).mean()),
                                    mae=float((values - target).abs().mean()),
                                    rmse=float((values - target).square().mean().sqrt()))
        folder = dest / 'scene_maps'
        folder.mkdir(exist_ok=True)
        np.savez_compressed(folder / f'step_{step:03d}.npz', prediction=conditional.cpu().numpy(),
                            teacher_support=supports['teacher'].cpu().numpy(), teacher_target=teacher_goal.cpu().numpy(),
                            r_support=r_support.cpu().numpy(), r_target=r_goal.cpu().numpy())
        distances = [float(np.linalg.norm((ends - base) * 1024, axis=-1).mean()) if not fail else None
                     for ends, base, fail in zip(found, self.reference, fallback)]
        diagnostics = dict(sampling=sampling, support_stats=readings, rgb_bones=self.bones,
                           rgb_bone_to_teacher_px=distances, rgb_fallback_bones=[
                               bone for bone, fail in zip(self.bones, fallback) if fail],
                           rgb_fallback_count=sum(fallback), rgb_fallback_fraction=sum(fallback) / len(fallback))
        support, goal = supports[sampling], goals[sampling]
        return (lambda value: depth_loss(value, goal, support),
                dict(alignment, depth_target_pixels=int(support.sum()), read_positions=diagnostics))
