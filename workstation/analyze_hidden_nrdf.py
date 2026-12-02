"""Compare hidden-NRDF trajectories and verify which teacher each update used."""
import argparse
import hashlib
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import analyze_dose as dose
from analyze_t4 import PROJECT, npz, uv_points
from prepare_robust_hybrik import validate_reference
from prepare_t4_targets import read, sha, validate_baseline, validate_prepared, write
from t4_geometry import direction_errors

sys.path.insert(0, str(PROJECT))
from run_case import EVERY5, HIDDEN_NRDF_GROUPS, SEEDS, baseline_host

B0 = 'B0_sdxl_baseline'
T4A = 'T4a_fixed_every5'
H3 = 'H3_t4a_moving_nrdf'
D0 = 'D0_t4a_direct'
LABELS = (B0, T4A, H3, D0, *HIDDEN_NRDF_GROUPS)
MATCHED = ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength')
ADDITIONAL = ('hybrik_to_teacher_deg', 'visible_rotation_change_max_deg', 'direct_acceptance_rate',
              'hybrik_final_to_fixed_target_deg', 'final_mask_error_diag_minus_b0')


def bytes_sha(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def validate_references(root, case):
    baseline = validate_baseline(root, case)
    t4a = validate_reference(root, case)
    targets = validate_prepared(root, case, source='input', source_host='ws1auto')
    archived = root / 'reference_d0_h3' / case.replace('/', '_')
    prior, comparison = read(baseline / 'protocol.json'), read(archived / 'protocol.json')
    if any(prior[key] != comparison[key] for key in (*MATCHED, 'model')) or baseline_host(comparison) != 'ws1auto':
        raise ValueError('H3/D0 reference inputs or host differ: ' + case)
    study = comparison['robust_hybrik_study']
    mask = np.asarray(Image.open(baseline / 'package/inputs/mask.png').convert('L')) > 127
    rotation_sets = []
    for seed in SEEDS:
        target = targets / f'seed{seed}/target_input.png'
        source_teacher = target.with_name('teacher_input.npz')
        for path in (target, target.with_suffix('.json'), source_teacher):
            if sha(path) != sha(t4a / path.relative_to(targets)):
                raise ValueError('Staged input target differs from T4a: ' + str(path))
        reference = npz(source_teacher)
        rotation_sets.append(dose.masked_rotation_joints(reference['uv0'], mask))
        base = read(baseline / 'runs' / f'{B0}_seed{seed}/complete.json')
        for label in (H3, D0):
            tag = f'{label}_seed{seed}'
            folder = archived / 'runs' / tag
            run = read(folder / 'complete.json')
            if (any(run[key] != base[key] for key in ('initial_sha256', 'noise_sha256')) or
                    run['active_guidance_steps'] != list(EVERY5) or
                    study['groups'][label]['method'] != run['method'] or
                    run['teacher_npz_sha256'] != sha(source_teacher) or
                    run['initial_target_sha256'] != sha(target) or
                    run['final_sha256'] != sha(folder / 'final_composited.png')):
                raise ValueError('Invalid H3/D0 reference: ' + tag)
            if label == D0 and run['direct_input_qtarget_sha256'] != bytes_sha(reference['qtarget']):
                raise ValueError('D0 reference used another input teacher: ' + case)
    if not rotation_sets[0] or any(value != rotation_sets[0] for value in rotation_sets):
        raise ValueError('Expected a shared nonempty occluded rotation set: ' + case)
    return baseline, t4a, archived, targets


def mean(values):
    values = [value for value in values if value is not None]
    return float(np.mean(values)) if values else None


def angles(first, second):
    return dose.quat_angle(first.astype(np.float64), second.astype(np.float64))


def teacher_trace(folder, label, hidden, bones):
    group = HIDDEN_NRDF_GROUPS[label]
    rule, flow = group['teacher_rule'], group['flow']
    visible = sorted(set(range(21)) - set(hidden))
    previous = initial = None
    rows = []
    for step in (0, *EVERY5):
        path = folder / 'hidden_teachers' / f'step_{step:03d}'
        saved = npz(path.with_suffix('.npz'))
        meta = read(path.with_suffix('.json'))
        q0, target = saved['q0'], saved['qtarget']
        kind = 'input' if step == 0 else 'pre_spatial' if flow == 'parallel' else 'post_spatial'
        if (meta['source_step'] != step or meta['preview_kind'] != kind or meta['teacher_rule'] != rule or
                meta['rotation_indices'] != hidden or meta['source_skeleton_used'] or
                meta['qtarget_sha256'] != bytes_sha(target) or meta['preview_sha256'] != sha(path.with_suffix('.png')) or
                meta['teacher_npz_sha256'] != sha(path.with_suffix('.npz'))):
            raise ValueError('Teacher trace differs from archive: ' + str(path))
        if initial is None:
            initial = saved
        if rule == 'r2' and step:
            preview_q0 = saved['preview_q24'][1:22]
            expected_visible = initial['q0'][visible]
            anchored = ('rest', 'beta', 'root', 'focal', 'principal')
            fixed_full = [0, 22, 23]
            if (q0[hidden].tobytes() != preview_q0[hidden].tobytes() or
                    q0[visible].tobytes() != expected_visible.tobytes() or
                    saved['q24'][fixed_full].tobytes() != initial['q24'][fixed_full].tobytes() or
                    any(saved[key].tobytes() != initial[key].tobytes() for key in anchored)):
                raise ValueError('Invalid r2 stitch: ' + str(path))
        else:
            expected_visible = q0[visible]
        unchanged = target[visible].tobytes() == expected_visible.tobytes()
        if rule != 'r0' and not unchanged:
            raise ValueError('NRDF changed a locked rotation: ' + str(path))
        visible_change = 0.0 if unchanged else float(angles(target[visible], expected_visible).max())
        row = dict(step=step, preview_kind=kind, teacher_rule=rule, flow=flow,
                   qtarget_sha256=meta['qtarget_sha256'],
                   teacher_correction_deg=float(angles(q0[hidden], target[hidden]).mean()),
                   teacher_drift_deg=float(angles(previous[0][hidden], target[hidden]).mean()) if previous else None,
                   visible_rotation_change_max_deg=visible_change, visible_rotations_byte_identical=unchanged,
                   hybrik_to_teacher_deg=direction_errors(uv_points(saved.get('preview_uv0', saved['uv0'])),
                                                        uv_points(saved['uvtarget']), bones)['mean_deg'])
        if step:
            info = read(folder / f'step_{step-1:03d}.json')
            direct = info['direct']
            spatial = meta if flow == 'parallel' else previous[1]
            with Image.open(folder / 'guidance_target' / f'step_{step-1:03d}.png') as png:
                raster_sha = bytes_sha(np.asarray(png.convert('RGB')))
            if (info['hidden_spatial_teacher_step'] != spatial['source_step'] or
                    info['hidden_spatial_teacher_qtarget_sha256'] != spatial['qtarget_sha256'] or
                    raster_sha != spatial['spatial_raster_sha256'] or
                    direct['qtarget_sha256'] != meta['qtarget_sha256'] or direct['rotation_indices'] != hidden):
                raise ValueError('Spatial/Direct teacher handoff failed: ' + str(path))
            row.update(direct_accepted=direct['accepted'], spatial_teacher_step=spatial['source_step'])
        rows.append(row)
        previous = target, meta
    return rows


def summarize(trajectories):
    groups = dose.summarize(trajectories)
    groups.sort(key=lambda row: LABELS.index(row['label']))
    for group in groups:
        for field in ADDITIONAL:
            values = [r[field] for r in trajectories if r['label'] == group['label'] and r[field] is not None]
            group[field + '_mean'] = mean(values)
            group[field + '_n'] = len(values)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--source-pose-dir', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read(root / 'cases.json')
    source_dir = args.source_pose_dir or root / 'source_pose'
    missing_sources = [case for case in manifest['cases'] if dose.load_source(source_dir, case) is None]
    trajectories, teachers, dose_steps = [], [], []
    for case in manifest['cases']:
        baseline, t4a, archived, targets = validate_references(root, case)
        dest = root / 'outputs/stage1' / case.replace('/', '_')
        fresh, prior = read(dest / 'protocol.json'), read(baseline / 'protocol.json')
        if (any(fresh[key] != prior[key] for key in MATCHED) or
                {k: v for k, v in fresh['model'].items() if k != 'snapshot'} !=
                {k: v for k, v in prior['model'].items() if k != 'snapshot'}):
            raise ValueError('New runs differ from paired B0 inputs: ' + case)
        uv = npz(targets / 'seed100/teacher_input.npz')['uv0']
        study = fresh['hidden_nrdf_study']
        hidden = study['input_rotation_indices']
        sources = ((baseline, (B0,), manifest['baseline_provenance']),
                   (t4a, (T4A,), manifest['t4a_provenance']),
                   (archived, (H3, D0), manifest['robust_reference_batch']),
                   (dest, tuple(HIDDEN_NRDF_GROUPS), root.name))
        paired = {}
        for origin, labels, provenance in sources:
            ts, ds = dose.analyze_case(origin, source_dir, 'stage1', uv_reference=uv)
            by_run = {(r['label'], r['seed']): r for r in ts}
            dose_steps.extend(dict(r, source_batch=provenance) for r in ds if r['label'] in labels)
            for label in labels:
                for seed in SEEDS:
                    tag = f'{label}_seed{seed}'
                    folder = origin / 'observations' / tag
                    row = dict(by_run[label, seed], source_batch=provenance,
                               host_alias=baseline_host(read(origin / 'protocol.json')))
                    record = read(targets / f'seed{seed}/target_input.json')
                    bones = record['masked_bones']
                    used = npz(folder / 'hybrik_targets.npz')
                    run = read(origin / 'runs' / tag / 'complete.json')
                    final_file = folder / 'final_hybrik.npz'
                    row['hybrik_final_to_fixed_target_deg'] = (direction_errors(npz(final_file)['openpose0'],
                        record['points_px'], bones)['mean_deg'] if final_file.is_file() else None)
                    if label in HIDDEN_NRDF_GROUPS:
                        trace = teacher_trace(folder, label, hidden, bones)
                        teachers.extend(dict(t, case=case, label=label, seed=seed) for t in trace)
                        for key in ('teacher_correction_deg', 'hybrik_to_teacher_deg', 'teacher_drift_deg'):
                            row[key] = mean(t[key] for t in trace[1:])
                        row['visible_rotation_change_max_deg'] = max(t['visible_rotation_change_max_deg'] for t in trace)
                    else:
                        row['hybrik_to_teacher_deg'] = mean(direction_errors(uv_points(a), uv_points(b), bones)['mean_deg']
                                                          for a, b in zip(used['uv0'], used['uvtarget']))
                        row['visible_rotation_change_max_deg'] = None
                    row['direct_acceptance_rate'] = (run['observed']['direct_updates'] / len(run['active_guidance_steps'])
                                                    if run['method'] == 'direct_nrdf' else None)
                    if label == B0:
                        paired[seed] = row['final_mask_error_diag']
                    error, base_error = row['final_mask_error_diag'], paired[seed]
                    row['final_mask_error_diag_minus_b0'] = error - base_error if error is not None and base_error is not None else None
                    trajectories.append(row)
    trajectories.sort(key=lambda r: (LABELS.index(r['label']), r['case'], r['seed']))
    groups = summarize(trajectories)
    without_tennis = summarize([r for r in trajectories if not r['case'].startswith('ann_430225/')])
    out = args.out or root / 'analysis'
    out.mkdir(parents=True, exist_ok=True)
    for name, values in (('trajectories', trajectories), ('teacher_steps', teachers), ('dose_steps', dose_steps),
                         ('groups', groups), ('groups_without_tennis', without_tennis)):
        dose.write_csv(out / f'hidden_nrdf_{name}.csv', values)
    write(out / 'hidden_nrdf_summary.json', dict(groups=groups, groups_without_tennis=without_tennis,
          trajectories=trajectories, missing_final_mask_error_source_cases=missing_sources,
          notes=['H3 and D0 are archived ws1 runs. New trajectories run on ws2.',
          'Drift is the mean hidden quaternion angle between adjacent teachers, including step 0 to 5.',
          'Teacher previews composite available RGB outside the mask. Final error uses source pose only in evaluation.']))
    print('Written', out, len(trajectories), 'trajectories', len(teachers), 'teacher records')


if __name__ == '__main__':
    main()
