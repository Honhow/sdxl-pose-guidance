"""Verify archived controls and assemble the oracle batch analysis."""

import argparse
from html import escape
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent / 'project'
if not PROJECT.is_dir():
    PROJECT = Path(__file__).resolve().parents[1] / 'project'
sys.path[:0] = [str(PROJECT), str(PROJECT / 'runtime')]

from common import digest, read_json, write_csv, write_json
from kp25d_oracle import CASES, EVERY5, FIGURE_STEPS, RECIPES, RG_STEPS, SEEDS
from run_case_kp25d_oracle import MATCHED

B0 = 'B0_sdxl_baseline'
CONTROL_GROUPS = {
    B0: (B0, 'readout_pose2d_20261129_063949_ws2'),
    'T4a_off': ('T4a_fixed_every5', 'readout_pose2d_20261129_063949_ws2'),
    'T4a_P2f': ('T4a_P2f', 'readout_pose2d_20261129_063949_ws2'),
    'T4at1_off': ('T4at1_off', 'sx_pose2d_20261202_053142_ws2'),
    'O1': ('O1_t4a_official', 'official_rg_20261123_030107_ws2'),
}
DISPLAY_ORDER = (B0, 'T4a_off', 'T4a_P2f', 'T4at1_off',
                 'T4o_off', 'K25o', 'K25ot1', 'T4oRG_off', 'K25oRG', 'O1')


def folder(root, group, case):
    return root / 'references' / group / case.replace('/', '_')


def references(root, case):
    included = read_json(root / 'references_validated.json')['groups']
    return {group: (CONTROL_GROUPS[group][0], folder(root, group, case), CONTROL_GROUPS[group][1])
            for group in included}


def match_protocol(current, archived):
    for key in MATCHED:
        if current[key] != archived[key]:
            raise ValueError(f'Protocol mismatch in {key}')
    for key in ('repo', 'revision', 'files'):
        if current['model'][key] != archived['model'][key]:
            raise ValueError(f'Model mismatch in {key}')


def control_records(root, group, case):
    label = CONTROL_GROUPS[group][0]
    archive = folder(root, group, case)
    protocol = read_json(archive / 'protocol.json')
    records = {}
    poses = read_json(archive / 'pose_complete.json')['results']
    for seed in SEEDS:
        tag = f'{label}_seed{seed}'
        run = archive / 'runs' / tag
        record = read_json(run / 'complete.json')
        image = run / 'final_composited.png'
        if digest(image) != record['final_sha256']:
            raise ValueError(f'Reference final image changed: {tag}')
        pose, = (row for row in poses if row['tag'] == tag)
        if pose['final']['composite_sha256'] != record['final_sha256']:
            raise ValueError(f'Reference OpenPose image differs: {tag}')
        for suffix in ('full', 'steps040-060'):
            if not (archive / 'gifs' / f'{tag}_{suffix}.gif').is_file():
                raise ValueError(f'Missing archived GIF: {tag} {suffix}')
        records[seed] = record
    return protocol, records


def preflight(root):
    groups = list(CONTROL_GROUPS)
    o1_errors = {}
    for case in CASES:
        official, t4_runs = control_records(root, 'T4a_off', case)
        for group in groups:
            try:
                protocol, records = control_records(root, group, case)
                match_protocol(protocol, official)
                steps = [] if group == B0 else list(RG_STEPS if group == 'O1' else EVERY5)
                method = 'baseline' if group == B0 else 'spatial'
                for seed, row in records.items():
                    if (row['method'] != method or row['active_guidance_steps'] != steps or
                            any(row[key] != t4_runs[seed][key] for key in ('initial_sha256', 'noise_sha256'))):
                        raise ValueError('Method, schedule or latent initialization differs')
                    if group == B0:
                        if any(row['observed'][key] != 0 for key in ('spatial_updates', 'direct_updates')):
                            raise ValueError('B0 must be unguided')
                    elif row['fixed_target_sha256'] != t4_runs[seed]['fixed_target_sha256']:
                        raise ValueError(f'Fixed target differs for seed {seed}')
                if group == 'O1':
                    study = protocol['official_rg_study']
                    settings = study['groups'][CONTROL_GROUPS[group][0]]
                    if (settings['schedule'], settings['recurrence'], settings['depth_weight'], settings['pose_weight'],
                            study['adamw']) != ('official_adamw', 1, 0., 1, dict(lr=.02, weight_decay=0., fresh_each_step=True)):
                        raise ValueError('Archived O1 optimizer settings differ')
                if group == 'T4at1_off' and not .999 < protocol['add1']['sum_step_sizes'] < 1.001:
                    raise ValueError('Archived T4at1_off dose differs')
            except (OSError, ValueError, KeyError) as error:
                if group != 'O1':
                    raise
                o1_errors[case] = str(error)
    if o1_errors:
        groups.remove('O1')
    write_json(root / 'references_validated.json', dict(groups=groups, o1_incompatibilities=o1_errors,
                                                       source_batches={g: CONTROL_GROUPS[g][1] for g in groups}))
    print('Archived controls verified:', ', '.join(groups), flush=True)


