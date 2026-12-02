"""Prepare, run, and verify all four add1 phases."""
import argparse
import hashlib
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import d0_pose2d as d0
from run_case import EVERY5
from run_case_sx_pose2d import PHASES, RECIPES


CASES, SEEDS = d0.CASES, d0.SEEDS
GROUPS = tuple(RECIPES)
D0_SOURCE = 'd0_pose2d_20261202_041724_ws2'
HIDDEN_SOURCE = 'hidden_nrdf_20261126_183648_ws2'


def stage_for(case, label):
    return CASES.index(case) * len(GROUPS) + GROUPS.index(label) + 1


def output(root, case, label):
    return root / 'outputs' / f'stage{stage_for(case, label)}' / d0.flat(case)


def copy_d0_reference(source, root):
    marker = d0.read_json(source / 'complete.json')
    d0.require_fields(marker, dict(experiment='20261202_d0_pose2d', new_trajectories=12), source)
    dest = root / 'reference_d0'
    names = ['complete.json', 'analysis/d0_pose2d_summary.json', 'analysis/d0_pose2d_steps.csv']
    for case in CASES:
        for variant in d0.VARIANTS:
            relative = d0.output(source, case, variant).relative_to(source)
            run_files = ['protocol.json', 'complete.json', 'pose_complete.json', 'pose2d_head.json',
                         'package/reference.json']
            for seed in SEEDS:
                tag = f'D0_{variant}_seed{seed}'
                run_files.extend((f'runs/{tag}/complete.json', f'runs/{tag}/final_composited.png'))
                run_files.extend(f'observations/{tag}/step_{step-1:03d}.json' for step in EVERY5)
            names.extend((relative / name).as_posix() for name in run_files)
    for name in names:
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, path)


def preflight(root, historical):
    d0.require_fields(d0.read_json(root / 'reference_d0/complete.json'),
                      dict(experiment='20261202_d0_pose2d', new_trajectories=12), D0_SOURCE)
    d0.preflight(root, historical)
    heads = d0.read_json(root / 'references_validated.json')['checkpoint_sha256']
    for case in CASES:
        for variant in d0.VARIANTS:
            folder = d0.output(root / 'reference_d0', case, variant)
            d0.validate_run(folder, d0.archive(root, case, 'off'), historical, variant, heads[variant])
            d0.validate_pose(folder, f'D0_{variant}', all_steps=True)
    validate_hidden_reference(root / 'reference_hidden_nrdf', root, historical)
    d0.write_json(root / 'references_validated.json', dict(
        source=d0.SOURCE, d0_source=D0_SOURCE, hidden_nrdf_source=HIDDEN_SOURCE, checkpoint_sha256=heads))


def hidden_reference(root, case):
    return root / 'outputs/stage1' / d0.flat(case)


def validate_hidden_reference(archive, root, historical):
    from run_case import HIDDEN_NRDF_GROUPS

    summary = d0.read_json(archive / 'analysis/hidden_nrdf_summary.json')
    recorded = {(row['case'], row['label'], row['seed']) for row in summary['trajectories']}
    for case in CASES:
        folder = hidden_reference(archive, case)
        actual = d0.read_json(folder / 'protocol.json')
        prior = d0.read_json(d0.archive(root, case, 'off') / 'protocol.json')
        validate_inputs(actual, prior, folder)
        study = actual['hidden_nrdf_study']
        d0.require_fields(study, dict(rotation_reference_sha256=historical['cases'][case]['teacher_npz_sha256'],
                                      visible_pose_sha256=historical['cases'][case]['visible_pose_sha256']), folder)
        for label in ('P2', 'S2'):
            group = dict(HIDDEN_NRDF_GROUPS[label], guided_steps=list(EVERY5))
            d0.require_fields(study['groups'][label], group, folder)
            d0.validate_pose(folder, label, all_steps=False)
            for seed in SEEDS:
                tag = f'{label}_seed{seed}'
                run = folder / 'runs' / tag
                record = d0.read_json(run / 'complete.json')
                t4 = d0.read_json(d0.archive(root, case, 'off') / 'runs' / f'{d0.T4A}_seed{seed}/complete.json')
                d0.require_fields(record, {key: t4[key] for key in ('initial_sha256', 'noise_sha256')}, tag)
                d0.require_fields(record, dict(final_sha256=d0.digest(run / 'final_composited.png'),
                                               input_rotation_indices=study['input_rotation_indices']), tag)
                if (case, label, seed) not in recorded:
                    raise ValueError(f'Missing archived metrics: {case} {tag}')


def validate_inputs(actual, archived, context):
    d0.require_fields(actual, {key: archived[key] for key in d0.MATCHED}, context)
    d0.require_fields(actual['model'], {key: archived['model'][key] for key in ('repo', 'revision', 'files')}, context)


