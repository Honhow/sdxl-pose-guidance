"""Shared recipes and geometry for the fixed clean-image HybrIK experiment."""

from dataclasses import dataclass
import math

import numpy as np

from geometry import PARENTS


SIZE = 1024
GRID = 128
CASES = ('ann_430225/lower_right_region', 'ann_477320/arm')
SEEDS = (100, 101)
EVERY5 = tuple(range(5, 51, 5))
RG_STEPS = tuple(range(1, 51))
RG_LR = .02
UNIT_SCALE = 1 / sum(1 / step for step in EVERY5)
FIGURE_STEPS = (5, 30, 50)
KP_SOURCE = 'readout_kp25d_v2_20261129_060311_ws2'


@dataclass(frozen=True)
class Recipe:
    head: str
    schedule: str = 'reciprocal'
    scale: float = 1.

    @property
    def steps(self):
        return RG_STEPS if self.schedule == 'official_adamw' else EVERY5

    def step_size(self, step):
        return RG_LR if self.schedule == 'official_adamw' else self.scale / step

    def protocol(self):
        official = self.schedule == 'official_adamw'
        return dict(head=self.head, schedule=self.schedule, active_steps=list(self.steps),
                    optimizer='official_adamw' if official else 'masked_rms_gd',
                    scale=self.scale, nominal_total=math.fsum(map(self.step_size, self.steps)),
                    adamw=dict(lr=RG_LR, weight_decay=0., betas=[.9, .999],
                               eps=1e-8, fresh_each_step=True) if official else None,
                    loss='kp25d_v2_loss (conditional)' if self.head == 'kp25d_v2' else 'full RGB MSE (both CFG branches)',
                    updates_per_step=1, latent_support='inside mask', nrdf=False, direct=False)


RECIPES = dict(K25o=Recipe('kp25d_v2'), K25ot1=Recipe('kp25d_v2', scale=UNIT_SCALE),
               T4o_off=Recipe('official'), K25oRG=Recipe('kp25d_v2', 'official_adamw'),
               T4oRG_off=Recipe('official', 'official_adamw'))


def target_points(label):
    """Apply the EFT label convention to a perspective HybrIK reading.

    The label's xy and focal have already been mapped to the inpainting canvas.
    Focal-x divided by pelvis camera z is the horizontal pixel scale at the
    pelvis, the perspective analogue of the EFT weak-perspective scale.
    """
    uv = np.asarray(label['uv'], dtype=np.float64)
    root = np.asarray(label['root'], dtype=np.float64)
    focal = np.asarray(label['focal'], dtype=np.float64)
    offsets = np.asarray(label['directions'], dtype=np.float64) * np.asarray(label['lengths'])[:, None]
    joints = np.zeros((24, 3))
    for child, parent in enumerate(PARENTS[1:], 1):
        joints[child] = joints[parent] + offsets[child - 1]
    if (uv.shape != (24, 2) or root.shape != (3,) or focal.shape != (2,) or
            not np.isfinite(np.r_[uv.ravel(), root, focal, joints.ravel()]).all() or
            root[2] <= 0 or np.any(focal <= 0)):
        raise ValueError('Invalid clean HybrIK geometry')
    return (np.column_stack((uv, joints[:, 2] * focal[0] / root[2])) / SIZE).astype(np.float32), joints


def hidden_joints(points, box):
    xy = points[:, :2] * SIZE
    return ((xy >= box[:2]) & (xy < box[2:])).all(axis=-1)


def bone_angles(predicted, reference, hidden):
    bones = [j for j in range(1, 24) if hidden[j]]
    left = predicted[1:] - predicted[PARENTS[1:]]
    right = reference[1:] - reference[PARENTS[1:]]
    norms = np.linalg.norm(left, axis=1) * np.linalg.norm(right, axis=1)
    if np.any(norms <= 1e-10):
        raise ValueError('Degenerate HybrIK bone')
    degrees = np.degrees(np.arccos(np.clip((left * right).sum(1) / norms, -1, 1)))
    return dict(hybrik_to_oracle_deg=float(degrees.mean()),
                hybrik_hidden_to_oracle_deg=float(degrees[np.array(bones) - 1].mean()) if bones else None,
                hybrik_hidden_bones=len(bones))


def draw_smpl(draw, xy, hidden=None):
    for child, parent in enumerate(PARENTS[1:], 1):
        color = '#ff992a' if hidden is not None and hidden[child] else '#00d7f0'
        draw.line((tuple(xy[parent]), tuple(xy[child])), fill=color, width=5)
    for x, y in xy:
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill='white')
