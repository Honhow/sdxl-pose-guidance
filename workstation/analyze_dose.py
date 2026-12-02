"""Summarize a dose-study batch: does the guided pose follow the NRDF teacher, and does the limb keep its direction?

Usage (on the workstation, any Python with numpy + Pillow):
    python3 analyze_dose.py <batch_root> [--source-pose-dir DIR] [--out DIR]

<batch_root>/outputs/stage*/<case>/ are the run_case.py outputs (observations/, runs/, pose_complete.json).
--source-pose-dir: optional folder with <ann>.json holding the full-source OpenPose (18 keypoints, normalized,
                   key 'selected_body_keypoints' or 'points'); enables the final masked-joint 2D error.
Writes dose_trajectories.csv, dose_steps.csv, dose_groups.csv and dose_summary.json into --out (default <batch_root>/analysis).
"""
from pathlib import Path
import argparse, csv, json, math, sys
import numpy as np
from PIL import Image

# SMPL kinematic tree and SMPL->OpenPose18 correspondences (same as runtime/geometry.py).
PARENTS = np.array([-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19, 20, 21])
SMPL_TO_OPENPOSE = dict([(16, 5), (18, 6), (20, 7), (17, 2), (19, 3), (21, 4),
                         (1, 11), (4, 12), (7, 13), (2, 8), (5, 9), (8, 10)])
CHECKPOINTS = list(range(10, 51, 5))          # compare state at s with teacher built at s-5
DIRECTION_STEPS = (10, 25, 30, 50, 100)


def quat_angle(a, b):
    """Rotation angle in degrees between unit quaternions (sign-invariant), per joint."""
    a = a / np.linalg.norm(a, axis=-1, keepdims=True)
    b = b / np.linalg.norm(b, axis=-1, keepdims=True)
    return np.degrees(2 * np.arccos(np.clip(np.abs((a * b).sum(-1)), 0, 1)))


def vector_angle(u, v):
    if u is None or v is None:
        return None
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu < 1e-6 or nv < 1e-6:
        return None
    return float(np.degrees(np.arccos(np.clip(np.dot(u, v) / (nu * nv), -1, 1))))


def inside(mask, xy):
    x, y = int(round(xy[0])), int(round(xy[1]))
    return 0 <= x < mask.shape[1] and 0 <= y < mask.shape[0] and bool(mask[y, x])


def masked_rotation_joints(uv, mask):
    """Rotation indices (into q[1:22], i.e. SMPL joint j -> column j-1) whose child joint lies in the mask."""
    joints = sorted({int(PARENTS[c]) for c in range(1, 24)
                     if 1 <= PARENTS[c] <= 21 and inside(mask, uv[c])})
    return [j - 1 for j in joints]


def distal_bone(uv, mask):
    """(parent, child) SMPL joints of the most distal masked bone that maps to OpenPose, else most distal masked bone."""
    depth = np.zeros(24, int)
    for j in range(1, 24):
        depth[j] = depth[PARENTS[j]] + 1
    children = [c for c in range(1, 24) if inside(mask, uv[c]) and PARENTS[c] >= 1]
    if not children:
        return None
    mapped = [c for c in children if c in SMPL_TO_OPENPOSE and int(PARENTS[c]) in SMPL_TO_OPENPOSE]
    pool = mapped or children
    child = max(pool, key=lambda c: (depth[c], c))
    return int(PARENTS[child]), int(child)


def read_json(path):
    return json.loads(Path(path).read_text())


def openpose_vector(points, bone):
    if points is None or bone is None:
        return None
    a, b = SMPL_TO_OPENPOSE.get(bone[0]), SMPL_TO_OPENPOSE.get(bone[1])
    if a is None or b is None or points[a] is None or points[b] is None:
        return None
    return np.array([points[b]['x'] - points[a]['x'], points[b]['y'] - points[a]['y']], float)


def load_source(source_dir, case_name):
    if source_dir is None:
        return None
    ann = case_name.split('/')[0]
    for candidate in (source_dir / f'{ann}.json', source_dir / ann / 'source_openpose.json', source_dir / ann / 'source_pose.json'):
        if candidate.is_file():
            data = read_json(candidate)
            points = data.get('selected_body_keypoints', data.get('points'))
            out = []
            for p in list(points)[:18]:
                if p is None:
                    out.append(None)
                elif isinstance(p, dict):
                    out.append(dict(x=float(p['x']), y=float(p['y'])))
                else:  # pixel pair on 1024 x 1024
                    out.append(dict(x=float(p[0]) / 1024, y=float(p[1]) / 1024))
            return (out + [None] * 18)[:18]
    return None


