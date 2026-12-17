"""Use the body-depth Euler trajectory with combined guidance verification."""

import math

import body_depth_trajectory as euler
from common import read_json
from run_case_bd_combo import RECIPES
from seq_depth import RGB


# The frozen driver resolves recipes by label, as in the moving-teacher entry points.
euler.RECIPES = {**euler.RECIPES, **RECIPES}


def verify_run(output, label, seed, identity=None):
    run = euler.verify_run(output, label, seed, identity)
    folder = output / 'observations' / run['tag']
    if RECIPES[label].teacher == 'oc' and run['teacher_input_sha256'] != run['black_input_sha256']:
        raise ValueError(f'Original RGB used by black-input recipe: {run["tag"]}')
    for step in RGB.steps:
        row = read_json(folder / f'step_{step - 1:03d}.json')
        lr = RGB.step_size(step)
        recipe = RECIPES[label]
        direct = recipe.direct
        states = ['before', 'after']
        states.extend(['after_joint'] if recipe.simultaneous else ['after_rgb', 'after_depth'])
        if recipe.mask:
            states.append('after_mask')
        if (row['substep_size'] != lr or set(row['substeps']) != ({'rgb', 'depth', 'mask'} if recipe.mask else {'rgb', 'depth'})
                or any(state not in row['body_band'] for state in states)
                or (recipe.simultaneous and row['pcgrad_triggered'] != (row['projected_fraction'] > 0))
                or ('direct_accepted' in row) != direct
                or (direct and row['direct_target_q_sha256'] != run['P_star_qtarget_sha256'])):
            raise ValueError(f'Changed combined guidance diagnostics: {run["tag"]} step {step}')
        for name, substep in row['substeps'].items():
            expected = lr if substep['gradient_mask_rms'] > 0 else 0
            if (not all(math.isfinite(value) for value in substep.values())
                    or not math.isclose(substep['update_mask_rms'], expected, rel_tol=1e-4, abs_tol=1e-7)):
                raise ValueError(f'Incorrect {name} update RMS: {run["tag"]} step {step}')
    return run


def run_trajectory(output, label, seed, *args):
    run = euler.run_trajectory(output, label, seed, *args)
    return verify_run(output, label, seed, run)
