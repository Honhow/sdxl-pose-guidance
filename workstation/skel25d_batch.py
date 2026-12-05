"""Validate reused trajectories, read final HybrIK poses, and assemble analysis."""

import argparse
from html import escape
import math
import os
from pathlib import Path
import sys

from kp25d_oracle_batch import B0, folder, match_protocol
from common import digest, read_json, write_csv, write_json
from kp25d_oracle import CASES, SEEDS, bone_angles, target_points
from readout_skel25d import RECIPES, STEP_RULE

ORACLE_BATCH = 'kp25d_oracle_20261203_071654_ws2'
REUSED = (B0, 'T4o_off', 'K25o')
ORDER = (*REUSED, *RECIPES)
DRIFT_METRICS = ('rgb_after', 'hidden_rgb_mse', 'depth_after', 'hidden_foreground_l1_canvas',
                 'hidden_mean_depth_error_canvas', 'hidden_readout_bone_deg', 'hidden_mean_xy_error_px', 'spatial_after')


def output_folder(root, case):
    return root / 'outputs/stage1' / case.replace('/', '_')


def run_record(path, tag):
    run = path / 'runs' / tag
    record = read_json(run / 'complete.json')
    final = run / 'final_composited.png'
    if digest(final) != record['final_sha256']:
        raise ValueError(f'Final image hash mismatch: {final}')
    return final, record


def preflight(root):
    for case in CASES:
        teacher_path = root / 'targets' / case
        teacher = read_json(teacher_path / 'teacher.json')
        archive = folder(root, 'T4o_off', case)
        protocol = read_json(archive / 'protocol.json')
        if (protocol['recipes']['T4o_off'] != STEP_RULE.protocol() or not protocol['teacher_from_original']
                or protocol['teacher_source_step'] != 0 or protocol['source_skeleton_used']
                or protocol['teacher']['target_sha256'] != teacher['target_sha256']
                or digest(teacher_path / 'joints.npz') != teacher['target_sha256']
                or digest(teacher_path / 'oracle_pose.png') != teacher['raster_sha256']
                or digest(teacher_path / 'oracle_on_original.png') != teacher['overlay_sha256']):
            raise ValueError(f'T4o_off recipe or teacher differs for {case}')
        controls = {seed: run_record(archive, f'T4o_off_seed{seed}')[1] for seed in SEEDS}
        for label in REUSED:
            path = folder(root, label, case)
            match_protocol(protocol, read_json(path / 'protocol.json'))
            poses = {row['tag']: row for row in read_json(path / 'pose_complete.json')['results']}
            for seed in SEEDS:
                tag = f'{label}_seed{seed}'
                _, run = run_record(path, tag)
                final = read_json(path / 'final_hybrik' / f'{tag}.json')
                if (poses[tag]['final']['composite_sha256'] != run['final_sha256']
                        or final['image_sha256'] != run['final_sha256'] or final['target_sha256'] != teacher['target_sha256']
                        or any(run[key] != controls[seed][key] for key in ('initial_sha256', 'noise_sha256'))):
                    raise ValueError(f'Archived comparison provenance changed: {case} {tag}')
                if label == B0:
                    if (run['method'] != 'baseline' or run['active_guidance_steps']
                            or any(run['observed'][key] for key in ('spatial_updates', 'direct_updates'))):
                        raise ValueError('B0 must be native unguided SDXL')
                elif (run['method'] != 'spatial' or run['active_guidance_steps'] != list(STEP_RULE.steps)
                      or not math.isclose(run['sum_step_sizes'], STEP_RULE.protocol()['nominal_total'], abs_tol=1e-10)
                      or run['fixed_target_sha256'] != teacher['target_sha256']):
                    raise ValueError(f'Archived oracle guidance changed: {case} {tag}')
                for suffix in ('full', 'steps040-060'):
                    if not (path / 'gifs' / f'{tag}_{suffix}.gif').is_file():
                        raise ValueError(f'Missing archived GIF: {case} {tag} {suffix}')
    write_json(root / 'references_validated.json', dict(
        source_batches={label: ORACLE_BATCH for label in REUSED},
        original_b0_source='readout_pose2d_20261129_063949_ws2', groups=list(REUSED)))
    print('Archived controls verified:', ', '.join(REUSED), flush=True)


