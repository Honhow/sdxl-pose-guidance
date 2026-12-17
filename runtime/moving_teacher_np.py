"""Recipes and pose composition for the joint n/p batch."""

import numpy as np

from moving_teacher import CONTROLS, POSE_FIELDS, slerp
from moving_teacher_n import MATCHED, RECIPES as N_RECIPES, PreDirectRecipe


class ProjectedRecipe(PreDirectRecipe):
    @property
    def updates_teacher(self):
        return True

    def protocol(self):
        record = super().protocol()
        record.update(update_reading='direct_projection_P', nrdf_projections_per_guidance_step=1)
        record['projection']['teacher'] = 'reuse P; blend masked rotations in preview geometry'
        return record


P_MATCHED = {label.replace('_n', '_p'): label for label in MATCHED}
P_RECIPES = {
    label: ProjectedRecipe(N_RECIPES[matched].base, N_RECIPES[matched].rule, 'b',
                           1. if N_RECIPES[matched].rule == 'm2' else .3)
    for label, matched in P_MATCHED.items()
}
P_FOR_N = {matched: label for label, matched in P_MATCHED.items()}
RECIPES = {}
for label, recipe in N_RECIPES.items():
    RECIPES[label] = recipe
    if label in P_FOR_N:
        RECIPES[P_FOR_N[label]] = P_RECIPES[P_FOR_N[label]]

def display_rows(base):
    labels = [label for label, recipe in N_RECIPES.items() if recipe.base == base and label in MATCHED]
    triplets = [(MATCHED[label], label, P_FOR_N[label]) for label in labels]
    return (*triplets[0], *triplets[1]), (*triplets[2], f'{base[:-3]}_nfb_oc')


DISPLAY = (CONTROLS, *(row for base in CONTROLS[1:] for row in display_rows(base)))
LEGEND = ('n = 先混合后投影（老师几何）', 'p = 先投影后混合（预览几何）')

# Store the effective pose in q24; raw preview rotations remain in theta_q.
P_FIELDS = (*POSE_FIELDS, 'qtarget', 'uvtarget', 'joints3d_teacher', 'openposetarget')
DIRECT_FIELDS = ('uv0', 'known_smpl_indices', 'known_anchors_px')


def direct_projection(reading):
    pose = {key: reading[key] for key in P_FIELDS}
    pose['q24'] = pose['q24'].copy()
    pose['q24'][1:22] = pose['qtarget']
    return pose


def mix_projection(initial, current, projection, free, rule, alpha):
    if rule not in ('m0', 'm1', 'm2') or not 0 <= alpha <= 1:
        raise ValueError('Invalid projected teacher recipe')
    if rule == 'm2' or alpha == 1:
        return projection
    start = initial if rule == 'm0' else current
    q = projection['qtarget'].copy()
    q[free] = slerp(start[free], q[free], alpha)
    geometry = {key: projection[key] for key in POSE_FIELDS}
    geometry['q24'] = geometry['q24'].copy()
    geometry['q24'][1:22] = q
    return geometry


def verify_projection_mix(initial, current, projection, updated, free, rule, alpha):
    expected = mix_projection(initial, current, projection, free, rule, alpha)
    if any(not np.array_equal(expected[key], updated[key]) for key in expected):
        raise ValueError('Projected teacher changed P geometry or used different rotations')
    if not np.array_equal(updated['q24'][1:22], updated['qtarget']):
        raise ValueError('Projected teacher q24 and qtarget disagree')
