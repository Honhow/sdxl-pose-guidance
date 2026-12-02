"""T4 metrics and trust-filtered HybrIK metrics for the robust study."""
from pathlib import Path
import argparse
import hashlib
import sys

import numpy as np

import analyze_dose as dose
from analyze_t4 import PROJECT, analyze_steps, npz, uv_points
from prepare_robust_hybrik import validate_baseline, validate_reference, validate_robust_prepared
from prepare_t4_targets import read, sha, write
from t4_geometry import ROBUST_TRUST_PX, direction_errors, pixels, robust_reading

sys.path.insert(0, str(PROJECT))
from run_case import (H3M5_GROUP, H3M5_SOURCE, H3_PROJECTION_GROUP, PROJECTION_GROUPS, RASTER_ONLY_SOURCES, TEACHER_TARGET_GROUPS,
                      T4M_GROUP_SETS, T4M_TARGET_GROUPS, T4_PROJECTION_GROUP, robust_teacher_identity)

B0 = 'B0_sdxl_baseline'
T4A = 'T4a_fixed_every5'
H3 = 'H3_t4a_moving_nrdf'
ANGLE_FIELDS = ('openpose_to_fixed_target_deg', 'hybrik_to_fixed_target_deg',
                'hybrik_final_to_fixed_target_deg', 'hybrik_consensus_final_to_fixed_target_deg')
PREVIEW_FIELDS = ('hybrik_to_fixed_target_deg', 'teacher_to_step20_2d_deg', 'teacher_to_step20_quat_deg')
DOSE_FIELDS = ('closer_fraction', 'gap_to_previous_teacher_deg', 'final_mask_error_diag', 'wall_minutes')
TRUSTED_DOSE_FIELDS = ('closer_fraction', 'gap_to_previous_teacher_deg', 'previous_gap_deg',
                       'teacher_correction_deg', 'teacher_drift_deg', 'hybrik_turn_10_25', 'hybrik_turn_10_50')


def mean_with_count(row, field, values):
    values = [value for value in values if value is not None]
    row[field + '_mean'] = float(np.mean(values)) if values else None
    row[field + '_n'] = len(values)


