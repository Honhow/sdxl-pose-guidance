"""Summarize the depth/Direct study with its five paired controls in plan order."""
import argparse
import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image

import analyze_dose as dose
from analyze_depth_readout import PAIR_FIELDS, depth_steps, step100_metrics, summarize
from analyze_official_rg import MATCHED_FIELDS, SEEDS, Z1N, validate_official_references
from analyze_robust_hybrik import ANGLE_FIELDS, B0, T4A, mean_with_count
from analyze_t4 import analyze_steps, npz
from prepare_t4_targets import read, sha, write
from run_case import EVERY5
from t4_geometry import direction_errors

D0, H3 = 'D0_t4a_direct', 'H3_t4a_moving_nrdf'


def labels_for(manifest):
    return [B0, T4A, Z1N, D0, H3, *manifest['depth_direct_groups']]


def validate_references(root, case):
    baseline, t4a, provenance, z1n = validate_official_references(root, case)
    robust = root / 'reference_d0_h3' / case.replace('/', '_')
    prior, reference = read(baseline / 'protocol.json'), read(robust / 'protocol.json')
    if any(prior[k] != reference[k] for k in (*MATCHED_FIELDS, 'model')):
        raise ValueError('D0/H3 inputs differ from the paired B0: ' + case)
    study = reference['robust_hybrik_study']
    if sha(t4a / 'consensus_hybrik.json') != study['consensus_sha256']:
        raise ValueError('The H3 consensus reference differs: ' + case)
    for seed in SEEDS:
        teacher = t4a / f'seed{seed}/teacher_input.npz'
        qhash = hashlib.sha256(npz(teacher)['qtarget'].tobytes()).hexdigest()
        for label in (D0, H3):
            tag = f'{label}_seed{seed}'
            folder = robust / 'runs' / tag
            run = read(folder / 'complete.json')
            if (run['teacher_npz_sha256'] != sha(teacher) or run['active_guidance_steps'] != list(EVERY5) or
                    run['initial_target_sha256'] != sha(teacher.with_name('target_input.png')) or
                    run['final_sha256'] != sha(folder / 'final_composited.png')):
                raise ValueError('Invalid D0/H3 reference: ' + tag)
            if label == D0 and run['direct_input_qtarget_sha256'] != qhash:
                raise ValueError('D0 reference used a different qtarget: ' + case)
    return baseline, t4a, provenance, z1n, robust


def depth_grid_sha(path):
    digest = hashlib.sha256()
    with np.load(path, allow_pickle=False) as arrays:
        for key in ('body_depth', 'fit', 'limb_depth', 'support'):
            digest.update(arrays[key].tobytes())
    return digest.hexdigest()