def run_reference(root, case, recipe, label):
    if recipe.phase == 't4a':
        return d0.archive(root, case, recipe.head), d0.T4A if recipe.head == 'off' else recipe.baseline, 't4_study'
    if recipe.phase == 'idea2':
        return hidden_reference(root / 'reference_hidden_nrdf', case), label[:2], 'hidden_nrdf_study'
    return d0.output(root / 'reference_d0', case, recipe.head), f'D0_{recipe.head}', 'robust_hybrik_study'


def validate_run(root, folder, case, label):
    from engine import frozen_rotation_joints
    import numpy as np
    from PIL import Image

    recipe = RECIPES[label]
    reference, reference_label, study_key = run_reference(root, case, recipe, label)
    actual, archived = (d0.read_json(path / 'protocol.json') for path in (folder, reference))
    validate_inputs(actual, archived, folder)
    method = 'spatial' if recipe.phase == 't4a' else 'direct_nrdf'
    steps = list(recipe.steps)
    d0.require_fields(actual, dict(add1=recipe.protocol(), host_alias='ws2auto',
                                  methods=[[label, method, 'reciprocal']], active_steps_by_method={label: steps}), folder)
    study, old_study = actual[study_key], archived[study_key]
    expected_group = dict(old_study['groups'][reference_label], guided_steps=steps)
    d0.require_fields(study, dict(groups={label: expected_group},
                                  visible_pose_sha256=old_study['visible_pose_sha256']), folder)
    if recipe.phase == 't4a':
        d0.require_fields(study, {key: old_study[key] for key in ('fixed_target_sha256', 'teacher_source')}, folder)
    if recipe.phase == 'idea2':
        d0.require_fields(study, {key: old_study[key] for key in ('input_rotation_indices', 'rotation_reference_sha256', 'nrdf')}, folder)
    if recipe.direct_target:
        d0.require_fields(actual, dict(direct_initial_eta=None, direct_line_search_trials=0), folder)
    elif recipe.phase != 't4a':
        d0.require_fields(actual, {key: archived[key] for key in ('direct_initial_eta', 'direct_line_search_trials')}, folder)
    heads = d0.read_json(root / 'references_validated.json')['checkpoint_sha256']
    d0.require_fields(d0.read_json(folder / 'pose2d_head.json'), dict(
        variant=recipe.head, checkpoint_sha256=heads[recipe.head], official_sha256=heads['off']), folder)
    completed = d0.read_json(folder / 'complete.json')['records']
    if sorted((row['label'], row['seed']) for row in completed) != [(label, seed) for seed in SEEDS]:
        raise ValueError(f'Unexpected SX trajectory set: {folder}')
    with Image.open(folder / 'package/inputs/mask.png') as image:
        mask = np.asarray(image.convert('L')) > 127
    for seed in SEEDS:
        tag = f'{label}_seed{seed}'
        current = d0.read_json(folder / 'runs' / tag / 'complete.json')
        original = d0.read_json(reference / 'runs' / f'{reference_label}_seed{seed}' / 'complete.json')
        identity = ['initial_sha256', 'noise_sha256', 'fixed_target_sha256']
        if recipe.phase in ('d0', 'sx'):
            identity += ['teacher_npz_sha256', 'direct_input_qtarget_sha256']
        if recipe.phase == 'idea2':
            identity += ['teacher_rule', 'flow', 'input_rotation_indices']
        d0.require_fields(current, {key: original[key] for key in identity}, tag)
        d0.require_fields(current, dict(active_guidance_steps=steps), tag)
        observer = folder / 'observations' / tag
        if recipe.direct_target:
            d0.require_fields(current['observed'], dict(joint_updates=len(steps), direct_updates=0,
                nrdf_teacher_calls=0 if recipe.direct_target == 'fixed_input' else len(steps)), tag)
        else:
            d0.require_fields(current['observed'], dict(spatial_updates=len(steps)), tag)
        teacher_path = root / 'targets' / case / f'seed{seed}/teacher_input.npz'
        with np.load(teacher_path, allow_pickle=False) as teacher:
            rotations = frozen_rotation_joints(teacher['uv0'], mask, fallback=False)
        if not rotations:
            raise ValueError(f'No input rotations in the mask: {tag}')
        if recipe.phase == 'idea2' and rotations != study['input_rotation_indices']:
            raise ValueError(f'Archived r2 rotation set changed: {tag}')
        for step in steps:
            path = observer / f'step_{step-1:03d}.json'
            row = d0.read_json(path)
            step_size = recipe.scale * (1 / step)
            if recipe.direct_target:
                target_hash = original.get('direct_input_qtarget_sha256')
                if recipe.direct_target != 'fixed_input':
                    target_hash = validate_teacher(observer, step, rotations, recipe, 'pre_spatial')
                validate_joint_step(row, recipe, step, step_size, rotations, target_hash, path)
            else:
                old_log = d0.read_json(reference / 'observations' / f'{reference_label}_seed{seed}' / path.name)
                validate_sequential_step(row, old_log, recipe, step_size, path)
                if recipe.phase == 'idea2':
                    preview = 'post_spatial' if label.startswith('S2') else 'pre_spatial'
                    qhash = validate_teacher(observer, step, rotations, recipe, preview)
                    d0.require_fields(row['direct'], dict(qtarget_sha256=qhash), path)
                    spatial_step = step - recipe.interval if preview == 'post_spatial' else step
                    spatial_teacher = d0.read_json(observer / 'hidden_teachers' / f'step_{spatial_step:03d}.json')
                    d0.require_fields(row, dict(hidden_spatial_teacher_step=spatial_step,
                        hidden_spatial_teacher_qtarget_sha256=spatial_teacher['qtarget_sha256']), path)


