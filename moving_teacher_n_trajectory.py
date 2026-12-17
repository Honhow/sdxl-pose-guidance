"""Reuse frozen FP32 trajectories and check the new teacher input provenance."""

import numpy as np

from common import digest, read_json
import moving_teacher_trajectory as previous
from moving_teacher_n import INSPECTION_STEPS, RECIPES
from official_depth_order import array_hash
from seq_depth import RGB

# The Euler driver and its common verifier look up recipes in their own module.
# Extend that registry in this entry point without changing the prior batch's recipes.
previous.RECIPES = {**previous.RECIPES, **RECIPES}


def verify_run(output, label, seed, identity=None):
    run = previous.verify_run(output, label, seed, identity)
    recipe = RECIPES[label]
    tag = f'{label}_seed{seed}'
    obs = output / 'observations' / tag
    folder = obs / 'moving_teacher'
    for step in RGB.steps:
        row = read_json(obs / f'step_{step - 1:03d}.json')
        if step in INSPECTION_STEPS and digest(folder / f'preview_{step:03d}.png') != row['pre_direct_preview_sha256']:
            raise ValueError(f'Changed pre-Direct preview: {tag} step {step}')
        with np.load(folder / f'step_{step:03d}.npz', allow_pickle=False) as snapshot:
            theta_sha = array_hash(snapshot['theta_q'])
            if ('theta_prime_q' in snapshot or row['preview_hybrik_reads'] != 1 or row['theta_sha256'] != theta_sha
                    or row['teacher_update_input_sha256'] != (theta_sha if recipe.updates_teacher else None)
                    or (not recipe.updates_teacher and row['q_next_sha256'] != row['q_initial_sha256'])):
                raise ValueError(f'Changed pre-Direct teacher protocol: {tag} step {step}')
    return run


def run_trajectory(output, label, seed, *args):
    run = previous.run_trajectory(output, label, seed, *args)
    return verify_run(output, label, seed, run)