def evaluate_finals(root, case):
    import numpy as np
    from PIL import Image
    from prepare_kp25d_oracle import clean_reader

    output = output_folder(root, case)
    target = root / 'targets' / case
    teacher = read_json(target / 'teacher.json')
    if digest(target / 'joints.npz') != teacher['target_sha256']:
        raise ValueError('Teacher changed between generation and final HybrIK evaluation')
    with np.load(target / 'joints.npz', allow_pickle=False) as pack:
        reference, hidden = pack['joints3d_m'], pack['hidden']
    reader = clean_reader(root, case)
    scale, offset = teacher['scale'], teacher['offset']
    affine = (scale[0], 0, offset[0], 0, scale[1], offset[1])
    for label in RECIPES:
        for seed in SEEDS:
            tag = f'{label}_seed{seed}'
            final, run = run_record(output, tag)
            dest = output / 'final_hybrik' / f'{tag}.json'
            identity = dict(case=case, label=label, seed=seed, source_batch=root.name,
                            image_sha256=run['final_sha256'], target_sha256=teacher['target_sha256'])
            if dest.is_file() and all(read_json(dest).get(key) == value for key, value in identity.items()):
                continue
            with Image.open(final) as image:
                original_frame = image.convert('RGB').transform(tuple(teacher['original_size']), Image.Transform.AFFINE,
                                                                 affine, Image.Resampling.BICUBIC)
            _, joints = target_points(reader(original_frame, teacher['bbox']))
            write_json(dest, dict(identity, joints3d_m=joints.tolist(), **bone_angles(joints, reference, hidden)))


