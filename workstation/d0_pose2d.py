"""Prepare, run, validate, and summarize the D0 Pose2D comparison."""

import argparse
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time

from prepare_t4_targets import PROJECT
from common import digest, read_json, write_csv, write_json
from resource_guard import is_memory_error
from select_gpu import GPU_RETRY_EXIT

sys.path.insert(0, str(PROJECT))
from run_case_d0_pose2d import LEGACY_D0, VARIANTS
from run_case import SEEDS

B0 = 'B0_sdxl_baseline'
T4A = 'T4a_fixed_every5'
SOURCE = 'readout_pose2d_20261129_063949_ws2'
CASES = ('ann_430225/lower_right_region', 'ann_477320/arm')
D0_GROUPS = tuple(f'D0_{variant}' for variant in VARIANTS)
GROUPS = (B0, *(f'T4a_{variant}' for variant in VARIANTS), *D0_GROUPS)
MATCHED = ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength',
           'computation', 'latent_noise_FP16_rounded', 'hidden_RGB_used')


def require_fields(actual, expected, context):
    for key, value in expected.items():
        if actual[key] != value:
            raise ValueError(f'{context}: mismatch in {key}')


def flat(case):
    return case.replace('/', '_')


def stage_for(case, variant):
    # run_case holds a launcher lock in the output parent.
    return CASES.index(case) * len(VARIANTS) + VARIANTS.index(variant) + 1


def output(root, case, variant):
    return root / 'outputs' / f'stage{stage_for(case, variant)}' / flat(case)


def archive(root, case, variant):
    if variant == 'off':
        return root / 'reference_t4a' / flat(case)
    return root / 'reference_pose2d_outputs' / f'stage{VARIANTS.index(variant)}' / flat(case)


def teacher_bundle(official, fixed, dest=None):
    """Validate the original T4a files and adapt their manifest for the D0 entry point."""
    protocol = read_json(official / 'protocol.json')['t4_study']
    targets = fixed['initial_target_sha256']
    require_fields(protocol, dict(teacher_source='input', fixed_target_sha256=targets,
                                  visible_pose_sha256=fixed['visible_pose_sha256']), official)
    inventory = read_json(official / 'prepare_complete.json')['sha256']
    hashes = {'visible_pose_hybrik.json': fixed['visible_pose_sha256'],
              'consensus_hybrik.json': fixed['consensus_sha256']}
    for seed in SEEDS:
        key = str(seed)
        base = f'seed{seed}'
        hashes[f'{base}/target_input.png'] = targets[key]
        hashes[f'{base}/target_input.json'] = inventory[f'{base}/target_input.json']
        hashes[f'{base}/teacher_input.npz'] = fixed['teacher_npz_sha256'][key]
    for relative, expected in hashes.items():
        if digest(official / relative) != expected:
            raise ValueError(f'Archived teacher hash mismatch: {official / relative}')
    manifest = dict(t4a_target_sha256=targets, sha256=hashes, source_batch=SOURCE)
    if dest is not None:
        dest.mkdir(parents=True, exist_ok=True)
        for relative in hashes:
            copy = dest / relative
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(official / relative, copy)
        write_json(dest / 'prepare_complete.json', manifest)
    return manifest


