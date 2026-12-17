"""Verify the n/p/c teacher state and saved skeletons on completion or resume."""

import numpy as np

from common import digest, read_json
from kp25dF_direct import archive_arrays
import moving_teacher_trajectory as euler
from moving_teacher import joints_for
from moving_teacher_np import P_FIELDS, ProjectedRecipe, verify_projection_mix
from moving_teacher_npc import RECIPES, projection_distance, rotation_hash, step_skeleton_hashes
from official_depth_order import array_hash
from seq_depth import RGB


euler.RECIPES = {**euler.RECIPES, **RECIPES}


def verify_run(output, label, seed, identity=None):
    run = euler.verify_run(output, label, seed, identity)
    recipe = RECIPES[label]
    use_projection = isinstance(recipe, ProjectedRecipe)
    tag = run['tag']
    obs = output / 'observations' / tag
    folder = obs / 'moving_teacher'
    initial_path = folder / 'initial.npz'
    if digest(initial_path) != run['P_star_sha256']:
        raise ValueError(f'Changed step-zero teacher: {tag}')
    initial = archive_arrays(initial_path)
    q0 = initial['qtarget']
    free = run['teacher_free_rotations']
    locked = np.ones(24, dtype=bool)
    locked[np.asarray(free, dtype=np.intp) + 1] = False
    initial_hidden_sha = rotation_hash(q0[free])
    expected_xyz, expected_uv = joints_for(initial, q0), initial['uvtarget']
    saved_q0 = archive_arrays(folder / 'q0.npz')
    if any(not np.array_equal(saved_q0[key], value)
           for key, value in (('q', q0), ('xyz', expected_xyz), ('uv', expected_uv))):
        raise ValueError(f'Changed step-zero skeleton: {tag}')
    teacher_projections = int(recipe.updates_teacher and not use_projection)
    for step in RGB.steps:
        row = read_json(obs / f'step_{step - 1:03d}.json')
        context = f'{tag} step {step}'
        if digest(folder / f'preview_{step:03d}.png') != row['pre_direct_preview_sha256']:
            raise ValueError(f'Changed pre-Direct preview: {context}')
        direct_path = folder / f'direct_{step:03d}.npz'
        if digest(direct_path) != row['direct_projection_sha256']:
            raise ValueError(f'Changed Direct projection archive: {context}')
        direct = archive_arrays(direct_path)
        with np.load(folder / f'step_{step:03d}.npz', allow_pickle=False) as snapshot:
            theta_sha = array_hash(snapshot['theta_q'])
            if ('theta_prime_q' in snapshot or row['theta_sha256'] != theta_sha
                    or row['preview_hybrik_reads'] != 1
                    or row['hybrik_calls'] != 1 + row['direct_tracking_hybrik_calls']
                    or row['teacher_update_nrdf_projection_calls'] != teacher_projections
                    or row['nrdf_projection_calls'] != 1 + teacher_projections):
                raise ValueError(f'Changed teacher calls or preview reading: {context}')
            expected_seed = snapshot['theta_q'].copy()
            if recipe.direct == 'c':
                expected_seed[free] = q0[free]
            input_sha = rotation_hash(expected_seed[free])
            if (row['skeleton_sha256'] != step_skeleton_hashes(snapshot)
                    or not np.array_equal(snapshot['xyz_used'], expected_xyz)
                    or not np.array_equal(snapshot['uv_used'], expected_uv)
                    or not np.array_equal(snapshot['theta_q24'][1:22], snapshot['theta_q'])
                    or not np.array_equal(expected_seed, direct['projection_input_q'])
                    or not np.array_equal(direct['q24'][locked], snapshot['theta_q24'][locked])
                    or row['q_initial_hidden_sha256'] != initial_hidden_sha
                    or row['direct_projection_input_hidden_sha256'] != input_sha
                    or row['direct_target_q_sha256'] != array_hash(direct['qtarget'])
                    or row['direct_projection_hidden_bone_delta_deg'] != projection_distance(
                        direct['projection_input_xyz'], direct['joints3d_teacher'], snapshot['hidden'])):
                raise ValueError(f'Changed skeleton or Direct projection input: {context}')
            for key, field in (('qtarget', 'direct_q'), ('joints3d_teacher', 'direct_xyz'), ('uvtarget', 'direct_uv')):
                if not np.array_equal(direct[key], snapshot[field]):
                    raise ValueError(f'Direct archive and snapshot disagree: {context}')
            expected_input = None
            fit_delta = None
            if recipe.updates_teacher:
                expected_input = row['direct_projection_sha256'] if use_projection else theta_sha
                updated_path = folder / f'teacher_{step:03d}.npz'
                if digest(updated_path) != row['teacher_next_sha256']:
                    raise ValueError(f'Changed updated teacher archive: {context}')
                updated = archive_arrays(updated_path)
                for key, field in (('qtarget', 'q_next'), ('joints3d_teacher', 'xyz_next'), ('uvtarget', 'uv_next')):
                    if not np.array_equal(updated[key], snapshot[field]):
                        raise ValueError(f'Teacher archive and snapshot disagree: {context}')
                if use_projection:
                    p = {key: direct[key] for key in P_FIELDS}
                    verify_projection_mix(q0, snapshot['q_used'], p, updated, free,
                                          recipe.rule, recipe.alpha)
                else:
                    fit_delta = projection_distance(updated['joints3d_hybrik'], snapshot['xyz_next'],
                                                    snapshot['hidden'])
            elif (row['q_next_sha256'] != row['q_initial_sha256']
                  or not np.array_equal(snapshot['xyz_next'], expected_xyz)
                  or not np.array_equal(snapshot['uv_next'], expected_uv)):
                raise ValueError(f'Fixed teacher changed: {context}')
            if (row['teacher_update_input_sha256'] != expected_input
                    or row['teacher_projection_hidden_bone_delta_deg'] != fit_delta):
                raise ValueError(f'Changed teacher update input: {context}')
            expected_xyz, expected_uv = snapshot['xyz_next'], snapshot['uv_next']
    return run


def run_trajectory(output, label, seed, *args):
    run = euler.run_trajectory(output, label, seed, *args)
    return verify_run(output, label, seed, run)
