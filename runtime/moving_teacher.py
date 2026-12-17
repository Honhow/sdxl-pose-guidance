"""Occluded pose updates and experiment identities."""

from dataclasses import dataclass

import numpy as np

from geometry import qmat, fk, unit

POSE_FIELDS = ('q24', 'rest', 'beta', 'root', 'focal', 'principal')
CONTROLS = ('B0_sdxl_baseline', 'F1pkFD_oc', 'Y1pRD_oc')


@dataclass(frozen=True)
class Recipe:
    base: str
    rule: str
    direct: str
    alpha: float = .3

    @property
    def scene(self):
        return self.base == 'Y1pRD_oc'

    def protocol(self):
        from kp25dF_direct import direct_protocol
        from official_readpos import RECIPES as READPOS

        parent = READPOS[self.base].protocol() if self.scene else direct_protocol(self.base)
        return dict(parent=self.base, parent_recipe=parent, teacher='oc', alpha=self.alpha,
                    update_rule=self.rule, direct_goal=self.direct,
                    initial_targets=dict(rgb='P', depth='P', direct='P*' if self.direct == 'a' else 'projection of theta'),
                    updated_targets=dict(rgb='q', depth='q', direct='q' if self.direct == 'a' else 'projection of theta'),
                    projection=dict(teacher='masked rotations and black-input visible anchors',
                                    direct='masked rotations, native preview geometry and no teacher anchors'),
                    update_phase='after Direct, before Euler')


RECIPES = {
    f'{base[:-3]}_{rule}{direct}_oc': Recipe(base, rule, direct)
    for base in CONTROLS[1:] for rule in ('m0', 'm1', 'm2') for direct in ('a', 'b')
}


def slerp(start, end, alpha):
    """Shortest-arc interpolation of unit wxyz quaternions."""
    if alpha == 0:
        return start.copy()
    if alpha == 1:
        return end.copy()
    a, b = unit(start), unit(end)
    dot = (a * b).sum(axis=-1, keepdims=True)
    b = np.where(dot < 0, -b, b)
    dot = np.abs(dot).clip(0, 1)
    angle = np.arccos(dot)
    sine = np.sin(angle)
    weight_a = np.sin((1 - alpha) * angle) / np.maximum(sine, 1e-8)
    weight_b = np.sin(alpha * angle) / np.maximum(sine, 1e-8)
    value = np.where(sine < 1e-8, (1 - alpha) * a + alpha * b, weight_a * a + weight_b * b)
    return unit(value).astype(start.dtype, copy=False)


def mixed_pose(initial, current, reading, free, rule, alpha):
    """Return the input to NRDF with the archived visible rotations already pinned."""
    if rule not in ('m0', 'm1', 'm2') or not 0 <= alpha <= 1:
        raise ValueError('Invalid moving teacher recipe')
    result = initial.copy()
    if rule == 'm2':
        result[free] = reading[free]
    else:
        start = initial if rule == 'm0' else current
        result[free] = slerp(start[free], reading[free], alpha)
    return result


def frozen_geometry(initial, q):
    geometry = {key: initial[key].copy() for key in POSE_FIELDS}
    geometry['q24'][1:22] = q
    return geometry


def assert_pinned(initial, projected, free):
    locked = np.ones(24, dtype=bool)
    locked[np.asarray(free) + 1] = False
    full = projected['q24'].copy()
    full[1:22] = projected['qtarget']
    expected = frozen_geometry(initial, initial['qtarget'])
    if any(not np.array_equal(expected[key], projected[key]) for key in POSE_FIELDS if key != 'q24'):
        raise ValueError('Moving teacher changed its step-zero shape or camera')
    if not np.array_equal(full[locked], expected['q24'][locked]):
        raise ValueError('Moving teacher changed a locked rotation')


def joints_for(geometry, q):
    full = frozen_geometry(geometry, q)['q24']
    return fk(geometry['rest'], qmat(full)) + geometry['root']

def project_update(initial, current, reading, free, rule, alpha, project):
    if rule == 'm0' and alpha == 0:
        # Keep the exact archived fit in the fixed-control limit.
        return {'qtarget': initial['qtarget']}, {}
    q = mixed_pose(initial['qtarget'], current, reading, free, rule, alpha)
    fitted, info = project(frozen_geometry(initial, q), free)
    assert_pinned(initial, fitted, free)
    return fitted, info