def validate_teacher(observer, step, rotations, recipe, preview):
    import numpy as np
    from PIL import Image

    saved = observer / 'hidden_teachers' / f'step_{step:03d}'
    metadata = d0.read_json(saved.with_suffix('.json'))
    rule = 'r2' if recipe.phase == 'idea2' else 'r0'
    with np.load(saved.with_suffix('.npz'), allow_pickle=False) as teacher:
        target_hash = hashlib.sha256(teacher['qtarget'].tobytes()).hexdigest()
        if teacher['uvtarget'].shape != (24, 2):
            raise ValueError(f'Invalid teacher projection: {saved}')
        if rule == 'r2':
            visible = sorted(set(range(21)) - set(rotations))
            fixed_full = [0, 22, 23]
            with np.load(saved.with_name('step_000.npz'), allow_pickle=False) as initial:
                anchors = ('rest', 'beta', 'root', 'focal', 'principal')
                if (teacher['qtarget'][visible].tobytes() != initial['q0'][visible].tobytes() or
                        teacher['q0'][visible].tobytes() != initial['q0'][visible].tobytes() or
                        teacher['q0'][rotations].tobytes() != teacher['preview_q24'][1:22][rotations].tobytes() or
                        teacher['q24'][fixed_full].tobytes() != initial['q24'][fixed_full].tobytes() or
                        any(teacher[key].tobytes() != initial[key].tobytes() for key in anchors)):
                    raise ValueError(f'Invalid r2 rotation stitch: {saved}')
    d0.require_fields(metadata, dict(source_step=step, preview_kind=preview, teacher_rule=rule,
        qtarget_sha256=target_hash, rotation_indices=rotations, teacher_npz_sha256=d0.digest(saved.with_suffix('.npz')),
        preview_sha256=d0.digest(saved.with_suffix('.png'))), saved)
    if recipe.direct_target == 'hidden_r2':
        with Image.open(observer / 'guidance_target' / f'step_{step-1:03d}.png') as raster:
            if hashlib.sha256(np.asarray(raster.convert('RGB')).tobytes()).hexdigest() != metadata['spatial_raster_sha256']:
                raise ValueError(f'Joint update used a different r2 Spatial target: {saved}')
    return target_hash


def validate_joint_step(row, recipe, step, size, rotations, target_hash, path):
    entry = row['parallel_guidance']
    d0.require_fields(entry, dict(spatial_weight=1., direct_weight=recipe.direct_weights[step], step_size=size,
        direct_target=recipe.direct_target, line_search=False, rotation_indices=rotations, qtarget_sha256=target_hash), path)
    if 'direct' in row or not all(math.isfinite(entry[key]) for key in ('spatial_loss', 'direct_loss')):
        raise ValueError(f'Unexpected line-search record or nonfinite loss: {path}')
    cosine = entry['gradient_cosine']
    if cosine is not None and not -1 <= cosine <= 1:
        raise ValueError(f'Invalid gradient cosine: {path}')
    if entry['update_rms'] != 0 and not math.isclose(entry['update_rms'], size, abs_tol=3e-6):
        raise ValueError(f'Invalid joint update RMS: {path}')


