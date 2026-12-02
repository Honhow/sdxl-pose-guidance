"""Analyze the depth study and the paired B0 and T4a references."""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image

import analyze_dose as dose
from analyze_robust_hybrik import B0, T4A, ANGLE_FIELDS, mean_with_count, validate_baseline, validate_reference
from analyze_t4 import analyze_steps, npz
from prepare_t4_targets import read, sha, write
from depth_readout import limb_geometry
from geometry import fk, qmat
from t4_geometry import direction_errors


GEOMETRY_FIELDS = ('step100_masked_quat_deg', 'step100_bone_3d_deg', 'step100_bone_2d_deg')
PAIR_FIELDS = ('final_mask_error_diag', *ANGLE_FIELDS, *GEOMETRY_FIELDS)


def validate_depth_references(root, case):
    baseline = validate_baseline(root, case)
    t4a = validate_reference(root, case)
    provenance = root / 'targets' / case
    prepared = read(provenance / 'prepare_complete.json')
    if prepared['case'] != case or prepared['source_host'] != 'ws1auto':
        raise ValueError('Expected the ws1 robust preparation: ' + case)
    for seed in (100, 101):
        for name in ('teacher_input.npz', 'target_input.png', 'target_input.json',
                     'b0_final_consensus.npz', 'b0_final_consensus.json',
                     't4a_final_consensus.npz', 't4a_final_consensus.json'):
            relative = f'seed{seed}/{name}'
            folder = t4a if name.startswith(('teacher_', 'target_')) else provenance
            if sha(folder / relative) != prepared['sha256'][relative]:
                raise ValueError('Changed depth-study reference: ' + str(folder / relative))
    return baseline, t4a, provenance


def step100_metrics(observations, teacher, target, mask):
    indices = np.flatnonzero(observations['indices'] == 99)
    if len(indices) != 1:
        raise ValueError('Expected one pre-update HybrIK reading at step 100')
    k = int(indices[0])
    full_pose = np.concatenate((teacher['q24'][:1], teacher['qtarget'], teacher['q24'][22:]))
    teacher3d = fk(teacher['rest'], qmat(full_pose))
    bones, _ = limb_geometry(target['masked_bones'])
    angle3d = direction_errors(observations['joints3d_hybrik'][k], teacher3d, bones)
    angle2d = direction_errors(observations['uv0'][k], teacher['uvtarget'], bones)
    joints = dose.masked_rotation_joints(teacher['uv0'], mask)
    angles = dose.quat_angle(observations['q0'][k].astype(float), teacher['qtarget'].astype(float))[joints]
    return dict(step100_masked_quat_deg=float(angles.mean()) if len(angles) else None,
        step100_masked_quat_joints=[j+1 for j in joints], step100_masked_quat_per_joint_deg=angles.tolist(),
        step100_bone_3d_deg=angle3d['mean_deg'], step100_bone_2d_deg=angle2d['mean_deg'],
        step100_bone_3d_per_bone_deg=angle3d['per_bone_deg'], step100_bone_2d_per_bone_deg=angle2d['per_bone_deg'],
        step100_bones_smpl=bones)


def depth_steps(dest, folder, run, steps, t4a, teacher_path):
    study = read(dest / 'protocol.json')['depth_readout_study']
    group = study['groups'][run['label']]
    normalized = group.get('normalize_gradients', False)
    if normalized != run.get('normalize_gradients', False):
        raise ValueError('Depth gradient normalization differs from the protocol: ' + run['tag'])
    seed = run['seed']
    reference_hash = sha(teacher_path.with_name('target_input.png'))
    staged = dest / 'package' / 'inputs'
    if (study['fixed_target_sha256'][str(seed)] != reference_hash or
            sha(staged / f't4_target_seed{seed}.png') != reference_hash or
            run['teacher_npz_sha256'] != sha(teacher_path) or
            sha(staged / f'depth_teacher_seed{seed}.npz') != run['teacher_npz_sha256']):
        raise ValueError('Depth run did not use the archived T4a teacher: ' + run['tag'])
    expected = run['active_guidance_steps']
    if expected != group['guided_steps'] or run['observed']['direct_updates'] or run['observed']['nrdf_teacher_calls']:
        raise ValueError('Invalid depth-only guidance schedule or Direct update: ' + run['tag'])
    if group['pose_weight']:
        reference = t4a / 'observations' / f'{T4A}_seed{seed}' / 'fixed_target_hashes.json'
        if run['fixed_target_sha256'] != reference_hash or read(folder / reference.name) != read(reference):
            raise ValueError('Pose target tensor differs from historical T4a: ' + run['tag'])
    elif run['fixed_target_sha256'] is not None or (folder / 'fixed_target_hashes.json').exists():
        raise ValueError('Z0 used a pose target: ' + run['tag'])
    seen = []
    for row in steps:
        info = read(folder / f"step_{row['step']-1:03d}.json")
        if 'depth_before' not in info:
            continue
        seen.append(row['step'])
        if (info['pose_weight'] != group['pose_weight'] or info['depth_weight'] != group['depth_weight'] or
                info['depth_target_pixels'] <= 0 or
                any((info[key] is not None) != bool(group['pose_weight']) for key in ('pose_before','pose_after'))):
            raise ValueError('Invalid depth loss trace: ' + run['tag'])
        if normalized:
            rms = (info['pose_gradient_mask_rms'], info['depth_gradient_mask_rms'])
            cosine = info['depth_pose_gradient_cosine']
            if (info['depth_gradient_unet_forward_count'] != 2 or
                    info['spatial_loss_mode'] != 'pose_and_depth_normalized_gradients' or
                    any(not math.isfinite(value) or value < 0 for value in rms) or
                    ((cosine is not None) != all(rms)) or
                    (cosine is not None and not -1 <= cosine <= 1)):
                raise ValueError('Invalid normalized depth gradient trace: ' + run['tag'])
        row.update({key:value for key,value in info.items() if key.startswith(('depth_','pose_'))})
    if seen != expected:
        raise ValueError('Missing depth loss trace: ' + run['tag'])