def guidance_trace(dest, folder, run, rows, z1n, t4a, robust, baseline):
    seed, label, tag = (run[k] for k in ('seed', 'label', 'tag'))
    protocol = read(dest / 'protocol.json')
    study = protocol['depth_direct_study']
    snapshots = sorted((folder / 'readout_npz').glob('step_*.npz'))
    if run['readout_steps'] != list(EVERY5) or [p.stem for p in snapshots] != [f'step_{s:03d}' for s in EVERY5]:
        raise ValueError('Readout schedule differs for ' + tag)
    for path in snapshots:
        values = npz(path)
        if set(values) != {'pose', 'depth'} or any(v.shape != (2,3,128,128) or v.dtype != np.float16
                or not np.isfinite(v).all() for v in values.values()):
            raise ValueError('Malformed two-branch readout: ' + str(path))
    if label == 'B0_readout':
        record = run['baseline_final_comparison']
        b0 = baseline / 'runs' / f'{B0}_seed{seed}' / 'final_composited.png'
        actual = dest / 'runs' / tag / 'final_composited.png'
        byte_identical = actual.read_bytes() == b0.read_bytes()
        if (run['active_guidance_steps'] or any(run['observed'][k] for k in ('spatial_updates', 'direct_updates')) or
                (record['exact_native_eps_checks'], record['exact_no_latent_update_checks']) != (100,100)):
            raise ValueError('B0_readout stepwise parity failed: ' + tag)
        if (record['byte_identical'] != byte_identical or sha(b0) != record['reference_sha256'] or
                sha(actual) != record['final_sha256'] or run['final_sha256'] != record['final_sha256']):
            raise ValueError('B0_readout comparison record differs from saved PNGs: ' + tag)
        rows[-1]['baseline_final_byte_identical'] = byte_identical
        return

    teacher = t4a / f'seed{seed}/teacher_input.npz'
    historical = read(z1n / 'protocol.json')['depth_readout_study']
    for key in ('depth_head', 'teacher_npz_sha256', 'fixed_target_sha256', 'alignment', 'normalization'):
        if study[key] != historical[key]:
            raise ValueError('Z1n parity failed for ' + key)
    if run['teacher_npz_sha256'] != sha(teacher) or run['active_guidance_steps'] != list(EVERY5):
        raise ValueError('Incorrect teacher or guidance schedule: ' + tag)
    grid_path = Path('depth_checks') / f'seed{seed}.npz'
    depth_hash = run['initial_depth_target_sha256']
    matches_archive = depth_hash == depth_grid_sha(z1n / grid_path)
    if not matches_archive:
        if not protocol['baseline_prefix_policy']['cross_host']:
            raise ValueError('Step-zero depth target differs from Z1n: ' + tag)
        if depth_hash != depth_grid_sha(dest / grid_path):
            raise ValueError('Step-zero depth target differs from local render: ' + tag)
    rows[-1]['initial_depth_target_matches_archive'] = matches_archive
    moving = label == 'ZM1n_moving'
    if moving:
        targets = read(folder / 'moving_spatial_target_hashes.json')
        fixed_hash = sha(teacher.with_name('target_input.png'))
        if ([entry['step'] for entry in targets] != [0, *EVERY5] or targets[0]['sha256'] != fixed_hash or
                targets[0]['depth_target_sha256'] != run['initial_depth_target_sha256'] or
                targets[0]['angle_to_fixed_teacher_deg'] != 0.):
            raise ValueError('Incorrect moving target initialization: ' + tag)
    else:
        zfolder = z1n / 'observations' / f'{Z1N}_seed{seed}'
        reference = read(robust / 'runs' / f'{D0}_seed{seed}' / 'complete.json')
        if (run['direct_input_qtarget_sha256'] != reference['direct_input_qtarget_sha256'] or
                read(folder / 'fixed_target_hashes.json') != read(zfolder / 'fixed_target_hashes.json')):
            raise ValueError('Fixed pose or D0 qtarget differs: ' + tag)
    seen = []
    for row in rows:
        step = row['step']
        info = read(folder / f'step_{step-1:03d}.json')
        if 'depth_before' not in info:
            continue
        seen.append(step)
        row.update({key:value for key,value in info.items() if key.startswith(('depth_', 'pose_', 'direct_'))})
        row['spatial_update_rms'] = info['spatial_actual_update_rms']
        if moving:
            row.update({f'moving_{key}': value for key, value in info['moving_spatial_target'].items()})
            row['teacher_comparison_source'] = 'Current pre-update HybrIK/NRDF teacher'
            continue
        direct = info['direct']
        if direct['qtarget_sha256'] != run['direct_input_qtarget_sha256']:
            raise ValueError('Direct target changed: ' + tag)
        row.update(direct_accepted=direct['accepted'], direct_lr=direct['lr'],
            direct_before=direct['prior_before'], direct_after=direct['prior_after'],
            teacher_comparison_source='Fixed step-zero Direct teacher')
        if label == 'ZD1n_joint':
            if direct['trials'] or info['backtracking'] or (direct['accepted'] and
                    not math.isclose(info['spatial_actual_update_rms'], 1/step, rel_tol=2e-5, abs_tol=1e-7)):
                raise ValueError('Invalid joint RMS step: ' + tag)
    if seen != list(EVERY5):
        raise ValueError('Incomplete guidance trace for ' + tag)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--source-pose-dir', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read(root / 'cases.json')
    labels = labels_for(manifest)
    out = args.out or root / 'analysis'
    source_dir = args.source_pose_dir or root / 'source_pose'
    trajectories, steps, dose_steps = [], [], []
    for case in manifest['cases']:
        baseline, t4a, provenance, z1n, robust = validate_references(root, case)
        dest = root / 'outputs/stage1' / case.replace('/', '_')
        prior, fresh = read(baseline / 'protocol.json'), read(dest / 'protocol.json')
        if any(prior[k] != fresh[k] for k in MATCHED_FIELDS):
            raise ValueError('B0 reuse mismatch: ' + case)
        ignored = {'snapshot'} if fresh['baseline_prefix_policy']['cross_host'] else set()
        prior_model, fresh_model = ({k: v for k, v in p['model'].items() if k not in ignored} for p in (prior, fresh))
        if prior_model != fresh_model:
            raise ValueError('B0 reuse model mismatch: ' + case)
        with Image.open(t4a / 'package/inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        dose_reference = npz(t4a / 'dose_reference.npz')['uv0'][0]
        sources = ((baseline, [B0], manifest['baseline_provenance']),
                   (t4a, [T4A], manifest['t4a_reference_batch']),
                   (z1n, [Z1N], manifest['z1n_reference_batch']),
                   (robust, [D0,H3], manifest['robust_reference_batch']),
                   (dest, labels[5:], root.name))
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
                    target = read(teacher_path.with_name('target_input.json'))
                    rows = analyze_steps(origin, tag, target, case, label, seed, source)
                    if origin == dest:
                        guidance_trace(dest, folder, run, rows, z1n, t4a, robust, baseline)
                    elif label == Z1N:
                        depth_steps(z1n, folder, run, rows, t4a, teacher_path)
                    if label in (B0, T4A):
                        prefix = 'b0' if label == B0 else 't4a'
                        final_path = provenance / f'seed{seed}/{prefix}_final_consensus.npz'
                    else:
                        final_path = folder / 'final_hybrik_consensus.npz'
                    if read(final_path.with_suffix('.json'))['image_sha256'] != run['final_sha256']:
                        raise ValueError('Final pose provenance mismatch: ' + tag)
                    final = npz(final_path)
                    for field, points in zip(ANGLE_FIELDS[2:], (final['transformed_openpose'][0], final['consensus_openpose'])):
                        rows[-1][field] = direction_errors(points, target['points_px'], target['masked_bones'])['mean_deg']
                    geometry = step100_metrics(npz(folder / 'hybrik_steps.npz'), npz(teacher_path), target, mask)
                    rows[-1].update(geometry)
                    trajectory = dict(runs[label, seed], source_batch=source, teacher_source='input', **geometry)
                    for field in ('baseline_final_byte_identical', 'initial_depth_target_matches_archive'):
                        if field in rows[-1]:
                            trajectory[field] = rows[-1][field]
                    trajectory.update({field: rows[-1][field] for field in ANGLE_FIELDS})
                    mean_with_count(trajectory, 'hybrik_to_fixed_target_all', (r['hybrik_to_fixed_target_deg'] for r in rows))
                    paired[label, seed] = trajectory
                    for control, suffix in ((B0, '_minus_b0'), (T4A, '_minus_t4a')):
                        for field in PAIR_FIELDS:
                            value, reference = trajectory[field], paired.get((control, seed), {}).get(field)
                            trajectory[field + suffix] = value-reference if value is not None and reference is not None else None
                    trajectories.append(trajectory)
                    steps.extend(rows)
            dose_steps.extend(dict(r, source_batch=source) for r in ds if r['label'] in origin_labels)
    for rows in (trajectories, steps, dose_steps):
        rows.sort(key=lambda row: (labels.index(row['label']), row['case'], row['seed'], row.get('step', 0)))
    groups = summarize(trajectories, labels)
    without_tennis = summarize([r for r in trajectories if not r['case'].startswith('ann_430225/')], labels)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (('dose_trajectories', trajectories), ('dose_steps', dose_steps), ('dose_groups', groups),
                       ('depth_direct_steps', steps), ('depth_direct_guided_steps', [r for r in steps if 'depth_before' in r]),
                       ('depth_direct_groups', groups), ('depth_direct_groups_without_tennis', without_tennis)):
        dose.write_csv(out / (name + '.csv'), rows)
    write(out / 'depth_direct_summary.json', dict(groups=groups, groups_without_tennis=without_tennis,
        trajectories=trajectories, reference_batches={k: manifest[k] for k in (
            'baseline_provenance','t4a_reference_batch','t4a_provenance','t4_target_provenance',
            'z1n_reference_batch','robust_reference_batch')},
        notes=['Step-100 3D metrics use the pre-Euler HybrIK preview.',
               'Final fixed-target angles use the actual final composite.',
               'For the sequential group, pose/depth gradients precede Spatial and Direct gradients follow Spatial.']))
    print('Written', out, len(trajectories), 'trajectories', len(steps), 'steps')


if __name__ == '__main__':
    main()
