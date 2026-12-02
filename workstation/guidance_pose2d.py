"""Replay T4a twice and compare with the archived official and baseline runs."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

import analyze_dose as dose
from analyze_hidden_nrdf import B0, T4A, mean
from analyze_t4 import npz, uv_points
from common import digest, read_json, write_csv, write_json
from prepare_robust_hybrik import validate_reference
from prepare_t4_targets import PROJECT, validate_baseline
from readout_pose2d import HEADS
from t4_geometry import direction_errors

SEEDS = (100, 101)
GROUPS = (B0, 'T4a_off', 'T4a_P2b', 'T4a_P2f')
MATCHED = ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength',
           'computation', 'latent_noise_FP16_rounded', 'hidden_RGB_used')


def references(root, case):
    b0 = validate_baseline(root, case)
    official = validate_reference(root, case)
    return b0, official


def preflight(root):
    manifest = read_json(root / 'cases.json')
    for case in manifest['cases']:
        references(root, case)
        input_ref = read_json(root / 'cases' / case / 'reference.json')
        if input_ref['case'] != case:
            raise ValueError(f'Wrong generation input: {case}')


def validate_run(dest, official, head_path, label):
    prior = read_json(official / 'protocol.json')
    actual = read_json(dest / 'protocol.json')
    for key in MATCHED:
        if actual[key] != prior[key]:
            raise ValueError(f'T4a protocol mismatch in {key}: {dest}')
    for key in ('repo', 'revision', 'files'):
        if actual['model'][key] != prior['model'][key]:
            raise ValueError(f'T4a model mismatch in {key}: {dest}')
    original, current = (protocol['t4_study'] for protocol in (prior, actual))
    for key in ('visible_pose_sha256', 'fixed_target_sha256', 'teacher_source'):
        if original[key] != current[key]:
            raise ValueError(f'T4a teacher mismatch in {key}: {dest}')
    if (actual['methods'] != [[label, 'spatial', 'reciprocal']]
            or original['groups'][T4A] != current['groups'][label]
            or read_json(dest / 'pose2d_head.json')['checkpoint_sha256'] != digest(head_path)):
        raise ValueError(f'Unexpected T4a method, schedule or readout: {dest}')
    complete = read_json(dest / 'complete.json')
    if sorted((row['label'], row['seed']) for row in complete['records']) != [(label, seed) for seed in SEEDS]:
        raise ValueError(f'Unexpected trajectory set: {dest}')
    for seed in SEEDS:
        tag = f'{label}_seed{seed}'
        old = read_json(official / 'runs' / f'{T4A}_seed{seed}' / 'complete.json')
        new = read_json(dest / 'runs' / tag / 'complete.json')
        for key in ('initial_sha256', 'noise_sha256', 'active_guidance_steps', 'fixed_target_sha256'):
            if old[key] != new[key]:
                raise ValueError(f'T4a trajectory mismatch in {key}: {tag}')
        for step in new['active_guidance_steps']:
            record = read_json(dest / 'observations' / tag / f'step_{step - 1:03}.json')
            prior_log = official / 'observations' / f'{T4A}_seed{seed}' / f'step_{step - 1:03}.json'
            reference_update = read_json(prior_log)
            for key in ('spatial_optimizer', 'spatial_loss_mode', 'spatial_schedule', 'spatial_step_size',
                        'spatial_blur_sigma', 'optimizer_steps', 'spatial_inner_steps', 'backtracking'):
                if record[key] != reference_update[key]:
                    raise ValueError(f'T4a update differs in {key} at step {step}: {tag}')
            if record['spatial_step_size'] != 1. / step:
                raise ValueError(f'T4a Spatial update mismatch at step {step}: {tag}')


def run(root, gpu, pose_python):
    host = read_json(root / 'host.json')
    config = root / 'config.local.json'
    write_json(config, dict(main_gpu=gpu, worker_gpu=gpu, frozen_text_conditions='text_conditions.npz', hybrik={}))
    for stage, variant in enumerate(HEADS, 1):
        label = f'T4a_{variant}'
        checkpoint = root / variant / 'best.pt'
        for case in read_json(root / 'cases.json')['cases']:
            stem = case.replace('/', '_')
            b0, official = references(root, case)
            output = root / 'outputs' / f'stage{stage}' / stem
            write_json(root / 'guidance_progress.json', dict(variant=variant, case=case, stage='generation'))
            with (root / f'{variant}_{stem}.generation.log').open('a') as log:
                subprocess.run([
                    sys.executable, '-u', '-B', str(PROJECT / 'run_case_pose2d.py'), variant, str(checkpoint),
                    '--config', str(config), '--case', str(root / 'cases' / case), '--output', str(output),
                    '--pose-python', pose_python, '--baseline', str(b0), '--t4a', str(official),
                ], cwd=root, stdout=log, stderr=subprocess.STDOUT,
                   env=dict(os.environ, **host['environment']), check=True)
            validate_run(output, official, checkpoint, label)
            write_json(root / 'guidance_progress.json', dict(variant=variant, case=case, stage='openpose'))
            with (root / f'{variant}_{stem}.pose.log').open('a') as log:
                subprocess.run([pose_python, '-u', '-B', str(root / 'evaluate_pose2d_case.py'),
                                str(output), '--all-steps'], cwd=root, stdout=log, stderr=subprocess.STDOUT,
                               env=dict(os.environ, CUDA_VISIBLE_DEVICES=''), check=True)
            if {row['tag'] for row in read_json(output / 'pose_complete.json')['results']} != {
                    f'{label}_seed{seed}' for seed in SEEDS}:
                raise ValueError(f'Incomplete OpenPose evaluation: {output}')
    analyze(root)


def final_grid(out, case, images):
    tile = 360
    board = Image.new('RGB', (tile * len(GROUPS), 2 * (tile + 26)), 'white')
    draw = ImageDraw.Draw(board)
    for index, label in enumerate(GROUPS):
        for row, seed in enumerate(SEEDS):
            x, y = tile * index, (tile + 26) * row
            draw.text((x + 8, y + 7), f'{label}  seed {seed}', fill='black')
            with Image.open(images[label, seed]) as image:
                board.paste(image.convert('RGB').resize((tile, tile), Image.Resampling.LANCZOS), (x, y + 26))
    board.save(out / f'{case.split("/")[0]}_final.png')


def analyze(root):
    manifest = read_json(root / 'cases.json')
    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    source_pose = root / 'source_pose'
    trajectories, steps, missing_sources = [], [], []
    for case in manifest['cases']:
        b0, official = references(root, case)
        if dose.load_source(source_pose, case) is None:
            missing_sources.append(case)
        target = {seed: read_json(official / f'seed{seed}/target_input.json') for seed in SEEDS}
        fixed_uv = npz(official / 'seed100/teacher_input.npz')['uv0']
        origins = [
            (B0, B0, b0, manifest['baseline_provenance'], 0),
            ('T4a_off', T4A, official, manifest['t4a_provenance'], 0),
        ] + [(f'T4a_{variant}', f'T4a_{variant}', root / 'outputs' / f'stage{stage}' / case.replace('/', '_'),
               root.name, stage) for stage, variant in enumerate(HEADS, 1)]
        images, baseline_error = {}, {}
        for label, historical, folder, provenance, stage in origins:
            rows, detail = dose.analyze_case(folder, source_pose, stage, uv_reference=fixed_uv)
            steps.extend(dict(row, label=label) for row in detail if row['label'] == historical)
            by_seed = {row['seed']: row for row in rows if row['label'] == historical}
            for seed in SEEDS:
                tag = f'{historical}_seed{seed}'
                observer = folder / 'observations' / tag
                archive = npz(observer / 'hybrik_targets.npz')
                teacher = target[seed]
                bones, goal = teacher['masked_bones'], teacher['points_px']
                final = observer / 'final_hybrik.npz'
                row = dict(by_seed[seed], label=label, source_batch=provenance,
                           hybrik_to_fixed_target_deg=mean(
                               direction_errors(uv_points(points), goal, bones)['mean_deg'] for points in archive['uv0']),
                           hybrik_final_to_fixed_target_deg=(
                               direction_errors(npz(final)['openpose0'], goal, bones)['mean_deg'] if final.is_file() else None))
                error = row['final_mask_error_diag']
                if label == B0:
                    baseline_error[seed] = error
                base = baseline_error[seed]
                row['final_mask_error_diag_minus_b0'] = error - base if error is not None and base is not None else None
                trajectories.append(row)
                image = folder / 'runs' / tag / 'final_composited.png'
                if digest(image) != read_json(image.parent / 'complete.json')['final_sha256']:
                    raise ValueError(f'Final image hash mismatch: {image}')
                images[label, seed] = image
        final_grid(out, case, images)
    group_rows = dose.summarize(trajectories)
    for group in group_rows:
        matching = [row for row in trajectories if row['label'] == group['label']]
        for field in ('hybrik_to_fixed_target_deg', 'hybrik_final_to_fixed_target_deg', 'final_mask_error_diag_minus_b0'):
            group[field] = mean(row[field] for row in matching)
            group[field + '_n'] = sum(row[field] is not None for row in matching)
    group_rows.sort(key=lambda row: GROUPS.index(row['label']))
    write_csv(out / 'pose2d_guidance_trajectories.csv', trajectories)
    write_csv(out / 'pose2d_guidance_steps.csv', steps)
    write_csv(out / 'pose2d_guidance_groups.csv', group_rows)
    write_json(out / 'pose2d_guidance_summary.json', dict(
        groups=group_rows, trajectories=trajectories, missing_final_mask_error_source_cases=missing_sources,
        fixed_target_angle='Mean 2D direction error on the masked T4a bones against the archived step-zero target'))
    write_json(root / 'guidance_complete.json', dict(new_trajectories=8, reused_trajectories=8))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preflight', action='store_true')
    mode.add_argument('--analyze', action='store_true')
    mode.add_argument('--gpu', type=int)
    parser.add_argument('--pose-python')
    args = parser.parse_args()
    root = args.batch.resolve()
    if args.preflight:
        preflight(root)
    elif args.analyze:
        analyze(root)
    else:
        if not args.pose_python:
            parser.error('--gpu requires --pose-python')
        run(root, args.gpu, args.pose_python)
