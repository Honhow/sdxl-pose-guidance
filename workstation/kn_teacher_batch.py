"""Verify the controls, evaluate the frozen KN teachers, and summarize the trajectories."""

import argparse
from html import escape
import math
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent / 'project'
if not PROJECT.is_dir():
    PROJECT = Path(__file__).resolve().parents[1] / 'project'
sys.path[:0] = [str(PROJECT), str(PROJECT / 'runtime')]

import numpy as np
from PIL import Image, ImageDraw

from common import digest, read_json, write_csv, write_json
from kn_guidance import RECIPES
from kp25d_oracle import CASES, EVERY5, SEEDS, SIZE, bone_angles, draw_smpl
from kp25d_oracle_batch import match_protocol
from plan import LINE_SCALES, LR


SX = 'sx_pose2d_20261202_053142_ws2'
ORACLE = 'kp25d_oracle_20261203_071654_ws2'
B0 = 'B0_sdxl_baseline'
REFERENCES = {
    B0: (B0, SX, 'reference_b0'),
    'T4a_off': ('T4a_fixed_every5', SX, 'reference_t4a'),
    'D0t1_off': ('D0t1_off', SX, 'outputs'),
    'T4o_off': ('T4o_off', ORACLE, 'outputs'),
    'K25ot1': ('K25ot1', ORACLE, 'outputs'),
}
DISPLAY = (B0, 'T4a_off', 'D0t1_off', *RECIPES, 'T4o_off', 'K25ot1')
TEACHERS = ('Black-input HybrIK', 'Step-0 HybrIK + NRDF', 'Spliced kp25d', 'Fitted KN')


def groups(root, case):
    flat = case.replace('/', '_')
    return {
        **{label: (tag, root / 'references' / label / flat, batch)
           for label, (tag, batch, _) in REFERENCES.items()},
        **{label: (label, root / 'outputs/stage1' / flat, root.name) for label in RECIPES},
    }


def checked_run(folder, tag, poses):
    run = folder / 'runs' / tag
    identity = read_json(run / 'complete.json')
    final = run / 'final_composited.png'
    if digest(final) != identity['final_sha256'] or poses[tag]['final']['composite_sha256'] != identity['final_sha256']:
        raise ValueError(f'Final-image provenance mismatch: {tag}')
    for ending in ('full', 'steps040-060'):
        if not (folder / 'gifs' / f'{tag}_{ending}.gif').is_file():
            raise ValueError(f'Missing archived GIF: {tag} {ending}')
    return final, identity


def poses_by_tag(folder):
    return {row['tag']: row for row in read_json(folder / 'pose_complete.json')['results']}


def preflight(root):
    for case in CASES:
        references = groups(root, case)
        d0 = references['D0t1_off'][1]
        protocol = read_json(d0 / 'protocol.json')
        inputs = root / 'cases' / case
        study = protocol['robust_hybrik_study']
        settings = study['groups']['D0t1_off']
        recipe = RECIPES['KN_D0']
        if (settings['direct_gate'] is not None or settings['moving_spatial']
                or settings['teacher_source'] != 'input' or settings['guided_steps'] != list(EVERY5)
                or study['direct_rotation_indices'] != list(range(21))
                or protocol['direct_initial_eta'] != LR or protocol['direct_line_search_trials'] != LINE_SCALES
                or protocol['add1']['step_scale'] != recipe.scale
                or digest(inputs / 'visible_pose.json') != study['visible_pose_sha256']
                or digest(inputs / 'consensus_hybrik.json') != study['consensus_sha256']
                or digest(inputs / 'inputs/available_rgb.png') != protocol['input_sha256']):
            raise ValueError('Historical D0t1_off recipe changed')
        for label in REFERENCES:
            original, path, _ = references[label]
            prior = read_json(path / 'protocol.json')
            match_protocol(prior, protocol)
            poses = poses_by_tag(path)
            for seed in SEEDS:
                _, run = checked_run(path, f'{original}_seed{seed}', poses)
                d0_run = read_json(d0 / 'runs' / f'D0t1_off_seed{seed}/complete.json')
                if any(run[key] != d0_run[key] for key in ('initial_sha256', 'noise_sha256')):
                    raise ValueError(f'Control latent initialization differs: {label} {case} {seed}')
                steps = [] if label == B0 else list(EVERY5)
                method = 'baseline' if label == B0 else 'direct_nrdf' if label == 'D0t1_off' else 'spatial'
                if run['active_guidance_steps'] != steps or run['method'] != method:
                    raise ValueError(f'Unexpected archived recipe for {label}')
                if label == B0 and any(run['observed'][key] for key in ('spatial_updates', 'direct_updates')):
                    raise ValueError('Archived B0 was guided')
                if label in ('T4a_off', 'D0t1_off') and run['fixed_target_sha256'] != study['t4a_target_sha256'][str(seed)]:
                    raise ValueError('Archived T4a and D0 fixed targets differ')
                if label in ('T4o_off', 'K25ot1'):
                    expected_dose = RECIPES['KN_off' if label == 'T4o_off' else 'KN_k25'].protocol()['spatial_total']
                    if not math.isclose(run['sum_step_sizes'], expected_dose, abs_tol=1e-10):
                        raise ValueError(f'Archived Spatial dose differs: {label}')
                if label == 'D0t1_off':
                    old_teacher = root / 'evaluation/legacy' / case / f'seed{seed}/teacher_input.npz'
                    if digest(old_teacher) != settings['teacher_npz_sha256'][str(seed)]:
                        raise ValueError('Archived D0 teacher differs from the original trajectory')
    write_json(root / 'references_validated.json', {key: dict(batch=value[1], location=value[2])
                                                   for key, value in REFERENCES.items()})


