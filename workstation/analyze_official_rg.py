"""Analyze masked AdamW and self-recurrence against the paired controls."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import analyze_dose as dose
from analyze_depth_readout import PAIR_FIELDS, depth_steps, step100_metrics, summarize, validate_depth_references
from analyze_robust_hybrik import ANGLE_FIELDS, B0, T4A, mean_with_count
from analyze_t4 import PROJECT, analyze_steps, npz
from prepare_t4_targets import read, sha, write
from t4_geometry import direction_errors

sys.path.insert(0, str(PROJECT))
from run_case import EVERY5, OFFICIAL_RG_GROUPS

Z1N = 'Z1n_pose_depth_norm'
LABELS = (B0, T4A, Z1N, *OFFICIAL_RG_GROUPS)
SEEDS = (100, 101)
MATCHED_FIELDS = ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength')


def validate_official_references(root, case):
    baseline, t4a, provenance = validate_depth_references(root, case)
    z1n = root / 'reference_z1n' / case.replace('/', '_')
    prior, depth = read(baseline / 'protocol.json'), read(z1n / 'protocol.json')
    study = depth['depth_readout_study']
    group = study['groups'][Z1N]
    if (any(depth[key] != prior[key] for key in MATCHED_FIELDS) or
            depth['model'] != prior['model'] or
            (group['pose_weight'], group['depth_weight'], group['normalize_gradients'], group['guided_steps'])
            != (1, 1., True, list(EVERY5))):
        raise ValueError('Expected paired Z1n r2 protocol: ' + case)
    for seed in SEEDS:
        tag = f'{Z1N}_seed{seed}'
        run = read(z1n / 'runs' / tag / 'complete.json')
        b0 = read(baseline / 'runs' / f'{B0}_seed{seed}' / 'complete.json')
        frames = baseline / 'frames' / b0['tag']
        if sha(frames / 'raw_004.png') != read(frames / 'manifest.json')[4]['raw_sha256']:
            raise ValueError('B0 step-5 preview differs from archive: ' + case)
        teacher = t4a / f'seed{seed}/teacher_input.npz'
        target_hash = sha(teacher.with_name('target_input.png'))
        staged = z1n / 'package/inputs'
        if (any(run[key] != b0[key] for key in ('initial_sha256', 'noise_sha256')) or
                run['fixed_target_sha256'] != target_hash or study['fixed_target_sha256'][str(seed)] != target_hash or
                sha(staged / f't4_target_seed{seed}.png') != target_hash or
                sha(teacher) != run['teacher_npz_sha256'] or
                sha(staged / f'depth_teacher_seed{seed}.npz') != run['teacher_npz_sha256'] or
                sha(z1n / 'runs' / tag / 'final_composited.png') != run['final_sha256']):
            raise ValueError('Z1n reference differs from T4a or its archive: ' + tag)
    return baseline, t4a, provenance, z1n


def guidance_trace(folder, run, rows, fresh):
    """Report one RMS per update and sum optimizer displacement across passes."""
    expected = run['active_guidance_steps']
    label = run['label']
    if fresh:
        group = OFFICIAL_RG_GROUPS[label]
        if (expected != list(group['steps']) or run['schedule'] != group['schedule'] or
                run['spatial_recurrence'] != group['repeats'] or
                run['observed']['direct_updates'] or run['observed']['nrdf_teacher_calls']):
            raise ValueError('Unexpected official RG run protocol: ' + run['tag'])
    repeat = run.get('spatial_recurrence', 1)
    updates = []
    seen = []
    for row in rows:
        step = row['step']
        info = read(folder / f'step_{step-1:03d}.json')
        if 'spatial_before' not in info:
            continue
        seen.append(step)
        passes = info.get('recurrence_passes', [dict(info, pass_index=0)])
        if [p['pass_index'] for p in passes] != list(range(repeat)):
            raise ValueError('Missing guidance passes: ' + run['tag'])
        total = 0.
        for entry in passes:
            rms = entry['spatial_actual_update_rms']
            if not math.isfinite(rms) or rms < 0:
                raise ValueError('Invalid update RMS: ' + run['tag'])
            if fresh and group['depth'] and 'depth_pose_gradient_cosine' not in entry:
                raise ValueError('Missing depth-gradient diagnostics: ' + run['tag'])
            total += rms
            updates.append(dict(case=row['case'], label=label, seed=run['seed'], step=step,
                source_batch=row['source_batch'], **{k:v for k,v in entry.items() if k.startswith(
                    ('spatial_', 'pose_', 'depth_', 'pass_index', 'noise_seed', 'renoise_variance'))}))
        if not math.isclose(total, info.get('spatial_total_update_rms', total), rel_tol=1e-9):
            raise ValueError('Inconsistent total update RMS: ' + run['tag'])
        row.update(spatial_total_update_rms=total, spatial_actual_update_rms=info['spatial_actual_update_rms'],
                   spatial_passes=len(passes))
    if seen != expected:
        raise ValueError('Guidance trace differs from schedule: ' + run['tag'])
    return updates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--source-pose-dir', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read(root / 'cases.json')
    labels = [label for label in LABELS if label not in OFFICIAL_RG_GROUPS or label in manifest['official_rg_groups']]
    out = args.out or root / 'analysis'
    source_dir = args.source_pose_dir or root / 'source_pose'
    trajectories, steps, dose_steps, updates = [], [], [], []
    for case in manifest['cases']:
        baseline, t4a, provenance, z1n = validate_official_references(root, case)
        dest = root / 'outputs/stage1' / case.replace('/', '_')
        prior, fresh = read(baseline / 'protocol.json'), read(dest / 'protocol.json')
        if any(prior[key] != fresh[key] for key in MATCHED_FIELDS):
            raise ValueError('B0 reuse mismatch: ' + case)
        # Both hosts verify the pinned model files, but their snapshot paths differ.
        if ({key: value for key, value in prior['model'].items() if key != 'snapshot'} !=
                {key: value for key, value in fresh['model'].items() if key != 'snapshot'}):
            raise ValueError('B0 reuse mismatch: model identity for ' + case)
        study = fresh['official_rg_study']
        depth_reference = read(z1n / 'protocol.json')['depth_readout_study']
        if any(OFFICIAL_RG_GROUPS[label]['depth'] for label in labels[3:]):
            for key in ('depth_head', 'teacher_npz_sha256', 'alignment', 'normalization'):
                if study[key] != depth_reference[key]:
                    raise ValueError('Z1n depth recipe differs: ' + key)
        with Image.open(t4a / 'package/inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        dose_reference = npz(t4a / 'dose_reference.npz')['uv0'][0]
        sources = ((baseline, [B0], manifest['baseline_provenance']),
                   (t4a, [T4A], manifest['t4a_reference_batch']),
                   (z1n, [Z1N], manifest['z1n_reference_batch']),
                   (dest, labels[3:], root.name))
        paired = {}
        for origin, origin_labels, source in sources:
            ts, ds = dose.analyze_case(origin, source_dir, 'stage1',
                                        uv_reference=None if origin == baseline else dose_reference)
            runs = {(r['label'], r['seed']): r for r in ts}
            for label in origin_labels:
                for seed in SEEDS:
                    tag = f'{label}_seed{seed}'
                    folder = origin / 'observations' / tag
                    run = read(origin / 'runs' / tag / 'complete.json')
                    teacher_path = t4a / f'seed{seed}/teacher_input.npz'
                    target_path = teacher_path.with_name('target_input.png')
                    target = read(target_path.with_suffix('.json'))
                    rows = analyze_steps(origin, tag, target, case, label, seed, source)
                    if label == Z1N:
                        depth_steps(origin, folder, run, rows, t4a, teacher_path)
                    if origin == dest:
                        hashes = f'observations/{T4A}_seed{seed}/fixed_target_hashes.json'
                        if (run['fixed_target_sha256'] != sha(target_path) or
                                sha(dest / 'package/inputs' / f't4_target_seed{seed}.png') != sha(target_path) or
                                read(folder / 'fixed_target_hashes.json') != read(t4a / hashes)):
                            raise ValueError('Fixed pose target differs from T4a: ' + tag)
                    if origin in (dest, z1n):
                        final_path = folder / 'final_hybrik_consensus.npz'
                    else:
                        prefix = 'b0' if label == B0 else 't4a'
                        final_path = provenance / f'seed{seed}/{prefix}_final_consensus.npz'
                    if read(final_path.with_suffix('.json'))['image_sha256'] != run['final_sha256']:
                        raise ValueError('Final pose provenance mismatch: ' + tag)
                    final = npz(final_path)
                    for field, points in zip(ANGLE_FIELDS[2:], (final['transformed_openpose'][0], final['consensus_openpose'])):
                        rows[-1][field] = direction_errors(points, target['points_px'], target['masked_bones'])['mean_deg']
                    geometry = step100_metrics(npz(folder / 'hybrik_steps.npz'), npz(teacher_path), target, mask)
                    rows[-1].update(geometry)
                    trace = guidance_trace(folder, run, rows, origin == dest)
                    trajectory = dict(runs[label,seed], source_batch=source, teacher_source='input', **geometry,
                                      total_guidance_update_rms=sum(p['spatial_actual_update_rms'] for p in trace))
                    trajectory.update({field:rows[-1][field] for field in ANGLE_FIELDS})
                    mean_with_count(trajectory, 'hybrik_to_fixed_target_all',
                                    (row['hybrik_to_fixed_target_deg'] for row in rows))
                    paired[label,seed] = trajectory
                    for control, suffix in ((B0, '_minus_b0'), (T4A, '_minus_t4a'), (Z1N, '_minus_z1n')):
                        previous = paired.get((control, seed), {})
                        for field in PAIR_FIELDS:
                            value, reference = trajectory[field], previous.get(field)
                            trajectory[field + suffix] = value-reference if value is not None and reference is not None else None
                    trajectories.append(trajectory)
                    steps.extend(rows)
                    updates.extend(trace)
            dose_steps.extend(dict(row, source_batch=source) for row in ds if row['label'] in origin_labels)
    for rows in (trajectories, steps, dose_steps, updates):
        rows.sort(key=lambda row: (labels.index(row['label']), row['case'], row['seed'], row.get('step', 0)))

    def grouped(rows):
        groups = summarize(rows, labels)
        for group in groups:
            members = [r for r in rows if r['label'] == group['label']]
            for field in ('total_guidance_update_rms', *(field + '_minus_z1n' for field in PAIR_FIELDS)):
                mean_with_count(group, field, (r.get(field) for r in members))
        return groups

    groups = grouped(trajectories)
    without_tennis = grouped([r for r in trajectories if not r['case'].startswith('ann_430225/')])
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (('dose_trajectories', trajectories), ('dose_steps', dose_steps), ('dose_groups', groups),
                       ('official_rg_steps', steps), ('official_rg_guidance_passes', updates),
                       ('official_rg_groups', groups), ('official_rg_groups_without_tennis', without_tennis)):
        dose.write_csv(out / (name + '.csv'), rows)
    write(out / 'official_rg_summary.json', dict(groups=groups, groups_without_tennis=without_tennis,
          trajectories=trajectories, reference_batches={label: manifest[key] for label, key in (
              (B0,'baseline_provenance'), (T4A,'t4a_reference_batch'), (Z1N,'z1n_reference_batch'))},
          notes=['Total guidance RMS sums the in-mask RMS of every optimizer pass, including all recurrence passes.',
                 'Step-100 3D metrics use the pre-Euler HybrIK preview. Final angles use the actual final composite.',
                 'Official AdamW uses the T4a/Z1n objectives and the SDXL inpainting latent mask.']))
    print('Written', out, len(trajectories), 'trajectories', len(updates), 'optimizer passes')


if __name__ == '__main__':
    main()