def verify_trace(folder, run, png, teacher_path, study, seed, previews, anchors, rows, *, archived_h3=False):
    group = study['groups'][run['label']]
    window = group.get('rotation_window')
    raster = None if window else sha(png)
    raster_only = group['teacher_source'] in RASTER_ONLY_SOURCES
    identity = robust_teacher_identity(group, seed)
    key, expected = next(iter(identity.items()))
    qtarget = None if raster_only or window else npz(teacher_path)['qtarget']
    qhash = None if qtarget is None else hashlib.sha256(qtarget.tobytes()).hexdigest()
    if (study['trust_threshold_px'] != ROBUST_TRUST_PX or
            group['initial_target_sha256'][str(seed)] != raster or run['initial_target_sha256'] != raster or
            (window is None and expected != sha(png.with_suffix('.json') if raster_only else teacher_path)) or
            run[key] != expected):
        raise ValueError('Robust protocol differs from prepared target: ' + str(folder))
    moving = {}
    if group['moving_spatial']:
        trace = read(folder / 'moving_spatial_target_hashes.json')
        if window is None:
            if ((run['label'] != H3_PROJECTION_GROUP and raster != study['t4a_target_sha256'][str(seed)]) or
                    trace[0] != dict(step=0, source_step=0, sha256=raster)):
                raise ValueError('Invalid moving step-zero target: ' + str(folder))
            trace = trace[1:]
        else:
            verify_window(folder, run, window, trace)
        if [entry['step'] for entry in trace] != run['active_guidance_steps']:
            raise ValueError('Invalid moving target schedule: ' + str(folder))
        moving = {entry['step']: entry for entry in trace}
    else:
        raster_hashes = read(folder / 'fixed_target_hashes.json')
        if (run['fixed_target_sha256'] != raster or
                raster_hashes != [dict(step=r['step'], sha256=r['fixed_target_sha256']) for r in rows] or
                len({r['sha256'] for r in raster_hashes}) != 1):
            raise ValueError('Unstable fixed teacher trace: ' + str(folder))
        qtrace = folder / 'direct_input_teacher_hashes.json'
        if (raster_only and qtrace.exists()) or (not raster_only and
                read(qtrace) != [dict(step=i, qtarget_sha256=qhash) for i in range(1, 101)]):
            raise ValueError('Unexpected fixed quaternion trace: ' + str(folder))
        if raster_only or run['label'] == T4_PROJECTION_GROUP:
            from PIL import Image
            with Image.open(png) as image:
                pixels_rgb = np.asarray(image.convert('RGB'), np.float32) / 255
            tensor = np.ascontiguousarray(pixels_rgb.transpose(2, 0, 1)[None] - .5)
            digest = hashlib.sha256(tensor.tobytes()).hexdigest()
            if raster_hashes != [dict(step=i, sha256=digest) for i in range(1, 101)]:
                raise ValueError('Step hashes differ from the step-zero raster: ' + str(folder))
    used = npz(folder / 'hybrik_targets.npz')
    used_index = {int(index) + 1: k for k, index in enumerate(used['indices'])}
    attempted = []
    skipped = []
    for row in rows:
        step = row['step']
        info = read(folder / f'step_{step-1:03d}.json')
        decision = info['hybrik_consistency']
        scheduled = run['method'] == 'direct_nrdf' and step in run['active_guidance_steps']
        expected = robust_reading(previews.get(step), *anchors, direct_scheduled=scheduled,
                                  gate=group['direct_gate'] is not None)
        if decision != expected or ('direct' in info) != (scheduled and not expected['direct_skipped']):
            raise ValueError(f'Invalid Direct gate in {folder}, step {step}')
        entry = moving.get(step)
        if entry != info.get('moving_spatial_target'):
            raise ValueError(f'Moving target trace differs in {folder}, step {step}')
        if entry is not None:
            png = folder / 'guidance_target' / f'step_{step-1:03d}.png'
            if entry['source_step'] != step or ((not archived_h3 or png.is_file()) and entry['sha256'] != sha(png)):
                raise ValueError(f'Moving target raster differs in {folder}, step {step}')
            row.update(moving_target_sha256=entry['sha256'], moving_target_source_step=step,
                       teacher_comparison_source='current pre-guidance NRDF teacher')
            if window:
                row.update(moving_target_input_steps=entry['source_steps'],
                           teacher_comparison_source='NRDF projection of the five-preview rotation medoid')
        if decision['direct_skipped']:
            skipped.append(step)
        if 'direct' in info:
            attempted.append(step)
            if (info['direct']['qtarget_sha256'] != qhash or
                    not np.array_equal(used['qtarget'][used_index[step]], qtarget)):
                raise ValueError(f'Direct qtarget changed in {folder}, step {step}')
            row['teacher_comparison_source'] = 'fixed step-zero Direct teacher'
        row.update(decision)
    count = len(rows) if window is None else window['observation_last_step']
    if (run['direct_attempted_steps'] != attempted or run['direct_skipped_steps'] != skipped or
            run['trusted_fraction'] != sum(r['trusted'] for r in rows[:count]) / count or
            run['consensus_trusted_fraction'] != sum(r['consensus_trusted'] for r in rows[:count]) / count):
        raise ValueError('Inconsistent robust accounting: ' + str(folder))


def verify_window(folder, run, window, trace):
    from rotation_window import METHOD, WINDOW_SIZE, medoid

    archive = npz(folder / 'hybrik_steps.npz')
    final_step = window['observation_last_step']
    if (window['method'] != METHOD or window['size'] != WINDOW_SIZE or final_step != 50 or
            list(archive['indices']) != list(range(final_step)) or
            run['fixed_target_sha256'] is not None or run['observed']['nrdf_guidance_steps'] != run['active_guidance_steps']):
        raise ValueError('Invalid H3m5 raw preview archive: ' + str(folder))
    for entry in trace:
        step = entry['step']
        steps = list(range(step - WINDOW_SIZE + 1, step + 1))
        if step < WINDOW_SIZE or step > final_step or entry['source_steps'] != steps:
            raise ValueError('Invalid five-preview source steps: ' + str(folder))
        pose, selected = medoid(steps, archive['q0'][step-WINDOW_SIZE:step], window['smpl_joint_indices'])
        digest = hashlib.sha256(np.asarray(pose, np.float32).tobytes()).hexdigest()
        if (entry['medoid_steps_by_smpl_joint'] != selected or entry['projection_input_q0_sha256'] != digest or
                np.asarray(entry['points_px']).shape != (18, 2) or not np.isfinite(entry['points_px']).all()):
            raise ValueError('H3m5 target differs from window medoid: ' + str(folder))