def validate_sequential_step(row, old, recipe, size, path):
    fields = ('spatial_optimizer', 'spatial_schedule', 'spatial_loss_mode', 'spatial_blur_sigma',
              'optimizer_steps', 'spatial_inner_steps', 'backtracking')
    d0.require_fields(row, dict({key: old[key] for key in fields}, spatial_step_size=size), path)
    if recipe.phase == 't4a':
        if 'direct' in row or 'parallel_guidance' in row:
            raise ValueError(f'Unexpected Direct update: {path}')
        return
    direct, archived = row['direct'], old['direct']
    fixed_options = ('rotation_indices', 'direct_inner_steps_requested', 'visible_gate_slack_px',
                     'no_spatial_loss_rejection', 'no_percentage_cap')
    d0.require_fields(direct, {key: archived[key] for key in fixed_options}, path)
    if recipe.phase == 'd0':
        d0.require_fields(direct, dict(qtarget_sha256=archived['qtarget_sha256']), path)
    trials = direct['trials']
    if len(trials) > 12 or any(trial['scale'] != index or trial['lr'] != .02 / 2**index
                              for index, trial in enumerate(trials)):
        raise ValueError(f'Unexpected Direct line search: {path}')


def generate(root, phase, case, gpu, pose_python):
    config = root / f'config.gpu{gpu}.json'
    d0.write_json(config, dict(main_gpu=gpu, worker_gpu=gpu, frozen_text_conditions='text_conditions.npz', hybrik={}))
    for label in PHASES[phase]:
        dest = output(root, case, label)
        if not (dest / 'complete.json').is_file():
            command = [sys.executable, '-u', '-B', str(d0.PROJECT / 'run_case_sx_pose2d.py'), label,
                       '--config', str(config), '--case', str(root / 'cases' / case), '--output', str(dest),
                       '--pose-python', pose_python, '--baseline', str(root / 'reference_b0' / d0.flat(case)),
                       '--teacher', str(root / 'targets' / case)]
            head = RECIPES[label].head
            if head != 'off':
                command += ['--checkpoint', str(root / head / 'best.pt')]
            with (root / f'{label}_{d0.flat(case)}.generation.log').open('a') as log:
                status = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT).returncode
            failure = dest / 'failure.json'
            if status == d0.GPU_RETRY_EXIT or (
                status and failure.is_file() and d0.is_memory_error(d0.read_json(failure)['error'])
            ):
                if dest.exists():
                    retry = root / 'gpu_retry_history' / f'{label}_{d0.flat(case)}_{time.time_ns()}'
                    retry.parent.mkdir(exist_ok=True)
                    dest.rename(retry)
                return d0.GPU_RETRY_EXIT
            if status:
                raise subprocess.CalledProcessError(status, command)
        validate_run(root, dest, case, label)
    return 0


def evaluate(root, phase, case, pose_python):
    for label in PHASES[phase]:
        dest = output(root, case, label)
        if not (dest / 'pose_complete.json').is_file():
            with (root / f'{label}_{d0.flat(case)}.pose.log').open('a') as log:
                subprocess.run([pose_python, '-u', '-B', str(root / 'evaluate_sx_pose2d.py'), str(dest), '--all-steps'],
                               cwd=root, stdout=log, stderr=subprocess.STDOUT,
                               env=dict(os.environ, CUDA_VISIBLE_DEVICES=''), check=True)
        d0.validate_pose(dest, label, all_steps=True)


def analyze_phase(root, phase):
    from analyze_sx_pose2d import analyze

    folders = [output(root, case, label) for case in CASES for label in PHASES[phase]]
    for case in CASES:
        for label in PHASES[phase]:
            d0.validate_pose(output(root, case, label), label, all_steps=True)
    analyze(root, phase)
    report = f'analysis/{phase}'
    marker = f'stage_{phase}_complete.json'
    d0.write_json(root / marker, dict(
        phase=phase, groups=list(PHASES[phase]), trajectories=len(folders)*len(SEEDS),
        report=f'{report}/index.html',
        download_paths=[marker, report, *(path.relative_to(root).as_posix() for path in folders)]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--copy-d0-reference', type=Path)
    mode.add_argument('--preflight', action='store_true')
    mode.add_argument('--analyze', action='store_true')
    mode.add_argument('--gpu', type=int, choices=(0, 1))
    mode.add_argument('--evaluate', action='store_true')
    parser.add_argument('--phase', choices=PHASES)
    parser.add_argument('--case')
    parser.add_argument('--pose-python')
    args = parser.parse_args()
    root = args.batch.resolve()
    if args.copy_d0_reference:
        copy_d0_reference(args.copy_d0_reference, root)
    elif args.preflight:
        preflight(root, d0.read_json(root / 'historical_d0.json'))
    elif not args.phase:
        parser.error('Generation, evaluation and analysis require --phase')
    elif args.analyze:
        analyze_phase(root, args.phase)
    elif args.case not in CASES or not args.pose_python:
        parser.error('Generation and evaluation require --case and --pose-python')
    elif args.evaluate:
        evaluate(root, args.phase, args.case, args.pose_python)
    else:
        return generate(root, args.phase, args.case, args.gpu, args.pose_python)
    return 0


if __name__ == '__main__':
    sys.exit(main())