def final_error(source, final_points, mask):
    """Mean distance of masked source joints, as a fraction of the image diagonal (matched joints only)."""
    if source is None or final_points is None:
        return None, None, None
    h, w = mask.shape
    wanted = [j for j, p in enumerate(source) if p is not None and inside(mask, (p['x'] * w, p['y'] * h))]
    matched = [j for j in wanted if final_points[j] is not None]
    if not matched:
        return None, 0, len(wanted)
    d = [math.hypot(source[j]['x'] - final_points[j]['x'], source[j]['y'] - final_points[j]['y']) for j in matched]
    return float(np.mean(d)) / math.sqrt(2), len(matched), len(wanted)


def analyze_case(dest, source_dir, stage, *, uv_reference=None):
    protocol = read_json(dest / 'protocol.json')
    case_name = protocol['case']
    mask = np.asarray(Image.open(dest / 'package/inputs/mask.png').convert('L')) > 127
    source = load_source(source_dir, case_name)
    poses = {}
    if (dest / 'pose_complete.json').is_file():
        for result in read_json(dest / 'pose_complete.json')['results']:
            poses[result['tag']] = {frame['step']: frame['selected_body_keypoints'] for frame in result['frames']}
    tags = sorted(p.name for p in (dest / 'observations').iterdir() if (p / 'hybrik_targets.npz').is_file())
    # One joint set per case, from the earliest recorded HybrIK estimate, so all groups are compared on the same joints.
    reference_tag = next((t for t in tags if t.startswith('C0_') and t.endswith('seed100')), tags[0] if tags else None)
    if reference_tag is None:
        return [], []
    if uv_reference is None:
        with np.load(dest / 'observations' / reference_tag / 'hybrik_targets.npz') as z:
            uv_reference = z['uv0'][0]
    joints = masked_rotation_joints(uv_reference, mask)
    bone = distal_bone(uv_reference, mask)
    if not joints:
        print(f'WARNING {case_name}: no SMPL joint projects into the mask; using all 21 rotations', file=sys.stderr)
        joints = list(range(21))
    trajectories, steps = [], []
    for tag in tags:
        label, seed = tag.rsplit('_seed', 1)
        folder = dest / 'observations' / tag
        with np.load(folder / 'hybrik_targets.npz') as z:
            index = {int(i) + 1: k for k, i in enumerate(z['indices'])}
            q0, qt, uv0 = z['q0'], z['qtarget'], z['uv0']
        closer, gaps_new, gaps_old, corrections, drifts = [], [], [], [], []
        for s in CHECKPOINTS:
            if s in index and s - 5 in index:
                a, b = index[s], index[s - 5]
                new = float(quat_angle(q0[a], qt[b])[joints].mean())
                old = float(quat_angle(q0[b], qt[b])[joints].mean())
                closer.append(new < old); gaps_new.append(new); gaps_old.append(old)
                drifts.append(float(quat_angle(qt[a], qt[b])[joints].mean()))
        for s, k in sorted(index.items()):
            corrections.append(float(quat_angle(q0[k], qt[k])[joints].mean()))
        hybrik_dir = {s: (uv0[index[s]][bone[1]] - uv0[index[s]][bone[0]]) if bone and s in index else None
                      for s in DIRECTION_STEPS}
        pose = poses.get(tag, {})
        open_dir = {s: openpose_vector(pose.get(s), bone) for s in DIRECTION_STEPS}
        # Per guided step statistics.
        spatial_drops, direct_drops, lrs, inner_ok = [], [], [], []
        for path in sorted(folder.glob('step_*.json')):
            info = read_json(path)
            step = int(path.stem.split('_')[1]) + 1
            row = dict(stage=stage, case=case_name, label=label, seed=int(seed), step=step)
            if info.get('spatial_before'):
                row['spatial_drop_pct'] = 100 * (1 - info['spatial_after'] / info['spatial_before'])
                spatial_drops.append(row['spatial_drop_pct'])
            direct = info.get('direct')
            if direct:
                row['direct_drop_pct'] = 100 * (1 - direct['prior_after'] / direct['prior_before']) if direct['prior_before'] else None
                row['direct_first_lr'] = direct['lr']
                row['direct_inner_accepted'] = direct.get('direct_inner_steps_accepted', int(direct['accepted']))
                row['direct_trials_first'] = len(direct['trials'])
                if row['direct_drop_pct'] is not None:
                    direct_drops.append(row['direct_drop_pct'])
                lrs.append(direct['lr']); inner_ok.append(row['direct_inner_accepted'])
            teacher = (direct or {}).get('teacher') or info.get('teacher') or info.get('probe_teacher')
            if teacher:
                row['nrdf_before'] = teacher['raw_before']; row['nrdf_after'] = teacher['raw_after']
            row['probe_only'] = bool(info.get('probe_only', False))
            if len(row) > 6:
                steps.append(row)
        run = dest / 'runs' / tag / 'complete.json'
        wall = read_json(run)['wall_seconds'] if run.is_file() else None
        err, matched, wanted = final_error(source, pose.get(100), mask)
        trajectories.append(dict(
            stage=stage, case=case_name, label=label, seed=int(seed),
            joints_compared=' '.join(str(j + 1) for j in joints), bone=f'{bone[0]}-{bone[1]}' if bone else '',
            closer_fraction=float(np.mean(closer)) if closer else None, checkpoints=len(closer),
            gap_to_previous_teacher_deg=float(np.mean(gaps_new)) if gaps_new else None,
            previous_gap_deg=float(np.mean(gaps_old)) if gaps_old else None,
            teacher_correction_deg=float(np.mean(corrections)) if corrections else None,
            teacher_drift_deg=float(np.mean(drifts)) if drifts else None,
            hybrik_turn_10_25=vector_angle(hybrik_dir[10], hybrik_dir[25]),
            hybrik_turn_10_50=vector_angle(hybrik_dir[10], hybrik_dir[50]),
            openpose_turn_10_25=vector_angle(open_dir[10], open_dir[25]),
            openpose_turn_10_50=vector_angle(open_dir[10], open_dir[50]),
            openpose_turn_10_100=vector_angle(open_dir[10], open_dir[100]),
            openpose_turn_30_100=vector_angle(open_dir[30], open_dir[100]),
            openpose_turn_50_100=vector_angle(open_dir[50], open_dir[100]),
            spatial_drop_pct_median=float(np.median(spatial_drops)) if spatial_drops else None,
            direct_drop_pct_median=float(np.median(direct_drops)) if direct_drops else None,
            direct_first_lr_median=float(np.median(lrs)) if lrs else None,
            direct_inner_accepted_mean=float(np.mean(inner_ok)) if inner_ok else None,
            final_mask_error_diag=err, final_matched_joints=matched, final_source_joints=wanted,
            wall_minutes=wall / 60 if wall else None))
    return trajectories, steps