def step_rows(origin, tag, target_path, case, label, seed, provenance, anchors, study=None, files=None,
              *, archived_h3=False):
    teacher_source = study['groups'][label]['teacher_source'] if study else 'input'
    comparison = 'input' if label == H3M5_GROUP else teacher_source
    png, teacher = files or (target_path / f'target_{comparison}.png',
                             target_path / f'teacher_{comparison}.npz')
    target = read(png.with_suffix('.json'))
    folder = origin / 'observations' / tag
    run = read(origin / 'runs' / tag / 'complete.json')
    options = {}
    if label == H3M5_GROUP:
        window = study['groups'][label]['rotation_window']
        if window['masked_bones'] != target['masked_bones']:
            raise ValueError('H3m5 and T4a masked bones differ: ' + tag)
        options.update(last_preview_step=window['observation_last_step'], teacher_steps=run['active_guidance_steps'])
    rows = analyze_steps(origin, tag, target, case, label, seed, provenance, **options)
    data = npz(folder / 'hybrik_steps.npz')
    points = {int(index) + 1: data['openpose0'][k] if 'openpose0' in data else uv_points(data['uv0'][k])
              for k, index in enumerate(data['indices'])}
    if study:
        verify_trace(folder, run, png, teacher, study, seed, points, anchors, rows, archived_h3=archived_h3)
        final_path = folder / 'final_hybrik_consensus.npz'
    else:
        prefix = 'b0' if label == B0 else 't4a'
        final_path = target_path / f'{prefix}_final_consensus.npz'
    if read(final_path.with_suffix('.json'))['image_sha256'] != run['final_sha256']:
        raise ValueError('Final consensus provenance mismatch: ' + tag)
    final = npz(final_path)
    for row in rows:
        row['teacher_source'] = teacher_source
        if row['step'] in points:
            row['hybrik_to_fixed_target_deg'] = direction_errors(
                points[row['step']], target['points_px'], target['masked_bones'])['mean_deg']
        for field in PREVIEW_FIELDS:
            row[field + '_trusted'] = row[field] if row.get('trusted') else None
    rows[-1]['hybrik_consensus_final_to_fixed_target_deg'] = direction_errors(
        final['consensus_openpose'], target['points_px'], target['masked_bones'])['mean_deg']
    rows[-1]['hybrik_final_to_fixed_target_deg'] = direction_errors(
        final['transformed_openpose'][0], target['points_px'], target['masked_bones'])['mean_deg']
    return rows, final


def trusted_dose(trajectory, folder, rows, robust):
    result = {field + '_trusted': None for field in TRUSTED_DOSE_FIELDS}
    if not robust:
        return result
    trusted = {row['step'] for row in rows if row['trusted']}
    used = npz(folder / 'hybrik_targets.npz')
    indices = {int(i) + 1: k for k, i in enumerate(used['indices']) if int(i) + 1 in trusted}
    joints = [int(joint) - 1 for joint in trajectory['joints_compared'].split()]
    samples = {field: [] for field in TRUSTED_DOSE_FIELDS}
    for k in indices.values():
        samples['teacher_correction_deg'].append(dose.quat_angle(used['q0'][k], used['qtarget'][k])[joints].mean())
    for step in dose.CHECKPOINTS:
        if step not in indices or step - 5 not in indices:
            continue
        a, b = indices[step], indices[step - 5]
        new = dose.quat_angle(used['q0'][a], used['qtarget'][b])[joints].mean()
        old = dose.quat_angle(used['q0'][b], used['qtarget'][b])[joints].mean()
        samples['closer_fraction'].append(new < old)
        samples['gap_to_previous_teacher_deg'].append(new)
        samples['previous_gap_deg'].append(old)
        samples['teacher_drift_deg'].append(dose.quat_angle(used['qtarget'][a], used['qtarget'][b])[joints].mean())
    if trajectory['bone'] and 10 in indices:
        a, b = map(int, trajectory['bone'].split('-'))
        bone_vectors = used['uv0'][:, b] - used['uv0'][:, a]
        for step in (25, 50):
            if step in indices:
                angle = dose.vector_angle(bone_vectors[indices[10]], bone_vectors[indices[step]])
                if angle is not None:
                    samples[f'hybrik_turn_10_{step}'].append(angle)
    for field, values in samples.items():
        result[field + '_trusted'] = float(np.mean(values)) if values else None
        result[field + '_trusted_n'] = len(values)
    return result