def heatmap_figure(out, output, target, case):
    import numpy as np
    from PIL import Image, ImageDraw
    from evaluate_kp25d import overlay_heatmaps

    labels = [label for label, recipe in RECIPES.items() if recipe.head == 'kp25d_v2']
    with np.load(target / 'joints.npz', allow_pickle=False) as pack:
        hidden = pack['hidden']
    panel, header = 330, 25
    board = Image.new('RGB', (3 * panel, len(labels) * len(SEEDS) * (panel + header)), '#17191d')
    draw = ImageDraw.Draw(board)
    for row, (label, seed) in enumerate((label, seed) for label in labels for seed in SEEDS):
        tag = f'{label}_seed{seed}'
        for column, step in enumerate(FIGURE_STEPS):
            preview = output / 'frames' / tag / f'composite_{step - 1:03d}.png'
            obs = output / 'observations' / tag
            with np.load(obs / f'heatmaps_{step:03d}.npz', allow_pickle=False) as pack, Image.open(preview) as rgb:
                overlay = overlay_heatmaps(rgb, pack['probability'], hidden)
            diagnostics = read_json(obs / f'step_{step - 1:03d}.json')
            x, y = column * panel, row * (panel + header)
            board.paste(overlay.resize((panel, panel), Image.Resampling.LANCZOS), (x, y + header))
            draw.text((x+8, y+7), f'{tag} | Step {step} | {diagnostics["hidden_mean_xy_error_px"]:.1f} px',
                      fill='white')
    name = case.split('/')[0] + '_case_hidden_heatmaps.png'
    board.save(out / name)
    return name


