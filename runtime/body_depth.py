"""Body-depth head, torso units and detached RGB bone-band objectives."""

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw
from torch import nn

from common import digest, read_json
from geometry import LANDMARKS
from official_readpos import read_segments
from readout_kp25d_v2 import FORMAT as V2_FORMAT, GRID, KP25DV2Head, kp25d_v2_config

FORMAT = 'sdxl-inpaint-smpl-body-depth'
CANVAS = 1024
BAND_WIDTH = 8  # hybrik_service.render_pose
MAP_STEPS = (10, 30, 50)


def torso_length(joints):
    length = float(np.linalg.norm((joints[16] + joints[17]) / 2 - joints[0]))
    if not np.isfinite(length) or length <= 1e-8:
        raise ValueError('Invalid SMPL torso length')
    return length


def torso_depth(z, joints):
    return (z - joints[0, 2]) / torso_length(joints)


def body_config(spatial_path, unet):
    return dict(kp25d_v2_config(spatial_path, unet), format=FORMAT,
                channel_order=['relative_surface_depth', 'body_mask_logit'],
                coordinates='z forward, pelvis-relative in 3D torso lengths',
                decoder='identity depth and sigmoid mask')


class BodyDepthHead(KP25DV2Head):
    def __init__(self, config, device):
        if config['format'] != FORMAT:
            raise ValueError('Unexpected body-depth checkpoint')
        super().__init__(dict(config, format=V2_FORMAT), device)
        self.output[-1] = nn.Conv2d(self.output[-1].in_channels, 2, 1).to(device=device)

    @staticmethod
    def decode(maps):
        return maps[:, 0], maps[:, 1].sigmoid()


def load_body_head(root, pipe, hooks, spatial_path):
    path = root / 'best.pt'
    sha = digest(path)
    if sha != read_json(root / 'training_complete.json')['checkpoint_sha256']:
        raise ValueError('Body-depth checkpoint differs from the published training result')
    saved = torch.load(path, map_location='cpu', weights_only=True)
    config = body_config(spatial_path, pipe.unet)
    if (any(saved['config'].get(key) != value for key, value in config.items())
            or hooks.layers != list(zip(config['idxs'], config['dims']))):
        raise ValueError('Body-depth feature or SDXL snapshot mismatch')
    head = BodyDepthHead(config, pipe.unet.device)
    head.load_state_dict(saved['head'], strict=True)
    return head.eval().requires_grad_(False), sha


def training_losses(maps, depth, body):
    foreground = body.bool()
    positives = foreground.sum()
    negatives = foreground.numel() - positives
    depth_l1 = ((maps[:, 0] - depth).abs() * foreground).sum() / positives.clamp_min(1)
    # Equal weight for each present class, with a defined loss for cropped-out bodies.
    bce = F.binary_cross_entropy_with_logits(maps[:, 1], body.to(maps), reduction='none')
    balanced = ((bce * foreground).sum() / positives.clamp_min(1)
                + (bce * ~foreground).sum() / negatives.clamp_min(1))
    balanced = balanced / ((positives > 0).int() + (negatives > 0).int())
    return depth_l1, balanced


def interpolate_depth(t, endpoints):
    return (1 - t) * endpoints[0] + t * endpoints[1]


class BoneBands:
    def __init__(self, mask, bones, teacher_xy, joints, grid=GRID):
        self.missing = np.asarray(mask) > 127
        self.bones = tuple(map(tuple, bones))
        self.reference = np.asarray(teacher_xy, dtype=np.float64)[np.asarray(self.bones)] / CANVAS
        if self.missing.shape != (CANVAS, CANVAS) or not np.isfinite(self.reference).all():
            raise ValueError('Expected finite teacher bones and a 1024px mask')
        depth = torso_depth(joints[:, 2], joints)
        smpl = {op: idx for idx, op in LANDMARKS}
        # The rendered neck is the shoulder midpoint.
        openpose_z = {op: depth[idx] for op, idx in smpl.items()}
        openpose_z[1] = (depth[16] + depth[17]) / 2
        self.depths = np.asarray([[openpose_z[a], openpose_z[b]] for a, b in self.bones])
        self.grid = grid

    def raster(self, endpoints):
        ends = endpoints * CANVAS
        image = Image.new('1', (CANVAS, CANVAS))
        ImageDraw.Draw(image).line(list(map(tuple, ends)), fill=1, width=BAND_WIDTH)
        y, x = np.nonzero(np.asarray(image) & self.missing)
        offset = np.column_stack((x + .5, y + .5)) - ends[0]
        vector = ends[1] - ends[0]
        t = np.clip(offset @ vector / max(vector @ vector, 1e-12), 0, 1)
        cells = (y * self.grid // CANVAS) * self.grid + x * self.grid // CANVAS
        return cells, t

    @torch.no_grad()
    def support(self, readout):
        found = (self.reference if getattr(self, "anchored_positions", False) else
                 read_segments(readout, self.missing, self.bones, self.reference))
        counts = np.zeros(self.grid**2, dtype=np.int64)
        totals = np.zeros(self.grid**2)
        fallback = []
        for bone, detected, reference, depth in zip(self.bones, found, self.reference, self.depths):
            cells, t = self.raster(detected if detected is not None else reference)
            if detected is None or not len(cells):
                fallback.append(list(bone))
                if detected is not None:
                    cells, t = self.raster(reference)
            counts += np.bincount(cells, minlength=len(counts))
            totals += np.bincount(cells, weights=interpolate_depth(t, depth), minlength=len(counts))
        support = counts > 0
        goal = totals / np.maximum(counts, 1)
        support = torch.as_tensor(support.reshape(self.grid, self.grid), device=readout.device)
        goal = torch.as_tensor(goal.reshape(self.grid, self.grid), device=readout.device, dtype=torch.float32)
        return support, goal, dict(band_pixels=int(support.sum()), rgb_fallback_bones=fallback,
                                   rgb_fallback_fraction=len(fallback) / len(self.bones))


def band_losses(maps, support, goal):
    depth, logits = maps[0].float()
    count = support.sum().clamp_min(1)
    return (((depth - goal).abs() * support).sum() / count,
            (F.softplus(-logits) * support).sum() / count)


def band_metrics(maps, support, goal):
    if not support.any():
        return dict(depth_mae=None, mean_mask_probability=None)
    depth, logits = maps[0].float()
    return dict(depth_mae=float((depth[support] - goal[support]).abs().mean()),
                mean_mask_probability=float(logits[support].sigmoid().mean()))


def depth_image(value, covered=None):
    scaled = np.clip((np.asarray(value) + 1) / 2, 0, 1)
    if covered is not None:
        scaled = np.where(covered, scaled, 0)
    return probability_image(scaled)


def probability_image(value):
    return Image.fromarray(np.rint(np.clip(value, 0, 1) * 255).astype(np.uint8))