def summarize(trajectories, labels):
    groups = dose.summarize(trajectories)
    groups.sort(key=lambda row: labels.index(row['label']))
    fields = ANGLE_FIELDS + ('trusted_fraction', 'consensus_trusted_fraction', 'direct_attempted_n', 'direct_skipped_n')
    fields += tuple(field + '_trusted' for field in TRUSTED_DOSE_FIELDS)
    fields += tuple(field + '_minus_t4a' for field in (*DOSE_FIELDS, *ANGLE_FIELDS))
    for row in groups:
        members = [r for r in trajectories if r['label'] == row['label']]
        for field in fields:
            mean_with_count(row, field, (r.get(field) for r in members))
        for field in PREVIEW_FIELDS:
            for population in ('all', 'trusted'):
                key = f'{field}_{population}'
                mean_with_count(row, key, (r.get(key + '_mean') for r in members))
    return groups


def projection_differences(case, seed, original_json, png, teacher):
    original = read(original_json)
    projected = read(png.with_suffix('.json'))
    if (projected['source_step'] != 0 or projected['seed'] != seed or
            projected['input_target_json_sha256'] != sha(original_json) or
            projected['points_px'] != original['teacher_points_px'] or
            projected['masked_bones'] != original['masked_bones'] or
            projected['raster_sha256'] != sha(png) or sha(teacher) != sha(original_json.with_name('teacher_input.npz'))):
        raise ValueError(f'T4p target differs from the archived input teacher for {case}, seed {seed}')
    return joint_differences(case, seed, original['points_px'], projected['points_px'], comparison='t4p')