def summarize(trajectories, labels):
    groups = dose.summarize(trajectories)
    groups.sort(key=lambda row: labels.index(row['label']))
    for group in groups:
        members = [r for r in trajectories if r['label'] == group['label']]
        for field in (*ANGLE_FIELDS, *GEOMETRY_FIELDS, 'hybrik_to_fixed_target_all',
                      *(field + suffix for field in PAIR_FIELDS for suffix in ('_minus_b0', '_minus_t4a'))):
            mean_with_count(group, field, (r.get(field) for r in members))
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--source-pose-dir', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read(root / 'cases.json')
    labels = [B0, T4A, *manifest['depth_readout_groups']]
    out = args.out or root / 'analysis'
    source_dir = args.source_pose_dir or root / 'source_pose'
    trajectories, steps, dose_steps = [], [], []
    for case in manifest['cases']:
        baseline, t4a, provenance = validate_depth_references(root, case)
        dest = root / 'outputs/stage1' / case.replace('/', '_')
        prior, fresh = read(baseline / 'protocol.json'), read(dest / 'protocol.json')
        for key in ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength', 'model'):
            if prior[key] != fresh[key]:
                raise ValueError('B0 reuse mismatch: ' + key)
        with Image.open(t4a / 'package/inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        dose_reference = npz(t4a / 'dose_reference.npz')['uv0'][0]
        sources = ((baseline, [B0], manifest['baseline_provenance']),
                   (t4a, [T4A], manifest['t4a_reference_batch']),
                   (dest, labels[2:], root.name))
        paired = {}
        for origin, origin_labels, source in sources:
            ts, ds = dose.analyze_case(origin, source_dir, 'stage1',
                uv_reference=None if origin == baseline else dose_reference)
            runs = {(r['label'], r['seed']): r for r in ts}
            for label in origin_labels:
                for seed in (100, 101):
                    tag = f'{label}_seed{seed}'
                    folder = origin / 'observations' / tag
                    run = read(origin / 'runs' / tag / 'complete.json')
                    teacher_path = t4a / f'seed{seed}/teacher_input.npz'
                    target = read(teacher_path.with_name('target_input.json'))
                    rows = analyze_steps(origin, tag, target, case, label, seed, source)
                    if origin == dest:
                        depth_steps(dest, folder, run, rows, t4a, teacher_path)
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
                    trajectory = dict(runs[label, seed], source_batch=source, teacher_source='input', **geometry)
                    trajectory.update({field:rows[-1][field] for field in ANGLE_FIELDS})
                    mean_with_count(trajectory, 'hybrik_to_fixed_target_all',
                                    (row['hybrik_to_fixed_target_deg'] for row in rows))
                    paired[label, seed] = trajectory
                    for control, suffix in ((B0, '_minus_b0'), (T4A, '_minus_t4a')):
                        previous = paired.get((control, seed), {})
                        for field in PAIR_FIELDS:
                            value, reference = trajectory[field], previous.get(field)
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
                       ('depth_readout_steps', steps), ('depth_readout_guided_steps', [r for r in steps if 'depth_before' in r]),
                       ('depth_readout_groups', groups), ('depth_readout_groups_without_tennis', without_tennis)):
        dose.write_csv(out / (name + '.csv'), rows)
    summary = dict(groups=groups, groups_without_tennis=without_tennis,
          trajectories=trajectories, baseline_provenance=manifest['baseline_provenance'],
          t4a_reference_batch=manifest['t4a_reference_batch'], t4a_provenance=manifest['t4a_provenance'],
          notes=['Step-100 3D metrics use the pre-Euler HybrIK preview for all groups.',
                 'Quaternion distances use local SMPL rotations whose child joint was in the input mask.',
                 'Bone angles use the same masked bones in camera-space 3D and projected 2D.',
                 'Final fixed-target angles use readings from the actual final composite.'])
    if 'depth_only_reference_batch' in manifest:
        summary['depth_only_reference_batch'] = manifest['depth_only_reference_batch']
    write(out / 'depth_readout_summary.json', summary)
    print('Written', out, len(trajectories), 'trajectories', len(steps), 'steps')


if __name__ == '__main__':
    main()