def oracle_bundle(root, case):
    folder = root / 'evaluation/oracle' / case
    metadata = read_json(folder / 'teacher.json')
    joints = folder / 'joints.npz'
    if (metadata['mask_sha256'] != digest(root / 'cases' / case / 'inputs/mask.png')
            or metadata['target_sha256'] != digest(joints)):
        raise ValueError('Oracle geometry or registration changed')
    return metadata, joints


def evaluate_teachers(root):
    from geometry import fk, qmat
    from kn_teacher import from_kp_coordinates

    marker = root / 'stage_teacher_complete.json'
    records, hashes = [], {}
    tile, title = 330, 24
    board = Image.new('RGB', (len(TEACHERS) * tile, len(CASES) * len(SEEDS) * (tile + title)), '#17191d')
    labels = ImageDraw.Draw(board)
    for case_index, case in enumerate(CASES):
        metadata, joints = oracle_bundle(root, case)
        original = Path(metadata['source_image'])
        if digest(original) != metadata['source_sha256']:
            raise ValueError('Oracle overlay source changed')
        sx, sy = metadata['scale']
        ox, oy = metadata['offset']
        with Image.open(original) as image:
            registered = image.convert('RGB').transform(
                (SIZE, SIZE), Image.Transform.AFFINE, (1 / sx, 0, -ox / sx, 0, 1 / sy, -oy / sy),
                Image.Resampling.BICUBIC)
        with np.load(joints, allow_pickle=False) as archive:
            oracle_xyz, oracle_kp, hidden = archive['joints3d_m'], archive['kp25d'], archive['hidden']
        for seed_index, seed in enumerate(SEEDS):
            folder = root / 'targets' / case / f'seed{seed}'
            teacher = read_json(folder / 'teacher.json')
            if (digest(folder / 'joints.npz') != teacher['target_sha256']
                    or digest(folder / 'kn_pose.png') != teacher['raster_sha256']
                    or digest(folder / 'b0_readings.json') != teacher['readings_sha256']):
                raise ValueError('Incomplete or modified KN teacher')
            hashes[f'{case}/seed{seed}'] = digest(folder / 'teacher.json')
            with np.load(folder / 'joints.npz', allow_pickle=False) as archive:
                fitted = {name: archive[name] for name in archive.files}
            old_path = root / 'evaluation/legacy' / case / f'seed{seed}/teacher_input.npz'
            with np.load(old_path, allow_pickle=False) as old:
                full = np.concatenate((old['q24'][:1], old['qtarget'], old['q24'][22:]))
                legacy_xyz = fk(old['rest'], qmat(full)) + old['root']
                legacy_uv = old['uvtarget']
                legacy_depth = (legacy_xyz[:, 2] - legacy_xyz[0, 2]) * old['focal'][0] / old['root'][2]
                legacy_kp = np.column_stack((legacy_uv, legacy_depth)) / SIZE
            variants = (
                (fitted['input_joints3d_m'], fitted['input_kp25d']),
                (legacy_xyz, legacy_kp),
                (fitted['stitched_joints3d_m'], fitted['stitched_kp25d']),
                (fitted['joints3d_m'], fitted['kp25d']),
            )
            for column, (name, (xyz, points)) in enumerate(zip(TEACHERS, variants)):
                record = metrics(case, seed, name, xyz, points, oracle_xyz, oracle_kp, hidden)
                records.append(record)
                overlay = registered.copy()
                draw_smpl(ImageDraw.Draw(overlay), points[:, :2] * SIZE, hidden)
                if name == 'Fitted KN':
                    overlay.save(folder / 'kn_on_original.png')
                x, y = column * tile, (case_index * len(SEEDS) + seed_index) * (tile + title)
                board.paste(overlay.resize((tile, tile), Image.Resampling.LANCZOS), (x, y + title))
                label = f'{case.split("/")[0][4:]} s{seed} | {name} | {record["hidden_bone_deg"]:.1f} deg'
                labels.text((x + 5, y + 5), label, fill='white')
            readings = read_json(folder / 'b0_readings.json')['readings']
            for row in readings:
                if row['step'] not in (1, 5, 10):
                    continue
                points = np.asarray(row['kp25d'])
                xyz = from_kp_coordinates(points, fitted['root'], fitted['focal'], fitted['principal'])
                records.append(metrics(case, seed, f'kp25d step {row["step"]}', xyz, points,
                                       oracle_xyz, oracle_kp, hidden))
    if marker.is_file() and read_json(marker)['teacher_sha256'] != hashes:
        raise ValueError('Frozen teachers changed after the first stage')
    write_csv(root / 'teacher_check.csv', records)
    board.save(root / 'teacher_check.png')
    write_json(marker, dict(teacher_sha256=hashes, rows=len(records),
                            csv_sha256=digest(root / 'teacher_check.csv'), figure_sha256=digest(root / 'teacher_check.png')))


