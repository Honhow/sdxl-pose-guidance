"""Joint n/p/c recipes and the c initial pose in the preview camera."""

import hashlib

import numpy as np

from kp25d_oracle import bone_angles
from moving_teacher import CONTROLS, POSE_FIELDS
from moving_teacher_n import MATCHED
from moving_teacher_np import P_FOR_N, P_MATCHED, P_RECIPES, RECIPES as NP_RECIPES, ProjectedRecipe


class InitialProjectedRecipe(ProjectedRecipe):
    def protocol(self):
        record = super().protocol()
        record['update_reading'] = 'direct_projection_C'
        record['projection']['direct'] = 'q0 masked rotations in theta geometry, no teacher anchors'
        record['projection']['teacher'] = 'reuse C; blend masked rotations in preview geometry'
        for phase in ('initial_targets', 'updated_targets'):
            record[phase]['direct'] = 'C'
        return record


C_FOR_P = {label: label.replace('_p', '_c').replace('b_oc', '_oc') for label in P_RECIPES}
C_FOR_N = {P_MATCHED[label]: c for label, c in C_FOR_P.items()}
C_RECIPES = {
    c: InitialProjectedRecipe(P_RECIPES[label].base, P_RECIPES[label].rule, 'c', P_RECIPES[label].alpha)
    for label, c in C_FOR_P.items()
}
RECIPES = {}
for label, recipe in NP_RECIPES.items():
    RECIPES[label] = recipe
    if label in C_FOR_P:
        c = C_FOR_P[label]
        RECIPES[c] = C_RECIPES[c]

SKELETON_FIELDS = {'xyz': (24, 3), 'uv': (24, 2)}


def rotation_hash(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def initial_in_preview(preview, initial_q, free):
    rows = np.asarray(free, dtype=np.intp)
    geometry = {key: preview[key] for key in POSE_FIELDS}
    geometry['q24'] = preview['q24'].copy()
    geometry['q24'][rows + 1] = initial_q[rows]
    return geometry


def skeleton_hashes(xyz, uv):
    arrays = {'xyz': np.asarray(xyz), 'uv': np.asarray(uv)}
    for key, value in arrays.items():
        if value.shape != SKELETON_FIELDS[key] or not np.isfinite(value).all():
            raise ValueError(f'Invalid SMPL24 skeleton {key}: {value.shape}')
    return {f'{key}_sha256': rotation_hash(value) for key, value in arrays.items()}


def step_skeleton_hashes(arrays):
    hashes = {}
    for role, suffix in (('theta', 'theta'), ('direct', 'direct'), ('q_used', 'used'), ('q_next', 'next')):
        fields = ((f'{suffix}_xyz', f'{suffix}_uv') if role in ('theta', 'direct')
                  else (f'xyz_{suffix}', f'uv_{suffix}'))
        hashes[role] = skeleton_hashes(*(arrays[key] for key in fields))
    return hashes


def projection_distance(before, after, hidden):
    return bone_angles(before.astype(np.float64), after.astype(np.float64), hidden)['hybrik_hidden_to_oracle_deg']


def display_rows(base):
    labels = [label for label in MATCHED if RECIPES[label].base == base]
    rows = [(MATCHED[label], label, P_FOR_N[label], C_FOR_N[label]) for label in labels]
    return (*rows[:-1], (*rows[-1], f'{base[:-3]}_nfb_oc'))


DISPLAY = (CONTROLS, *(row for base in CONTROLS[1:] for row in display_rows(base)))