def validate_run(dest, official, historical, variant, head_sha):
    label = f'D0_{variant}'
    prior = read_json(official / 'protocol.json')
    actual = read_json(dest / 'protocol.json')
    expected = historical['cases'][prior['case']]
    steps = historical['group']['guided_steps']
    require_fields(actual, {key: prior[key] for key in MATCHED}, dest)
    require_fields(actual, dict(historical['protocol'], methods=[[label, 'direct_nrdf', 'reciprocal']],
                                active_steps_by_method={label: steps}, host_alias='ws2auto'), dest)
    require_fields(actual['model'], {key: prior['model'][key] for key in ('repo', 'revision', 'files')}, dest)
    study = actual['robust_hybrik_study']
    require_fields(study, dict(historical['study'], t4a_target_sha256=expected['initial_target_sha256'],
                               visible_pose_sha256=expected['visible_pose_sha256'],
                               consensus_sha256=expected['consensus_sha256']), dest)
    group = dict(historical['group'], initial_target_sha256=expected['initial_target_sha256'],
                 teacher_npz_sha256=expected['teacher_npz_sha256'])
    require_fields(study, dict(groups={label: group}), dest)
    official_sha = read_json(dest / 'package/reference.json')['spatial_sha256']
    require_fields(read_json(dest / 'pose2d_head.json'),
                   dict(variant=variant, checkpoint_sha256=head_sha, official_sha256=official_sha), dest)
    if variant == 'off' and head_sha != official_sha:
        raise ValueError(f'Expected official head: {dest}')
    complete = read_json(dest / 'complete.json')
    if sorted((row['label'], row['seed']) for row in complete['records']) != [(label, seed) for seed in SEEDS]:
        raise ValueError(f'Unexpected D0 trajectory set: {dest}')
    for seed in SEEDS:
        tag = f'{label}_seed{seed}'
        old = read_json(official / 'runs' / f'{T4A}_seed{seed}' / 'complete.json')
        new = read_json(dest / 'runs' / tag / 'complete.json')
        q_sha = expected['qtarget_sha256'][str(seed)]
        require_fields(new, {key: old[key] for key in ('initial_sha256', 'noise_sha256', 'fixed_target_sha256')}, tag)
        require_fields(new, dict(method='direct_nrdf', schedule='reciprocal', active_guidance_steps=steps,
                                 teacher_source='input', direct_attempted_steps=steps, direct_skipped_steps=[],
                                 direct_input_qtarget_sha256=q_sha,
                                 teacher_npz_sha256=expected['teacher_npz_sha256'][str(seed)]), tag)
        for step in steps:
            log = read_json(dest / 'observations' / tag / f'step_{step - 1:03}.json')
            require_fields(log, dict(historical['spatial_step'], spatial_step_size=1 / step), f'{tag} step {step}')
            direct = log['direct']
            require_fields(direct, dict(historical['direct_step'], qtarget_sha256=q_sha), f'{tag} Direct step {step}')
            require_fields(direct['teacher'], historical['teacher_step'], f'{tag} teacher step {step}')
            trials = direct['trials']
            if len(trials) > actual['direct_line_search_trials'] or any(
                trial['scale'] != scale or trial['lr'] != actual['direct_initial_eta'] / 2**scale
                for scale, trial in enumerate(trials)
            ):
                raise ValueError(f'Unexpected Direct line search: {tag} step {step}')


def preflight(root, historical):
    import numpy as np

    from guidance_pose2d import references, validate_run as validate_t4a

    manifest = read_json(root / 'cases.json')
    if manifest['cases'] != list(CASES) or list(historical['cases']) != list(CASES):
        raise ValueError('Pose2D archive has an unexpected case list')
    head_hashes = {variant: digest(root / variant / 'best.pt') for variant in VARIANTS[1:]}
    for case, fixed in historical['cases'].items():
        _, official = references(root, case)
        case_ref = read_json(root / 'cases' / case / 'reference.json')
        if case_ref['case'] != case:
            raise ValueError(f'Unexpected input case: {case}')
        head_hashes.setdefault('off', case_ref['spatial_sha256'])
        if head_hashes['off'] != case_ref['spatial_sha256']:
            raise ValueError('Cases use different official heads')
        for variant in VARIANTS[1:]:
            validate_t4a(archive(root, case, variant), official, root / variant / 'best.pt', f'T4a_{variant}')
        validate_pose(root / 'reference_b0' / flat(case), B0, all_steps=False)
        validate_pose(official, T4A, all_steps=False)
        for variant in VARIANTS[1:]:
            validate_pose(archive(root, case, variant), f'T4a_{variant}', all_steps=True)
        dest = root / 'targets' / case
        teacher_bundle(official, fixed, dest)
        for seed in SEEDS:
            with np.load(dest / f'seed{seed}/teacher_input.npz', allow_pickle=False) as arrays:
                qtarget_sha = hashlib.sha256(arrays['qtarget'].tobytes()).hexdigest()
            if qtarget_sha != fixed['qtarget_sha256'][str(seed)]:
                raise ValueError(f'Archived Direct qtarget differs for {case} seed {seed}')
    write_json(root / 'references_validated.json', dict(source=SOURCE, checkpoint_sha256=head_hashes))