def write_csv(path, rows):
    keys = []
    for row in rows:
        keys.extend(k for k in row if k not in keys)
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def summarize(trajectories):
    groups = {}
    for row in trajectories:
        groups.setdefault(row['label'], []).append(row)
    fields = ('closer_fraction', 'gap_to_previous_teacher_deg', 'teacher_correction_deg', 'teacher_drift_deg',
              'hybrik_turn_10_50', 'openpose_turn_10_100', 'openpose_turn_30_100', 'spatial_drop_pct_median', 'direct_drop_pct_median',
              'direct_inner_accepted_mean', 'final_mask_error_diag', 'wall_minutes')
    out = []
    for label in sorted(groups):
        rows = groups[label]
        summary = dict(label=label, trajectories=len(rows))
        for field in fields:
            values = [r[field] for r in rows if r[field] is not None]
            summary[field + '_mean'] = float(np.mean(values)) if values else None
            summary[field + '_n'] = len(values)
        out.append(summary)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', type=Path)
    parser.add_argument('--source-pose-dir', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    out = args.out or args.root / 'analysis'
    out.mkdir(parents=True, exist_ok=True)
    trajectories, steps = [], []
    for stage_dir in sorted((args.root / 'outputs').glob('stage*')):
        for dest in sorted(p for p in stage_dir.iterdir() if (p / 'protocol.json').is_file()):
            t, s = analyze_case(dest, args.source_pose_dir, stage_dir.name)
            trajectories += t; steps += s
    if not trajectories:
        raise SystemExit('No finished trajectories with hybrik_targets.npz found under outputs/stage*/')
    groups = summarize(trajectories)
    write_csv(out / 'dose_trajectories.csv', trajectories)
    write_csv(out / 'dose_steps.csv', steps)
    write_csv(out / 'dose_groups.csv', groups)
    (out / 'dose_summary.json').write_text(json.dumps(dict(groups=groups, trajectories=trajectories), indent=2) + '\n')
    def fmt(v, d=2):
        return '   -  ' if v is None else f'{v:6.{d}f}'
    print(f"{'group':28s} n  closer  gap°   corr°  turn10-100°  dDirect%  finalErr  min")
    for g in groups:
        print(f"{g['label']:28s} {g['trajectories']:<2d} {fmt(g['closer_fraction_mean'])} {fmt(g['gap_to_previous_teacher_deg_mean'],1)} "
              f"{fmt(g['teacher_correction_deg_mean'],1)} {fmt(g['openpose_turn_10_100_mean'],1)}      {fmt(g['direct_drop_pct_median_mean'],1)}   "
              f"{fmt(g['final_mask_error_diag_mean'],4)} {fmt(g['wall_minutes_mean'],0)}")
    print('written to', out)


if __name__ == '__main__':
    main()