def metrics(case, seed, name, xyz, points, oracle_xyz, oracle_kp, hidden):
    angles = bone_angles(xyz, oracle_xyz, hidden)
    delta = points[hidden] - oracle_kp[hidden]
    return dict(case=case, seed=seed, teacher=name, hidden_bone_deg=angles['hybrik_hidden_to_oracle_deg'],
                hidden_bones=angles['hybrik_hidden_bones'], xy_px=float(np.linalg.norm(delta[:, :2], axis=-1).mean() * SIZE),
                depth_canvas=float(np.abs(delta[:, 2]).mean()))


def evaluate_finals(root, case):
    from kp25d_oracle import target_points
    from prepare_kp25d_oracle import clean_reader

    teacher, joints = oracle_bundle(root, case)
    with np.load(joints, allow_pickle=False) as archive:
        oracle_xyz, hidden = archive['joints3d_m'], archive['hidden']
    reader = clean_reader(root, case)
    sx, sy = teacher['scale']
    ox, oy = teacher['offset']
    output = root / 'outputs/stage1' / case.replace('/', '_')
    for label, (original, path, batch) in groups(root, case).items():
        for seed in SEEDS:
            final = path / 'runs' / f'{original}_seed{seed}' / 'final_composited.png'
            dest = output / 'final_hybrik' / f'{label}_seed{seed}.json'
            identity = dict(case=case, label=label, seed=seed, source_batch=batch,
                            image_sha256=digest(final), target_sha256=teacher['target_sha256'])
            if dest.is_file() and all(read_json(dest).get(key) == value for key, value in identity.items()):
                continue
            with Image.open(final) as image:
                restored = image.convert('RGB').transform(tuple(teacher['original_size']), Image.Transform.AFFINE,
                                                         (sx, 0, ox, 0, sy, oy), Image.Resampling.BICUBIC)
            _, xyz = target_points(reader(restored, teacher['bbox']))
            write_json(dest, dict(identity, **bone_angles(xyz, oracle_xyz, hidden)))


def direct_summary(output, case, label, seed):
    if label not in RECIPES or not RECIPES[label].direct:
        return []
    direct = read_json(output / 'observations' / f'{label}_seed{seed}/direct.json')
    if [row['step'] for row in direct] != list(EVERY5):
        raise ValueError('Missing Direct step')
    rows = []
    for row in direct:
        before, after = row['prior_before'], row['prior_after']
        rows.append(dict(case=case, label=label, seed=seed, step=row['step'], accepted=int(row['accepted']),
                         loss_before=before, loss_after=after, loss_drop_pct=100 * (before - after) / before if before else 0.,
                         **{f'{key}_{phase}': row[f'errors_{phase}'][key]
                            for phase in ('before', 'after') for key in ('hidden_xy_px', 'hidden_depth_canvas')}))
    return rows