def validate_pose(folder, label, *, all_steps):
    results = read_json(folder / 'pose_complete.json')['results']
    for seed in SEEDS:
        tag = f'{label}_seed{seed}'
        rows = [row for row in results if row['tag'] == tag]
        if len(rows) != 1 or rows[0]['final']['step'] != 100:
            raise ValueError(f'Incomplete OpenPose results: {folder} {tag}')
        if all_steps and [row['step'] for row in rows[0]['frames']] != list(range(1, 101)):
            raise ValueError(f'Missing OpenPose steps: {folder} {tag}')


def run_case(root, case, gpu, pose_python, historical):
    config = root / f'config.gpu{gpu}.json'
    write_json(config, dict(main_gpu=gpu, worker_gpu=gpu, frozen_text_conditions='text_conditions.npz', hybrik={}))
    head_hashes = read_json(root / 'references_validated.json')['checkpoint_sha256']
    for variant in VARIANTS:
        dest = output(root, case, variant)
        if not (dest / 'complete.json').is_file():
            command = [sys.executable, '-u', '-B', str(PROJECT / 'run_case_d0_pose2d.py'), variant,
                       '--config', str(config), '--case', str(root / 'cases' / case), '--output', str(dest),
                       '--pose-python', pose_python, '--baseline', str(root / 'reference_b0' / flat(case)),
                       '--teacher', str(root / 'targets' / case)]
            if variant != 'off':
                command += ['--checkpoint', str(root / variant / 'best.pt')]
            with (root / f'{variant}_{flat(case)}.generation.log').open('a') as log:
                status = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT).returncode
            failure = dest / 'failure.json'
            if status == GPU_RETRY_EXIT or (
                status and failure.is_file() and is_memory_error(read_json(failure)['error'])
            ):
                if dest.exists():
                    retry = root / 'gpu_retry_history' / f'{variant}_{flat(case)}_{time.time_ns()}'
                    retry.parent.mkdir(exist_ok=True)
                    dest.rename(retry)
                return GPU_RETRY_EXIT
            if status:
                raise subprocess.CalledProcessError(status, command)
        validate_run(dest, archive(root, case, 'off'), historical, variant, head_hashes[variant])
    return 0


def evaluate(root, case, pose_python):
    for variant in VARIANTS:
        dest = output(root, case, variant)
        with (root / f'{variant}_{flat(case)}.pose.log').open('a') as log:
            subprocess.run([pose_python, '-u', '-B', str(root / 'evaluate_d0_pose2d.py'), str(dest), '--all-steps'],
                           cwd=root, stdout=log, stderr=subprocess.STDOUT,
                           env=dict(os.environ, CUDA_VISIBLE_DEVICES=''), check=True)
        validate_pose(dest, f'D0_{variant}', all_steps=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preflight', action='store_true')
    mode.add_argument('--analyze', action='store_true')
    mode.add_argument('--gpu', type=int, choices=(0, 1))
    mode.add_argument('--evaluate', action='store_true')
    parser.add_argument('--case')
    parser.add_argument('--pose-python')
    args = parser.parse_args()
    root = args.batch.resolve()
    historical = read_json(root / 'historical_d0.json')
    if args.preflight:
        preflight(root, historical)
    elif args.analyze:
        from analyze_d0_pose2d import analyze
        analyze(root, historical)
    elif args.case not in historical['cases'] or not args.pose_python:
        parser.error('Generation and evaluation require --case and --pose-python')
    elif args.evaluate:
        evaluate(root, args.case, args.pose_python)
    else:
        return run_case(root, args.case, args.gpu, args.pose_python, historical)
    return 0


if __name__ == '__main__':
    sys.exit(main())