def analyze(root):
    import math
    import os
    import numpy as np
    from PIL import Image, ImageDraw
    from analyze_dose import final_error, load_source

    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    rows, figures, steps = [], [], []
    for case in CASES:
        flat = case.replace('/', '_')
        output = root / 'outputs/stage1' / flat
        protocol = read_json(output / 'protocol.json')
        match_protocol(protocol, read_json(folder(root, 'T4a_off', case) / 'protocol.json'))
        targets = root / 'targets' / case
        teacher = read_json(targets / 'teacher.json')
        groups = references(root, case)
        groups.update({label: (label, output, root.name) for label in RECIPES})
        labels = [label for label in DISPLAY_ORDER if label in groups]
        source = load_source(root / 'source_pose', case)
        with np.load(targets / 'joints.npz', allow_pickle=False) as pack:
            oracle_pose = [dict(x=float(x) / 1024, y=float(y) / 1024) for x, y in pack['openpose18_px']]
        with Image.open(root / 'cases' / case / 'inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        tile, heading = 300, 24
        board = Image.new('RGB', (tile * len(labels), len(SEEDS) * (tile + heading)), 'white')
        draw = ImageDraw.Draw(board)

        def href(path):
            return Path(os.path.relpath(path, out)).as_posix()

        for column, label in enumerate(labels):
            archive_label, archive, batch = groups[label]
            poses = {row['tag']: row for row in read_json(archive / 'pose_complete.json')['results']}
            for row, seed in enumerate(SEEDS):
                tag = f'{archive_label}_seed{seed}'
                run = archive / 'runs' / tag
                final = run / 'final_composited.png'
                identity = read_json(run / 'complete.json')
                observed = read_json(output / 'final_hybrik' / f'{label}_seed{seed}.json')
                if (observed['target_sha256'] != teacher['target_sha256'] or
                        observed['image_sha256'] != identity['final_sha256'] or
                        digest(final) != identity['final_sha256'] or
                        poses[tag]['final']['composite_sha256'] != identity['final_sha256']):
                    raise ValueError(f'Evaluation provenance mismatch: {case} {tag}')
                if label in RECIPES:
                    rule = RECIPES[label]
                    if (identity['active_guidance_steps'] != list(rule.steps) or
                            not math.isclose(identity['sum_step_sizes'], rule.protocol()['nominal_total'], abs_tol=1e-10) or
                            identity['fixed_target_sha256'] != teacher['target_sha256']):
                        raise ValueError(f'Oracle trajectory recipe changed: {case} {tag}')
                    obs = output / 'observations' / tag
                    for index in range(100):
                        snapshot = read_json(obs / f'step_{index:03d}.json')
                        if rule.head == 'kp25d_v2':
                            steps.append(dict(case=case, label=label, seed=seed, **snapshot))
                error, matched, wanted = final_error(source, poses[tag]['final']['selected_body_keypoints'], mask)
                oracle_error, oracle_matched, oracle_wanted = final_error(
                    oracle_pose, poses[tag]['final']['selected_body_keypoints'], mask)
                rows.append(dict(case=case, label=label, seed=seed, source_batch=batch,
                                 final_mask_error_diag=error, matched_joints=matched, source_joints=wanted,
                                 oracle_final_mask_error_diag=oracle_error,
                                 oracle_matched_joints=oracle_matched, oracle_source_joints=oracle_wanted,
                                 **{key: observed[key] for key in ('hybrik_to_oracle_deg',
                                                                  'hybrik_hidden_to_oracle_deg', 'hybrik_hidden_bones')},
                                 full_gif=href(archive / 'gifs' / f'{tag}_full.gif'),
                                 focus_gif=href(archive / 'gifs' / f'{tag}_steps040-060.gif')))
                x, y = column * tile, row * (tile + heading)
                with Image.open(final) as image:
                    board.paste(image.convert('RGB').resize((tile, tile), Image.Resampling.LANCZOS), (x, y + heading))
                draw.text((x+8, y+6), f'{label}  seed {seed}', fill='black')
        overview = flat + '_final.png'
        board.save(out / overview)
        figures.append((case, overview, heatmap_figure(out, output, targets, case),
                        href(targets / 'oracle_on_original.png')))
    write_csv(out / 'trajectories.csv', rows)
    write_json(out / 'kp25d_steps.json', steps)
    write_json(out / 'summary.json', dict(trajectories=rows, figures=figures,
                                          references=read_json(root / 'references_validated.json')))
    page = ['<!doctype html><meta charset="utf-8"><title>kp25d v2 oracle guidance</title>',
            '<style>body{font:16px system-ui;margin:2rem;color:#1b2330}img{max-width:100%;height:auto}'
            'table{border-collapse:collapse}th,td{text-align:left;padding:.45rem;border-bottom:1px solid #ccc}'
            '.wide{overflow:auto}.wide img{max-width:none;width:100%;min-width:1200px}</style>',
            '<h1>kp25d v2 guidance with a clean HybrIK oracle</h1>',
            '<p>The historical OpenPose mask error is available for baseball. '
            'The oracle mask error compares final OpenPose joints with the clean HybrIK projection for both cases. '
            'HybrIK angles compare camera-space bone directions with the fixed oracle. '
            'A hidden bone has its child joint inside the oracle mask.</p>']
    for case, overview, heatmaps, teacher_link in figures:
        page.extend((f'<h2>{escape(case)}</h2>', f'<p><a href="{escape(teacher_link)}">Oracle over the original image</a></p>',
                     f'<div class="wide"><a href="{overview}"><img src="{overview}" alt="Final image comparison"></a></div>',
                     f'<details><summary>Hidden joint heatmaps at steps 5, 30 and 50</summary><img src="{heatmaps}" '
                     'alt="Hidden kp25d joint heatmaps over generated previews"></details>'))
        page.append('<table><tr><th>Group</th><th>Seed</th><th>Historical mask error</th>'
                    '<th>Oracle mask error</th><th>HybrIK all (°)</th>'
                    '<th>HybrIK hidden (°)</th><th>Source batch</th><th>GIFs</th></tr>')
        for row in (row for row in rows if row['case'] == case):
            values = [row['label'], row['seed'], *(f'{row[key]:.4g}' if row[key] is not None else '—' for key in
                       ('final_mask_error_diag', 'oracle_final_mask_error_diag',
                        'hybrik_to_oracle_deg', 'hybrik_hidden_to_oracle_deg')), row['source_batch']]
            page.append('<tr>' + ''.join(f'<td>{escape(str(value))}</td>' for value in values) +
                        f'<td><a href="{escape(row["full_gif"])}">Full</a> · '
                        f'<a href="{escape(row["focus_gif"])}">40–60</a></td></tr>')
        page.append('</table>')
    omitted = read_json(root / 'references_validated.json')['o1_incompatibilities']
    if omitted:
        explanation = '; '.join(f'{case} ({reason})' for case, reason in omitted.items())
        page.append(f'<p>O1 was omitted after the reference check for {escape(explanation)}.</p>')
    (out / 'index.html').write_text('\n'.join(page), encoding='utf-8')
    write_json(root / 'complete.json', dict(experiment='20261203_kp25d_oracle', new_trajectories=20,
                                           reused_trajectories=len(rows)-20, analysis='analysis/index.html'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('mode', choices=('preflight', 'analyze'))
    args = parser.parse_args()
    (preflight if args.mode == 'preflight' else analyze)(args.root.resolve())