def curves(path, rows):
    from collections import defaultdict
    from statistics import mean

    metrics = (('accepted', 'Accepted fraction'), ('loss_drop_pct', 'Loss drop (%)'),
               ('hidden_xy_px_after', 'Hidden XY after Direct (px)'),
               ('hidden_depth_canvas_after', 'Hidden depth after Direct (canvas units)'))
    colors = dict(KN_D0='#2855bd', KN_D0k='#bc5224', KN_Dk='#15815e')
    image = Image.new('RGB', (1050, 620), 'white')
    draw = ImageDraw.Draw(image)
    for i, (label, color) in enumerate(colors.items()):
        draw.text((45 + 145 * i, 12), label, fill=color)
    for i, (metric, title) in enumerate(metrics):
        x, y = 55 + i % 2 * 520, 67 + i // 2 * 290
        by_step = defaultdict(list)
        for row in rows:
            by_step[row['label'], row['step']].append(row[metric])
        series = {key: mean(value) for key, value in by_step.items()}
        maximum = 1 if metric == 'accepted' else max(max(series.values()), 1e-8)
        draw.text((x, y - 25), title, fill='black')
        for tick in range(5):
            position = y + 200 - 50 * tick
            draw.line((x, position, x + 435, position), fill='#e2e5ea')
            draw.text((x - 49, position - 5), f'{maximum * tick / 4:.3g}', fill='black')
        for index, step in enumerate(EVERY5):
            draw.text((x + index * 48, y + 210), str(step), fill='black')
        for label, color in colors.items():
            points = [(x + index * 48, y + 200 * (1 - series[label, step] / maximum))
                      for index, step in enumerate(EVERY5)]
            draw.line(points, fill=color, width=3)
            for px, py in points:
                draw.ellipse((px - 3, py - 3, px + 3, py + 3), fill=color)
    image.save(path)