def analyze(root):
    import numpy as np
    from PIL import Image, ImageDraw
    from analyze_dose import final_error, load_source

    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    rows, steps, figures = [], [], []
    references = read_json(root / 'references_validated.json')

    def href(path):
        return Path(os.path.relpath(path, out)).as_posix()

    for case in CASES:
        output = output_folder(root, case)
        protocol = read_json(output / 'protocol.json')
        match_protocol(protocol, read_json(folder(root, 'T4o_off', case) / 'protocol.json'))
        target = root / 'targets' / case
        teacher = read_json(target / 'teacher.json')
        depth_teacher = read_json(target / 'depth_teacher.json')
        with np.load(target / 'joints.npz', allow_pickle=False) as pack:
            oracle_pose = [dict(x=float(x) / 1024, y=float(y) / 1024) for x, y in pack['openpose18_px']]
        with Image.open(root / 'cases' / case / 'inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        source = load_source(root / 'source_pose', case)
        tile, heading = 300, 24
        board = Image.new('RGB', (tile * len(ORDER), len(SEEDS) * (tile + heading)), 'white')
        draw = ImageDraw.Draw(board)
        for column, label in enumerate(ORDER):
            path = folder(root, label, case) if label in REUSED else output
            batch = references['source_batches'].get(label, root.name)
            poses = {row['tag']: row for row in read_json(path / 'pose_complete.json')['results']}
            for row, seed in enumerate(SEEDS):
                tag = f'{label}_seed{seed}'
                final, record = run_record(path, tag)
                observed = read_json(path / 'final_hybrik' / f'{tag}.json')
                if (observed['target_sha256'] != teacher['target_sha256']
                        or observed['image_sha256'] != record['final_sha256']
                        or poses[tag]['final']['composite_sha256'] != record['final_sha256']):
                    raise ValueError(f'Final evaluation provenance changed: {case} {tag}')
                if label in RECIPES:
                    recipe = RECIPES[label]
                    expected = depth_teacher['sha256'] if recipe.depth else teacher['target_sha256']
                    if (protocol['recipes'][label] != recipe.protocol() or record['fixed_target_sha256'] != expected
                            or record['active_guidance_steps'] != list(STEP_RULE.steps)
                            or not math.isclose(record['sum_step_sizes'], STEP_RULE.protocol()['nominal_total'], abs_tol=1e-10)):
                        raise ValueError(f'Spatial recipe changed: {case} {tag}')
                trace = [] if label == B0 else [read_json(path / 'observations' / tag / f'step_{i:03d}.json')
                                                 for i in range(100)]
                if label == 'T4o_off':
                    for step in trace:
                        step['rgb_after'] = step['spatial_after']
                drift = {}
                if trace:
                    steps.extend(dict(case=case, label=label, seed=seed, **step) for step in trace)
                    for metric in DRIFT_METRICS:
                        start, end = trace[49].get(metric), trace[99].get(metric)
                        if start is not None and end is not None:
                            drift.update({f'{metric}_step50': start, f'{metric}_step100': end,
                                          f'{metric}_delta_50_to_100': end - start})
                keypoints = poses[tag]['final']['selected_body_keypoints']
                error, matched, wanted = final_error(source, keypoints, mask)
                oracle_error, oracle_matched, oracle_wanted = final_error(oracle_pose, keypoints, mask)
                rows.append(dict(case=case, label=label, seed=seed, source_batch=batch,
                                 final_mask_error_diag=error, matched_joints=matched, source_joints=wanted,
                                 oracle_final_mask_error_diag=oracle_error, oracle_matched_joints=oracle_matched,
                                 oracle_source_joints=oracle_wanted, hybrik_to_oracle_deg=observed['hybrik_to_oracle_deg'],
                                 hybrik_hidden_to_oracle_deg=observed['hybrik_hidden_to_oracle_deg'],
                                 hybrik_hidden_bones=observed['hybrik_hidden_bones'],
                                 full_gif=href(path / 'gifs' / f'{tag}_full.gif'),
                                 focus_gif=href(path / 'gifs' / f'{tag}_steps040-060.gif'), **drift))
                x, y = column * tile, row * (tile + heading)
                with Image.open(final) as image:
                    board.paste(image.convert('RGB').resize((tile, tile), Image.Resampling.LANCZOS), (x, y + heading))
                draw.text((x + 8, y + 6), f'{label}  seed {seed}', fill='black')
        overview = case.replace('/', '_') + '_final.png'
        board.save(out / overview)
        figures.append(dict(case=case, final_overview=overview, teacher=href(target / 'oracle_on_original.png'),
                            skeleton_depth=href(target / 'skeleton_depth.png')))
    write_csv(out / 'trajectories.csv', rows)
    write_json(out / 'guidance_steps.json', steps)
    write_json(out / 'summary.json', dict(trajectories=rows, figures=figures, references=references))
    page = ['<!doctype html><meta charset="utf-8"><title>Skeleton 2.5D readout</title>',
            '<style>body{font:16px system-ui;margin:2rem;color:#1b2330}table{border-collapse:collapse}'
            'th,td{text-align:left;padding:.45rem;border-bottom:1px solid #ccc}.wide{overflow:auto}'
            '.wide img{width:100%;min-width:1200px}</style>', '<h1>Skeleton 2.5D readout guidance</h1>',
            '<p>Both cases use a fixed HybrIK teacher read from the unmasked original. The historical OpenPose '
            'mask error is available for baseball. The oracle mask error uses the clean HybrIK projection.</p>',
            '<p><a href="coco_sparse_mse.csv">COCO RGB</a> · <a href="coco_depth.csv">COCO depth</a> · '
            '<a href="latent_swap_depth.csv">Latent swap</a> · <a href="guidance_steps.json">Per-step diagnostics</a> · '
            '<a href="trajectories.csv">Trajectory metrics and step 50–100 changes</a></p>']
    for figure in figures:
        case = figure['case']
        page.extend((f'<h2>{escape(case)}</h2>', f'<p><a href="{escape(figure["teacher"])}">Original teacher</a> · '
                     f'<a href="{escape(figure["skeleton_depth"])}">Skeleton depth</a></p>',
                     f'<div class="wide"><img src="{figure["final_overview"]}" alt="Final image comparison"></div>',
                     '<table><tr><th>Group</th><th>Seed</th><th>Historical mask error</th><th>Oracle mask error</th>'
                     '<th>HybrIK hidden angle (°)</th><th>Source batch</th><th>GIFs</th></tr>'))
        for row in (item for item in rows if item['case'] == case):
            scores = [f'{row[key]:.4g}' if row[key] is not None else '—' for key in
                      ('final_mask_error_diag', 'oracle_final_mask_error_diag', 'hybrik_hidden_to_oracle_deg')]
            cells = (row['label'], row['seed'], *scores, row['source_batch'])
            page.append('<tr>' + ''.join(f'<td>{escape(str(value))}</td>' for value in cells) +
                        f'<td><a href="{escape(row["full_gif"])}">Full</a> · '
                        f'<a href="{escape(row["focus_gif"])}">40–60</a></td></tr>')
        page.append('</table>')
    (out / 'index.html').write_text('\n'.join(page), encoding='utf-8')
    write_json(root / 'complete.json', dict(experiment='20261203_readout_skel25d', new_trajectories=24,
                                           reused_trajectories=12, analysis='analysis/index.html'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('mode', choices=('preflight', 'finals', 'analyze'))
    parser.add_argument('--case', choices=CASES)
    args = parser.parse_args()
    root = args.batch.resolve()
    if args.mode == 'finals':
        if not args.case:
            parser.error('finals requires --case')
        evaluate_finals(root, args.case)
    else:
        (preflight if args.mode == 'preflight' else analyze)(root)
