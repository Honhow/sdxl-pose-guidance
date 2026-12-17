"""Use the body-depth Euler trajectory with combined guidance verification."""

import math

import body_depth_trajectory as euler
import numpy as np
from common import digest, read_json
from official_depth_order import array_hash
from run_case_y1_mask import RECIPES
from seq_depth import RGB


# The frozen driver resolves recipes by label, as in the moving-teacher entry points.
euler.RECIPES = {**euler.RECIPES, **RECIPES}


def verify_teacher(folder, step, row, expected):
    moving = folder / 'moving_teacher'
    snapshot = moving / f'step_{step:03d}.npz'
    with np.load(snapshot, allow_pickle=False) as data, np.load(
            moving / f'direct_{step:03d}.npz', allow_pickle=False) as direct:
        if (row['q_used_sha256'] != expected or array_hash(data['q_used']) != expected
                or array_hash(data['q_next']) != row['q_next_sha256']
                or digest(snapshot) != row['teacher_snapshot_sha256']
                or array_hash(direct['qtarget']) != row['direct_target_q_sha256']
                or not {'theta_q', 'theta_prime_q', 'theta_uv', 'theta_prime_uv', 'uv_used'} <= set(data.files)):
            raise ValueError(f'Changed moving teacher or Direct projection at step {step}')
    return row['q_next_sha256']


def verify_run(output, label, seed, identity=None):
    run = euler.verify_run(output, label, seed, identity)
    folder = output / 'observations' / run['tag']
    if RECIPES[label].teacher == 'oc' and run['teacher_input_sha256'] != run['black_input_sha256']:
        raise ValueError(f'Original RGB used by black-input recipe: {run["tag"]}')
    expected_q = run.get('P_star_qtarget_sha256')
    for step in RGB.steps:
        row = read_json(folder / f'step_{step - 1:03d}.json')
        lr = RGB.step_size(step)
        recipe = RECIPES[label]
        if recipe.moving:
            expected_q = verify_teacher(folder, step, row, expected_q)
        direct = recipe.direct
        states = ['before', 'after', 'after_joint']
        if not recipe.joint_mask:
            states.append('after_mask')
        if (row['substep_size'] != lr or set(row['substeps']) != {'rgb', 'depth', 'mask'}
                or any(state not in row['body_band'] for state in states)
                or (row['pcgrad_triggered'] != any(row[key] > 0 for key in
                    ('projected_fraction', 'rgb_mask_projected_fraction', 'depth_mask_projected_fraction')))
                or ('direct_accepted' in row) != direct
                or (direct and not recipe.moving and row['direct_target_q_sha256'] != run['P_star_qtarget_sha256'])):
            raise ValueError(f'Changed combined guidance diagnostics: {run["tag"]} step {step}')
        for name, substep in row['substeps'].items():
            expected = lr if substep['projected_gradient_mask_rms'] > 0 else 0
            if (not all(math.isfinite(value) for value in substep.values())
                    or not math.isclose(substep['update_mask_rms'], expected, rel_tol=1e-4, abs_tol=1e-7)):
                raise ValueError(f'Incorrect {name} update RMS: {run["tag"]} step {step}')
    return run


def run_trajectory(output, label, seed, *args):
    run = euler.run_trajectory(output, label, seed, *args)
    return verify_run(output, label, seed, run)