def analyze(root):
    import csv
    from analyze_dose import final_error, load_source

    stage = read_json(root / 'stage_teacher_complete.json')
    for key, suffix in (('csv_sha256', 'csv'), ('figure_sha256', 'png')):
        if digest(root / f'teacher_check.{suffix}') != stage[key]:
            raise ValueError('Teacher check changed after the stage boundary')
    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    rows, diagnostics, figures = [], [], []
    for case in CASES:
        flat = case.replace('/', '_')
        output = root / 'outputs/stage1' / flat
        source = load_source(root / 'source_pose', case)
        with Image.open(root / 'cases' / case / 'inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        oracle, joints = oracle_bundle(root, case)
        with np.load(joints, allow_pickle=False) as archive:
            oracle_pose = [dict(x=float(x) / SIZE, y=float(y) / SIZE) for x, y in archive['openpose18_px']]
        oracle_hash = oracle['target_sha256']
        tile, heading = 300, 24
        board = Image.new('RGB', (tile * len(DISPLAY), len(SEEDS) * (tile + heading)), 'white')
        draw = ImageDraw.Draw(board)
        paths = groups(root, case)
        for column, label in enumerate(DISPLAY):
            original, folder, batch = paths[label]
            poses = poses_by_tag(folder)
            for line, seed in enumerate(SEEDS):
                tag = f'{original}_seed{seed}'
                final, identity = checked_run(folder, tag, poses)
                measured = read_json(output / 'final_hybrik' / f'{label}_seed{seed}.json')
                if (measured['image_sha256'], measured['target_sha256']) != (identity['final_sha256'], oracle_hash):
                    raise ValueError('Final HybrIK evaluation provenance mismatch')
                if label in RECIPES:
                    teacher = root / 'targets' / case / f'seed{seed}/teacher.json'
                    if (digest(teacher) != stage['teacher_sha256'][f'{case}/seed{seed}']
                            or identity['fixed_target_sha256'] != read_json(teacher)['target_sha256']
                            or identity['active_guidance_steps'] != list(EVERY5)
                            or not math.isclose(identity['sum_step_sizes'], RECIPES[label].protocol()['spatial_total'],
                                                abs_tol=1e-10)):
                        raise ValueError('New run differs from the frozen teacher or recipe')
                    diagnostics.extend(direct_summary(output, case, label, seed))
                final_pose = poses[tag]['final']['selected_body_keypoints']
                error, matched, wanted = final_error(source, final_pose, mask)
                oracle_error, _, _ = final_error(oracle_pose, final_pose, mask)
                rows.append(dict(case=case, label=label, seed=seed, source_batch=batch,
                                 final_mask_error_diag=error, matched_joints=matched, source_joints=wanted,
                                 oracle_final_mask_error_diag=oracle_error,
                                 hidden_bone_deg=measured['hybrik_hidden_to_oracle_deg'],
                                 hidden_bones=measured['hybrik_hidden_bones'],
                                 full_gif=Path(os.path.relpath(folder / 'gifs' / f'{tag}_full.gif', out)).as_posix(),
                                 focus_gif=Path(os.path.relpath(folder / 'gifs' / f'{tag}_steps040-060.gif', out)).as_posix()))
                x, y = column * tile, line * (tile + heading)
                with Image.open(final) as image:
                    board.paste(image.convert('RGB').resize((tile, tile), Image.Resampling.LANCZOS), (x, y + heading))
                draw.text((x + 8, y + 6), f'{label}  seed {seed}', fill='black')
        overview, graph = f'{flat}_final.png', f'{flat}_direct.png'
        board.save(out / overview)
        curves(out / graph, [row for row in diagnostics if row['case'] == case])
        figures.append((case, overview, graph))
    write_csv(out / 'trajectories.csv', rows)
    write_csv(out / 'direct_steps.csv', diagnostics)
    write_json(out / 'summary.json', dict(trajectories=rows, figures=figures,
                                           references=read_json(root / 'references_validated.json')))
    with (root / 'teacher_check.csv').open(encoding='utf-8', newline='') as stream:
        teacher_rows = list(csv.DictReader(stream))
    report(out, teacher_rows, rows, figures)
    write_json(root / 'complete.json', dict(experiment='20261203_kn_teacher', new_trajectories=20,
                                           reused_trajectories=20, analysis='analysis/index.html'))


def report(out, teachers, rows, figures):
    def cells(values):
        return '<tr>' + ''.join(f'<td>{escape(str(value))}</td>' for value in values) + '</tr>'

    def number(value):
        return '—' if value is None else f'{float(value):.4g}'

    page = ['<!doctype html><meta charset="utf-8"><title>KN teacher experiment</title>',
            '<style>body{font:16px system-ui;margin:2rem;color:#1b2330}img{max-width:100%;height:auto}'
            'table{border-collapse:collapse}th,td{text-align:left;padding:.4rem;border-bottom:1px solid #ccc}'
            '.wide{overflow:auto}.wide img{max-width:none;min-width:1200px;width:100%}</style>',
            '<h1>KN teacher experiment</h1><h2>Teacher check</h2>',
            '<p>Angles use camera-space bones whose child joint falls inside the mask on the original-image oracle.'
            ' The raw kp25d readings use the black-input HybrIK camera for unprojection.</p>',
            '<a href="../teacher_check.png"><img src="../teacher_check.png" alt="Teacher skeleton overlays"></a>',
            '<p><a href="../teacher_check.csv">Teacher check CSV</a></p>',
            '<table><tr><th>Case</th><th>Seed</th><th>Teacher</th><th>Hidden bone (°)</th>'
            '<th>XY (px)</th><th>Depth (canvas)</th></tr>']
    for row in teachers:
        page.append(cells([row['case'], row['seed'], row['teacher'],
                           *(number(row[key]) for key in ('hidden_bone_deg', 'xy_px', 'depth_canvas'))]))
    page.append('</table><h2>Final images and Direct diagnostics</h2>'
                '<p>The Direct plots average both seeds per case. Loss drop uses each group’s own objective. '
                'XY and depth use the same kp25d readout for all three Direct groups.</p>')
    for case, overview, graph in figures:
        page.extend((f'<h3>{escape(case)}</h3>',
                     f'<div class="wide"><a href="{overview}"><img src="{overview}" alt="Final image comparison"></a></div>',
                     f'<img src="{graph}" alt="Direct acceptance, loss drop and joint distance by step">',
                     '<table><tr><th>Group</th><th>Seed</th><th>Historical mask error</th><th>Oracle mask error</th>'
                     '<th>Hidden bone (°)</th><th>Source batch</th><th>GIFs</th></tr>'))
        for row in (item for item in rows if item['case'] == case):
            values = [row['label'], row['seed'], *(number(row[key]) for key in
                      ('final_mask_error_diag', 'oracle_final_mask_error_diag', 'hidden_bone_deg')), row['source_batch']]
            page.append(cells(values)[:-5] + f'<td><a href="{escape(row["full_gif"])}">Full</a> · '
                        f'<a href="{escape(row["focus_gif"])}">40–60</a></td></tr>')
        page.append('</table>')
    page.append('<p><a href="trajectories.csv">Trajectory CSV</a> · <a href="direct_steps.csv">Direct step CSV</a></p>')
    (out / 'index.html').write_text('\n'.join(page), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('mode', choices=('preflight', 'teacher-check', 'finals', 'analyze'))
    parser.add_argument('--case', choices=CASES)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.mode == 'finals':
        if args.case is None:
            parser.error('--case is required for finals')
        evaluate_finals(root, args.case)
    else:
        {'preflight': preflight, 'teacher-check': evaluate_teachers, 'analyze': analyze}[args.mode](root)