def joint_differences(case, seed, original, comparison_points, comparison='teacher'):
    rows = []
    for index, (a, b) in enumerate(zip(original, comparison_points)):
        rows.append(dict(case=case, seed=seed, openpose_joint=index, t4a_x_px=a[0] if a is not None else None,
                         t4a_y_px=a[1] if a is not None else None,
                         **{f'{comparison}_x_px': b[0] if b is not None else None,
                            f'{comparison}_y_px': b[1] if b is not None else None},
                         distance_px=float(np.linalg.norm(np.asarray(a) - b)) if a is not None and b is not None else None))
    distances = [row['distance_px'] for row in rows if row['distance_px'] is not None]
    summary = dict(case=case, seed=seed, matched_joints=len(distances),
                   median_px=float(np.median(distances)) if distances else None,
                   max_px=max(distances) if distances else None)
    return rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--source-pose-dir', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--coco-annotations', type=Path)
    parser.add_argument('--coco-case-crops', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read(root / 'cases.json')
    new_labels = manifest['robust_hybrik_groups']
    projection = any(label in PROJECTION_GROUPS for label in new_labels)
    teacher_targets = new_labels == list(TEACHER_TARGET_GROUPS)
    t4m_nrdf = tuple(new_labels) in T4M_GROUP_SETS
    raster_groups = TEACHER_TARGET_GROUPS if teacher_targets else {}
    if t4m_nrdf:
        raster_groups = {label: T4M_TARGET_GROUPS[label] for label in new_labels if label in T4M_TARGET_GROUPS}
    h3m5 = H3M5_GROUP in new_labels
    labels = [B0, T4A, *(['T4m'] if t4m_nrdf else []), *([H3] if h3m5 else []), *new_labels]
    use_archived_h3 = projection and H3 not in new_labels
    if projection:
        if use_archived_h3:
            labels.append(H3)
        order = (B0, T4A, T4_PROJECTION_GROUP, H3, H3_PROJECTION_GROUP)
        labels.sort(key=lambda label: order.index(label) if label in order else len(order))
    out = args.out or root / 'analysis'
    out.mkdir(parents=True, exist_ok=True)
    source_dir = args.source_pose_dir or root / 'source_pose'
    trajectories, dose_steps, steps = [], [], []
    joint_rows, joint_summary = [], []
    for case in manifest['cases']:
        baseline = validate_baseline(root, case)
        reference = validate_reference(root, case)
        targets = validate_robust_prepared(root, case)
        if teacher_targets:
            from prepare_teacher_targets import validate_teacher_targets
            prepared = validate_teacher_targets(targets, case)
        elif t4m_nrdf:
            from prepare_t4m_nrdf import validate_nrdf_targets
            prepared = validate_nrdf_targets(targets, case, new_labels)
        dest = root / 'outputs/stage1' / case.replace('/', '_')
        prior, fresh = read(baseline / 'protocol.json'), read(dest / 'protocol.json')
        for key in ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength', 'model'):
            if (projection or teacher_targets or t4m_nrdf) and key == 'model':
                if ({k: v for k, v in prior[key].items() if k != 'snapshot'} !=
                        {k: v for k, v in fresh[key].items() if k != 'snapshot'}):
                    raise ValueError('B0 reuse mismatch: model identity')
            elif prior[key] != fresh[key]:
                raise ValueError('B0 reuse mismatch: ' + key)
        study = fresh['robust_hybrik_study']
        consensus = targets / 'consensus_hybrik.json'
        single = targets / 'visible_pose_hybrik.json'
        if (sha(consensus) != study['consensus_sha256'] or sha(single) != study['visible_pose_sha256']
                or study['t4a_target_sha256'] != read(reference / 'protocol.json')['t4_study']['fixed_target_sha256']):
            raise ValueError('Consensus changed: ' + case)
        anchors = (pixels(read(single)['points']), read(consensus)['visible_points_px'])
        variants = sorted({group['teacher_source'] for group in study['groups'].values()} - {'input', H3M5_SOURCE})
        uv_reference = npz(reference / 'dose_reference.npz')['uv0'][0]
        sources = [(baseline, [B0], manifest['baseline_provenance'], None),
                   (reference, [T4A], manifest['t4a_provenance'], None)]
        projected_files, teacher_files = {}, {}
        if t4m_nrdf:
            archived = root / 'reference_teacher_targets' / case
            archive_protocol = read(archived / 'protocol.json')
            for key in ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength'):
                if archive_protocol[key] != fresh[key]:
                    raise ValueError('T4m reuse mismatch: ' + key)
            if ({k: v for k, v in archive_protocol['model'].items() if k != 'snapshot'} !=
                    {k: v for k, v in fresh['model'].items() if k != 'snapshot'}):
                raise ValueError('T4m reuse mismatch: model identity')
            archived_study = archive_protocol['robust_hybrik_study']
            for key in ('consensus_sha256', 'visible_pose_sha256', 't4a_target_sha256', 'trust_threshold_px'):
                if archived_study[key] != study[key]:
                    raise ValueError('T4m reuse mismatch: ' + key)
            sources.append((archived, ['T4m'], manifest['teacher_targets_batch'], archived_study))
            median_source = TEACHER_TARGET_GROUPS['T4m']
            if any(v != archived_study['groups']['T4m'][k] for label, group in study['groups'].items()
                   if label in raster_groups
                   for k, v in group.items()
                   if k not in ('teacher_source', 'initial_target_sha256', 'teacher_json_sha256')):
                raise ValueError('New Spatial recipe differs from T4m: ' + case)
            variants.append(median_source)
            for seed in (100, 101):
                png = archived / 'targets' / f'seed{seed}' / f'target_{median_source}.png'
                if read(png.with_suffix('.json'))['masked_bones'] != read(
                        targets / f'seed{seed}/target_input.json')['masked_bones']:
                    raise ValueError('Archived T4m masked bones differ: ' + case)
                teacher_files[seed, median_source] = png, None
        if use_archived_h3:
            h3 = root / 'reference_h3' / case.replace('/', '_')
            h3_protocol = read(h3 / 'protocol.json')
            if any(h3_protocol[key] != prior[key] for key in
                   ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength', 'model')):
                raise ValueError('H3 reference differs from B0: ' + case)
            sources.append((h3, [H3], manifest['reference_batch'], h3_protocol['robust_hybrik_study']))
        if h3m5:
            h3 = root / 'reference_d0_h3' / case.replace('/', '_')
            h3_protocol = read(h3 / 'protocol.json')
            if any(h3_protocol[key] != prior[key] for key in
                   ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength', 'model')):
                raise ValueError('Archived H3 input differs from B0: ' + case)
            h3_study = h3_protocol['robust_hybrik_study']
            if any(h3_study[key] != study[key] for key in
                   ('consensus_sha256', 'visible_pose_sha256', 't4a_target_sha256', 'trust_threshold_px')):
                raise ValueError('Archived H3 uses a different visible reference: ' + case)
            sources.append((h3, [H3], manifest['h3_provenance'], h3_study))
        if projection:
            for seed in (100, 101):
                inputs = dest / 'package/inputs'
                png, teacher = inputs / f't4_target_projection_seed{seed}.png', inputs / f'teacher_input_seed{seed}.npz'
                projected_files[seed] = png, teacher
                rows, summary = projection_differences(case, seed, targets / f'seed{seed}/target_input.json', png, teacher)
                joint_rows.extend(rows)
                joint_summary.append(summary)
        if raster_groups:
            inputs = dest / 'package/inputs'
            for seed in (100, 101):
                original = read(targets / f'seed{seed}/target_input.json')
                for label, source in raster_groups.items():
                    png = inputs / f't4_target_{source}_seed{seed}.png'
                    frozen = prepared / f'seed{seed}/target_{source}.png'
                    if sha(png) != sha(frozen) or sha(png.with_suffix('.json')) != sha(frozen.with_suffix('.json')):
                        raise ValueError(f'Archived teacher differs from generation: {case}, {seed}, {source}')
                    teacher_files[seed, source] = png, None
                    target = read(frozen.with_suffix('.json'))
                    if target['masked_bones'] != original['masked_bones']:
                        raise ValueError(f'Masked bones differ from T4a: {case}, {seed}, {source}')
                    rows, summary = joint_differences(case, seed, original['points_px'], target['points_px'])
                    joint_rows.extend(dict(row, label=label) for row in rows)
                    joint_summary.append(dict(summary, label=label))
        sources.append((dest, new_labels, root.name, study))
        paired = {}
        for origin, origin_labels, provenance, source_study in sources:
            ts, ds = dose.analyze_case(origin, source_dir, 'stage1',
                uv_reference=None if origin == baseline else uv_reference)
            by_run = {(r['label'], r['seed']): r for r in ts}
            for label in origin_labels:
                for seed in (100, 101):
                    tag = f'{label}_seed{seed}'
                    target_path = targets / f'seed{seed}'
                    robust = source_study is not None
                    files = projected_files.get(seed) if label in PROJECTION_GROUPS else teacher_files.get(
                        (seed, source_study['groups'][label]['teacher_source'])) if robust else None
                    rows, final = step_rows(origin, tag, target_path, case, label, seed, provenance, anchors,
                                            source_study, files, archived_h3=h3m5 and label == H3)
                    traj = dict(by_run[label, seed], source_batch=provenance, teacher_source=rows[0]['teacher_source'])
                    traj.update({field: rows[-1][field] for field in ANGLE_FIELDS})
                    run = read(origin / 'runs' / tag / 'complete.json')
                    if t4m_nrdf and label in ('T4m', H3):
                        control = read(baseline / 'runs' / f'{B0}_seed{seed}' / 'complete.json')
                        if any(run[key] != control[key] for key in ('initial_sha256', 'noise_sha256')):
                            raise ValueError(f'Archived {label} latent differs from B0: {case}')
                    traj['trusted_fraction'] = run.get('trusted_fraction') if robust else None
                    traj['consensus_trusted_fraction'] = run.get('consensus_trusted_fraction') if robust else None
                    traj['direct_attempted_n'] = len(run['direct_attempted_steps']) if robust else None
                    traj['direct_skipped_n'] = len(run['direct_skipped_steps']) if robust else None
                    for field in PREVIEW_FIELDS:
                        mean_with_count(traj, field + '_all', (row[field] for row in rows))
                        mean_with_count(traj, field + '_trusted', (row[field + '_trusted'] for row in rows))
                    traj.update(trusted_dose(traj, origin / 'observations' / tag, rows, robust))
                    if not robust:
                        paired[label, seed, 'input'] = traj
                        for variant in variants:
                            staged = projected_files[seed] if variant == 'projection' else teacher_files.get((seed, variant))
                            new = read(staged[0].with_suffix('.json') if staged else target_path / f'target_{variant}.json')
                            reference_angles = analyze_steps(origin, tag, new, case, label, seed, provenance)[-1]
                            for field, points in (('hybrik_final_to_fixed_target_deg', final['transformed_openpose'][0]),
                                                  ('hybrik_consensus_final_to_fixed_target_deg', final['consensus_openpose'])):
                                reference_angles[field] = direction_errors(points, new['points_px'], new['masked_bones'])['mean_deg']
                            paired[label, seed, variant] = dict(traj, **{field: reference_angles[field] for field in ANGLE_FIELDS})
                    for control, suffix in ((B0, '_minus_b0'), (T4A, '_minus_t4a')):
                        comparison = 'input' if label == H3M5_GROUP else traj['teacher_source']
                        base = paired.get((control, seed, comparison))
                        for field in (*DOSE_FIELDS, *ANGLE_FIELDS):
                            traj[field + suffix] = (traj[field] - base[field]
                                if base is not None and traj[field] is not None and base[field] is not None else None)
                    trajectories.append(traj)
                    steps.extend(rows)
            dose_steps.extend(dict(r, source_batch=provenance) for r in ds if r['label'] in origin_labels)
    trajectories.sort(key=lambda row: (labels.index(row['label']), row['case'], row['seed']))
    steps.sort(key=lambda row: (labels.index(row['label']), row['case'], row['seed'], row['step']))
    dose_steps.sort(key=lambda row: (labels.index(row['label']), row['case'], row['seed'], row['step']))
    groups = summarize(trajectories, labels)
    without_tennis = summarize([r for r in trajectories if not r['case'].startswith('ann_430225/')], labels)
    prefix = ('t4m_nrdf' if t4m_nrdf else 'teacher_targets' if teacher_targets else
              't4_projection' if projection else 'robust_hybrik')
    for filename, rows in (
        ('dose_trajectories', trajectories), ('dose_steps', dose_steps), ('dose_groups', groups),
        (prefix + '_steps', steps), (prefix + '_groups', groups),
        (prefix + '_groups_without_tennis', without_tennis),
        (prefix + '_spatial_steps', [r for r in steps if r['spatial_before'] is not None]),
    ):
        dose.write_csv(out / (filename + '.csv'), rows)
    projection_summary = {}
    if projection or raster_groups:
        dose.write_csv(out / 'target_joint_differences_px.csv', joint_rows)
        dose.write_csv(out / 'target_joint_difference_summary_px.csv', joint_summary)
        projection_summary = dict(reference_batch=manifest['reference_batch'], target_joint_differences_px=joint_summary)
    if t4m_nrdf:
        projection_summary.update(teacher_targets_batch=manifest['teacher_targets_batch'])
    if h3m5:
        projection_summary.update(h3_provenance=manifest['h3_provenance'],
                                  h3m5_angle_reference='T4a input target for trajectory comparisons',
                                  h3m5_preview_steps=list(range(1, 51)))
    write(out / (prefix + '_summary.json'), dict(groups=groups, groups_without_tennis=without_tennis,
          trajectories=trajectories, baseline_provenance=manifest['baseline_provenance'],
          t4a_provenance=manifest['t4a_provenance'], t4_target_provenance=manifest['t4_target_provenance'],
          trust_threshold_px=ROBUST_TRUST_PX, **projection_summary,
          notes=['Both trust scores use pre-guidance previews. Trust-filtered metrics use the original T4 input anchors.',
                 'Trust-filtered dose pairs require both checkpoints to be trusted.',
                 'D0/D2 dose checkpoints use the fixed T4 input quaternions, including D2 skips.',
                 'The final consensus and its upright reading use the true final composite for all groups.',
                 'Final angle deltas use paired T4a and B0 evaluated against the same teacher and T4a masked bones.']))
    if t4m_nrdf:
        from analyze_t4m_nrdf_truth import DEFAULT_ANNOTATIONS, analyze_coco
        analyze_coco(root, out, args.coco_annotations or DEFAULT_ANNOTATIONS, args.coco_case_crops)
    print('Written', out, len(trajectories), 'trajectories', len(steps), 'steps')


if __name__ == '__main__':
    main()
