"""Compare seven groups using the Pose2D metrics and Direct tracking logs."""

from PIL import Image, ImageDraw

import analyze_dose as dose
from analyze_hidden_nrdf import mean
from analyze_t4 import npz, uv_points
from d0_pose2d import (B0, D0_GROUPS, GROUPS, SEEDS, SOURCE, T4A, VARIANTS,
                       archive, digest, flat, output, read_json, stage_for, validate_pose, write_csv, write_json)
from t4_geometry import direction_errors


def direct_metrics(details):
    attempts = [row for row in details if 'direct_inner_accepted' in row]
    accepted = sum(row['direct_inner_accepted'] > 0 for row in attempts)
    return dict(direct_attempts=len(attempts), direct_accepted_steps=accepted,
                direct_acceptance_rate=accepted / len(attempts) if attempts else None)


def final_grid(out, case, images):
    tile = 360
    header = 26
    board = Image.new('RGB', (tile * len(GROUPS), len(SEEDS) * (tile + header)), 'white')
    draw = ImageDraw.Draw(board)
    for column, label in enumerate(GROUPS):
        for row, seed in enumerate(SEEDS):
            x, y = tile * column, (tile + header) * row
            draw.text((x + 8, y + 7), f'{label}  seed {seed}', fill='black')
            with Image.open(images[label, seed]) as image:
                board.paste(image.convert('RGB').resize((tile, tile), Image.Resampling.LANCZOS), (x, y + header))
    board.save(out / f'{case.split("/")[0]}_final.png')


def analyze(root, historical):
    manifest = read_json(root / 'cases.json')
    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    source_pose = root / 'source_pose'
    trajectories, steps, missing_sources = [], [], []
    for case in historical['cases']:
        if dose.load_source(source_pose, case) is None:
            missing_sources.append(case)
        official = archive(root, case, 'off')
        target = {seed: read_json(official / f'seed{seed}/target_input.json') for seed in SEEDS}
        fixed_uv = npz(official / 'seed100/teacher_input.npz')['uv0']
        origins = [
            (B0, B0, root / 'reference_b0' / flat(case), SOURCE, 0),
            ('T4a_off', T4A, official, SOURCE, 0),
            *((f'T4a_{v}', f'T4a_{v}', archive(root, case, v), SOURCE, 0) for v in VARIANTS[1:]),
            *((f'D0_{v}', f'D0_{v}', output(root, case, v), root.name, stage_for(case, v)) for v in VARIANTS),
        ]
        images, baseline_error = {}, {}
        for label, run_label, folder, provenance, stage in origins:
            validate_pose(folder, run_label, all_steps=stage > 0)
            rows, detail = dose.analyze_case(folder, source_pose, stage, uv_reference=fixed_uv)
            by_seed = {row['seed']: row for row in rows if row['label'] == run_label}
            for seed in SEEDS:
                tag = f'{run_label}_seed{seed}'
                observer = folder / 'observations' / tag
                history = npz(observer / 'hybrik_targets.npz')
                teacher = target[seed]
                bones, goal = teacher['masked_bones'], teacher['points_px']
                final = observer / 'final_hybrik.npz'
                detail_rows = [dict(row, label=label) for row in detail
                               if row['label'] == run_label and row['seed'] == seed]
                metrics = direct_metrics(detail_rows)
                if label in D0_GROUPS and metrics['direct_attempts'] != len(historical['group']['guided_steps']):
                    raise ValueError(f'Incomplete Direct logs: {observer}')
                steps.extend(detail_rows)
                row = dict(by_seed[seed], label=label, source_batch=provenance, **metrics,
                           hybrik_to_fixed_target_deg=mean(
                               direction_errors(uv_points(points), goal, bones)['mean_deg'] for points in history['uv0']),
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

    groups = dose.summarize(trajectories)
    for group in groups:
        matching = [row for row in trajectories if row['label'] == group['label']]
        for field in ('hybrik_to_fixed_target_deg', 'hybrik_final_to_fixed_target_deg',
                      'final_mask_error_diag_minus_b0', 'direct_acceptance_rate'):
            group[field + '_mean'] = mean(row[field] for row in matching)
            group[field + '_n'] = sum(row[field] is not None for row in matching)
        for field in ('direct_attempts', 'direct_accepted_steps'):
            group[field] = sum(row[field] for row in matching)
    groups.sort(key=lambda row: GROUPS.index(row['label']))
    write_csv(out / 'd0_pose2d_trajectories.csv', trajectories)
    write_csv(out / 'd0_pose2d_steps.csv', steps)
    write_csv(out / 'd0_pose2d_groups.csv', groups)
    write_json(out / 'd0_pose2d_summary.json', dict(
        groups=groups, trajectories=trajectories, missing_final_mask_error_source_cases=missing_sources,
        provenance=dict(b0_original=manifest['baseline_provenance'], t4a_off_original=manifest['t4a_provenance'],
                        reused_from=SOURCE, d0_recipe=historical['historical_batch']),
        fixed_target_angle='Mean 2D direction error on the masked T4a bones against the archived step-zero target',
        direct_acceptance='Direct steps with an accepted update divided by attempted Direct steps',
        direct_drop_pct='100 * (tracking loss before - tracking loss after) / tracking loss before'))
