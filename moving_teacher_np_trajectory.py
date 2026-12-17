"""Verify the n/p teacher state, targets and worker calls on completion or resume."""

import numpy as np

from common import digest, read_json
from kp25dF_direct import archive_arrays
import moving_teacher_trajectory as euler
from moving_teacher_n import INSPECTION_STEPS
from moving_teacher_np import P_FIELDS, P_RECIPES, RECIPES, verify_projection_mix
from official_depth_order import array_hash
from seq_depth import RGB


euler.RECIPES = {**euler.RECIPES, **RECIPES}


def verify_run(output, label, seed, identity=None):
    run = euler.verify_run(output, label, seed, identity)
    recipe = RECIPES[label]
    use_projection = label in P_RECIPES
    tag = run['tag']
    obs = output / 'observations' / tag
    folder = obs / 'moving_teacher'
    initial_path = folder / 'initial.npz'
    if digest(initial_path) != run['P_star_sha256']:
        raise ValueError(f'Changed step-zero teacher: {tag}')
    initial = archive_arrays(initial_path)['qtarget']
    teacher_projections = int(recipe.updates_teacher and not use_projection)
    for step in RGB.steps:
        row = read_json(obs / f'step_{step - 1:03d}.json')
        context = f'{tag} step {step}'
        if step in INSPECTION_STEPS and digest(folder / f'preview_{step:03d}.png') != row['pre_direct_preview_sha256']:
            raise ValueError(f'Changed pre-Direct preview: {context}')
        direct_path = folder / f'direct_{step:03d}.npz'
        if digest(direct_path) != row['direct_projection_sha256']:
            raise ValueError(f'Changed Direct projection archive: {context}')
        with np.load(folder / f'step_{step:03d}.npz', allow_pickle=False) as snapshot:
            theta_sha = array_hash(snapshot['theta_q'])
            if ('theta_prime_q' in snapshot or row['theta_sha256'] != theta_sha
                    or row['preview_hybrik_reads'] != 1
                    or row['hybrik_calls'] != 1 + row['direct_tracking_hybrik_calls']
                    or row['teacher_update_nrdf_projection_calls'] != teacher_projections
                    or row['nrdf_projection_calls'] != 1 + teacher_projections):
                raise ValueError(f'Changed teacher calls or preview reading: {context}')
            expected_input = None
            if recipe.updates_teacher:
                expected_input = row['direct_projection_sha256'] if use_projection else theta_sha
                updated_path = folder / f'teacher_{step:03d}.npz'
                if digest(updated_path) != row['teacher_next_sha256']:
                    raise ValueError(f'Changed updated teacher archive: {context}')
                updated = archive_arrays(updated_path)
                for key, field in (('qtarget', 'q_next'), ('joints3d_teacher', 'xyz_next')):
                    if not np.array_equal(updated[key], snapshot[field]):
                        raise ValueError(f'Teacher archive and snapshot disagree: {context}')
                if use_projection:
                    direct = archive_arrays(direct_path)
                    p = {key: direct[key] for key in P_FIELDS}
                    verify_projection_mix(initial, snapshot['q_used'], p, updated, run['teacher_free_rotations'],
                                          recipe.rule, recipe.alpha)
            elif row['q_next_sha256'] != row['q_initial_sha256']:
                raise ValueError(f'Fixed teacher changed: {context}')
            if row['teacher_update_input_sha256'] != expected_input:
                raise ValueError(f'Changed teacher update input: {context}')
    return run


def run_trajectory(output, label, seed, *args):
    run = euler.run_trajectory(output, label, seed, *args)
    return verify_run(output, label, seed, run)
