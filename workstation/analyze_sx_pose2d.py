"""Export an independently readable analysis page for each add1 phase."""
from html import escape

from PIL import Image, ImageDraw

import analyze_dose as dose
from analyze_hidden_nrdf import mean
from analyze_t4 import npz, uv_points
import d0_pose2d as d0
from run_case_sx_pose2d import BASE_DOSE
from sx_pose2d import CASES, D0_SOURCE, HIDDEN_SOURCE, PHASES, RECIPES, SEEDS, hidden_reference, output, stage_for
from t4_geometry import direction_errors


TITLES = dict(t4a='T4a Spatial', d0='Idea 3 · D0', sx='SMPLify-X · SX grid', idea2='Idea 2 · moving teachers')
REFERENCES = dict(
    t4a=(d0.B0, 'T4a_off', 'T4a_P2b', 'T4a_P2f'),
    d0=(d0.B0, *d0.D0_GROUPS),
    sx=(d0.B0, 'T4a_P2f', 'D0_P2f'),
    idea2=(d0.B0, 'P2', 'S2'))
SX_GRID = (
    ('Every 5', 'SX_P2f', 'SXt1_P2f', 'SX_P2f', 'SX10_P2f', 'SXf_P2f'),
    ('Every 2', 'SXe2_P2f', 'SXe2t1_P2f', 'SXe2full_P2f', None, None),
    ('Every step', 'SXe1_P2f', 'SXe1t1_P2f', 'SXe1full_P2f', None, None),
)
COLORS = ('#2166ac', '#b3541e', '#278058', '#79549b', '#a16e08')


def origins(root, phase, case):
    refs = {d0.B0: (d0.B0, root / 'reference_b0' / d0.flat(case), d0.SOURCE)}
    for label in REFERENCES[phase][1:]:
        if label.startswith('T4a_'):
            head = label.split('_')[1]
            refs[label] = (d0.T4A if head == 'off' else label, d0.archive(root, case, head), d0.SOURCE)
        elif label.startswith('D0_'):
            refs[label] = (label, d0.output(root / 'reference_d0', case, label.split('_')[1]), D0_SOURCE)
        else:
            refs[label] = (label, hidden_reference(root / 'reference_hidden_nrdf', case), HIDDEN_SOURCE)
    refs.update({label: (label, output(root, case, label), root.name) for label in PHASES[phase]})
    return refs


def paste_tile(board, path, x, y, tile):
    with Image.open(path) as image:
        board.paste(image.convert('RGB').resize((tile, tile), Image.Resampling.LANCZOS), (x, y))


def final_grid(out, case, images, labels, suffix='final'):
    tile, header = 300, 24
    board = Image.new('RGB', (tile * len(labels), len(SEEDS) * (tile + header)), 'white')
    draw = ImageDraw.Draw(board)
    for column, label in enumerate(labels):
        for row, seed in enumerate(SEEDS):
            x, y = tile * column, (tile + header) * row
            draw.text((x+8, y+5), f'{label}  seed {seed}', fill='black')
            paste_tile(board, images[label, seed], x, y+header, tile)
    name = f'{case.split("/")[0]}_{suffix}.png'
    board.save(out / name)
    return name


def sx_grid(out, case, images):
    tile, gap, left = 204, 10, 106
    top, cell_header = 28, 28
    columns = ('Total 0.586', 'Total 1.0', 'Full 1/s', 'Strong weights', 'Fixed Direct target')
    width = 2*tile + gap
    board = Image.new('RGB', (left + len(columns)*width, top + len(SX_GRID)*(tile+cell_header)), 'white')
    draw = ImageDraw.Draw(board)
    for column, heading in enumerate(columns):
        draw.text((left+column*width+6, 8), heading, fill='black')
    for row, (frequency, *labels) in enumerate(SX_GRID):
        y = top + row*(tile+cell_header)
        draw.text((6, y+7), frequency, fill='black')
        for column, label in enumerate(labels):
            if label is None:
                continue
            x = left + column*width
            identity = f'{label} · same run' if row == 0 and column == 2 else label
            draw.text((x+6, y+4), identity.replace('·', '|'), fill='black')
            for index, seed in enumerate(SEEDS):
                position = x + index*tile
                draw.text((position+6, y+16), f'Seed {seed}', fill='black')
                paste_tile(board, images[label, seed], position, y+cell_header, tile)
    name = f'{case.split("/")[0]}_final.png'
    board.save(out / name)
    return name


def frequency_title(interval):
    return 'Every step' if interval == 1 else f'Every {interval} steps'


def fallback_chart(path, title, columns, fields, limits):
    # The offline workstation only requires Pillow for readout analysis.
    width, height = 550, 234
    image = Image.new('RGB', (width*len(columns), 30+height*len(fields)), 'white')
    draw = ImageDraw.Draw(image)
    draw.text((10, 8), title, fill='#17283a')
    for column, (heading, panels) in enumerate(columns):
        x0 = column*width + 54
        x1 = x0+width-68
        draw.text((x0, 29), heading, fill='#17283a')
        for row, (field, traces, bounds) in enumerate(zip(fields, panels, limits)):
            top = 56+row*height
            y0, y1 = top+40, top+180
            values = [value for trace in traces for _, value in trace['points'] if value is not None]
            low, high = bounds or (min(values, default=0.), max(values, default=1.))
            if high == low:
                high = low+1.
            draw.text((x0, top), field, fill='#17283a')
            for tick in range(5):
                y = y1-(y1-y0)*tick/4
                draw.line((x0, y, x1, y), fill='#e0e6ea')
                draw.text((x0-48, y-4), f'{low+(high-low)*tick/4:.3g}', fill='#394c60')
            for step in (1, 10, 20, 30, 40, 50):
                x = x0+(x1-x0)*(step-1)/49
                draw.text((x-6, y1+4), str(step), fill='#394c60')
            for index, trace in enumerate(traces):
                colour = trace['colour']
                if trace['label'] and row == 0:
                    legend_x = x0+110*(index//2 if trace['seeded'] else index)
                    draw.text((legend_x, top+17), trace['label'], fill=colour)
                previous = None
                for step, value in trace['points']:
                    if value is None:
                        previous = None
                        continue
                    point = (x0+(x1-x0)*(step-1)/49, y1-(y1-y0)*(value-low)/(high-low))
                    if previous is not None and not trace['alternate']:
                        draw.line((*previous, *point), fill=colour, width=2)
                    draw.ellipse((point[0]-2, point[1]-2, point[0]+2, point[1]+2),
                                 fill='white' if trace['alternate'] else colour, outline=colour)
                    previous = point
            if row == len(fields)-1:
                draw.text(((x1+x0)//2-38, y1+20), 'Sampling step', fill='#17283a')
    image.save(path)


def chart(path, title, columns, fields, limits):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        fallback_chart(path, title, columns, fields, limits)
        return
    figure, axes = plt.subplots(len(fields), len(columns), figsize=(5*len(columns), 8),
                               sharex=True, squeeze=False)
    for column, (heading, panels) in enumerate(columns):
        axes[0, column].set_title(heading)
        for axis, field, traces, bounds in zip(axes[:, column], fields, panels, limits):
            for trace in traces:
                axis.plot([step for step, _ in trace['points']],
                          [value if value is not None else float('nan') for _, value in trace['points']],
                          '--' if trace['alternate'] else '-', color=trace['colour'],
                          linewidth=1.1, label=trace['label'] or None)
            if bounds:
                axis.set_ylim(*bounds)
                axis.axhline(0, color='#606060', linewidth=.7)
            axis.set_ylabel(field)
            axis.grid(alpha=.22)
        axes[0, column].legend(fontsize=7, ncol=2, loc='upper left')
        axes[-1, column].set(xlabel='Sampling step', xlim=(1, 50))
    figure.suptitle(title)
    figure.tight_layout()
    figure.savefig(path, dpi=145)
    plt.close(figure)


def plot_guidance(out, case, phase, rows):
    fields = ('gradient_cosine', 'spatial_loss', 'direct_loss')
    columns = []
    for interval in ((5, 2, 1) if phase == 'sx' else (5,)):
        panels = [[] for _ in fields]
        groups = [label for label in PHASES[phase] if RECIPES[label].interval == interval and RECIPES[label].direct_target]
        for label, colour in zip(groups, COLORS):
            for index, seed in enumerate(SEEDS):
                trace = [row for row in rows if (row['label'], row['seed']) == (label, seed)]
                for panel, field in zip(panels, fields):
                    panel.append(dict(label=label if index == 0 else '', alternate=bool(index),
                                      seeded=True, colour=colour, points=[(row['step'], row[field]) for row in trace]))
        columns.append((frequency_title(interval), panels))
    name = f'{case.split("/")[0]}_guidance.png'
    chart(out/name, f'{case} | pre-update | solid seed 100, dashed or open seed 101', columns,
          ('Spatial-Direct cosine', 'Spatial loss', 'Direct tracking loss'), ((-1.05, 1.05), None, None))
    return name


def plot_schedule(out):
    columns = []
    for interval in (5, 2, 1):
        panels = [[], [], []]
        groups = [label for label in PHASES['sx'] if RECIPES[label].interval == interval]
        for label, colour in zip(groups, COLORS):
            recipe = RECIPES[label]
            sizes = [recipe.scale / step for step in recipe.steps]
            weights = list(recipe.direct_weights.values())
            products = [size*weight for size, weight in zip(sizes, weights)]
            for panel, values in zip(panels, (sizes, weights, products)):
                panel.append(dict(label=label, colour=colour, alternate=False, seeded=False,
                                  points=list(zip(recipe.steps, values))))
        columns.append((frequency_title(interval), panels))
    name = 'guidance_schedule.png'
    chart(out/name, 'SX nominal schedules', columns, ('Step size', 'Direct weight', 'Step size x Direct weight'),
          (None, None, None))
    return name


def load_old(root, phase):
    paths = [root / 'reference_d0/analysis/d0_pose2d_summary.json']
    if phase == 'idea2':
        paths.append(root / 'reference_hidden_nrdf/analysis/hidden_nrdf_summary.json')
    # The hidden_nrdf summary also contains its own B0/T4a. Use only its P2/S2 here.
    rows = d0.read_json(paths[0])['trajectories']
    if len(paths) == 2:
        rows += [row for row in d0.read_json(paths[1])['trajectories'] if row['label'] in ('P2', 'S2')]
    return {(row['case'], row['label'], row['seed']): row for row in rows}


def new_metrics(root, case, label, seed, folder, measured, base_error):
    observer = folder / 'observations' / f'{label}_seed{seed}'
    official = d0.archive(root, case, 'off')
    teacher = d0.read_json(official / f'seed{seed}/target_input.json')
    goal, bones = teacher['points_px'], teacher['masked_bones']
    history = npz(observer / 'hybrik_targets.npz')
    final = npz(observer / 'final_hybrik.npz')
    recipe = RECIPES[label]
    row = dict(measured, source_batch=root.name, sum_step_sizes=recipe.protocol()['sum_step_sizes'],
               hybrik_to_fixed_target_deg=mean(
                   direction_errors(uv_points(points), goal, bones)['mean_deg'] for points in history['uv0']),
               hybrik_final_to_fixed_target_deg=direction_errors(final['openpose0'], goal, bones)['mean_deg'])
    error = row['final_mask_error_diag']
    row['final_mask_error_diag_minus_b0'] = error - base_error if error is not None and base_error is not None else None
    traces = []
    accepted = []
    for step in recipe.steps:
        log = d0.read_json(observer / f'step_{step-1:03d}.json')
        if recipe.direct_target:
            values = {key: value for key, value in log['parallel_guidance'].items() if key != 'teacher'}
        else:
            values = dict(step_size=log['spatial_step_size'], spatial_loss=log['spatial_before'])
            if 'direct' in log:
                direct = log['direct']
                accepted.append(direct['accepted'])
                values.update(direct_loss=direct['prior_before'], direct_loss_state='after_spatial',
                              direct_accepted=direct['accepted'], line_search_trials=len(direct['trials']))
        traces.append(dict(case=case, label=label, seed=seed, step=step, **values))
    row['mean_gradient_cosine'] = mean(trace.get('gradient_cosine') for trace in traces)
    row['direct_acceptance_rate'] = mean(accepted)
    return row, traces


PAGE_CSS = ('body{font:16px system-ui;margin:2rem;color:#17283a} table{border-collapse:collapse}'
            'th,td{padding:.32rem .8rem;text-align:left;border-bottom:1px solid #d5dce4}'
            'figure{margin:1rem 0 2rem} img{max-width:100%;height:auto} .wide{overflow:auto}'
            '.wide img{max-width:none;display:block;width:min(100%,1650px);min-width:1000px}')


def write_page(path, title, body):
    path.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title>'
                    f'<style>{PAGE_CSS}</style><main><h1>{escape(title)}</h1>{body}</main></html>\n', encoding='utf-8')


def report(out, phase, group_sources, pictures, groups):
    def metric(row, field):
        value = row.get(field)
        return f'{value:.4f}' if value is not None else '—'

    rows = ''.join(f'<tr><th>{escape(group["label"])}</th><td>{escape(group_sources[group["label"]])}</td>'
                   f'<td>{metric(group, "sum_step_sizes_mean")}</td>'
                   f'<td>{metric(group, "final_mask_error_diag_mean")}</td>'
                   f'<td>{metric(group, "final_mask_error_diag_minus_b0_mean")}</td>'
                   f'<td>{metric(group, "direct_acceptance_rate_mean")}</td>'
                   f'<td>{metric(group, "mean_gradient_cosine_mean")}</td></tr>' for group in groups)
    tables = ('<table><thead><tr><th>Group</th><th>Source batch</th><th>Spatial or joint step sum</th>'
              '<th>Final mask error</th><th>Δ vs B0</th>'
              f'<th>Direct acceptance</th><th>Mean gradient cosine</th></tr></thead><tbody>{rows}</tbody></table>')
    images = ''.join(f'<figure class="wide"><figcaption>{escape(label)}</figcaption>'
                     f'<img src="{escape(name)}" alt="{escape(label)}"></figure>' for name, label in pictures)
    note = {'sx': 'SX Direct tracks the mask-derived input rotations. D0 tracks all 21.',
            'd0': 'D0 and D0t1 use all 21 rotations and retain the original Direct line search.',
            'idea2': 'Idea 2 Direct tracks the mask-derived input rotations, with the r2 stitched teacher.',
            't4a': 'T4a and T4at1 share the archived step-zero teacher raster.'}[phase]
    write_page(out / 'index.html', TITLES[phase], images + f'<p>{note}</p>' + tables +
               '<p><a href="trajectories.csv">Trajectories</a> · <a href="steps.csv">Guided steps</a> · '
               '<a href="summary.json">Summary</a></p>')


def analyze(root, phase):
    out = root / 'analysis' / phase
    out.mkdir(parents=True, exist_ok=True)
    old = load_old(root, phase)
    trajectories, steps, pictures = [], [], []
    group_sources = {}
    for case in CASES:
        fixed_uv = npz(d0.archive(root, case, 'off') / 'seed100/teacher_input.npz')['uv0']
        images, case_steps = {}, []
        sources = origins(root, phase, case)
        for label, (run_label, folder, source) in sources.items():
            group_sources[label] = source
            is_new = label in RECIPES
            if is_new:
                measured, _ = dose.analyze_case(folder, root / 'source_pose', stage_for(case, label), uv_reference=fixed_uv)
                by_seed = {row['seed']: row for row in measured if row['label'] == label}
            for seed in SEEDS:
                run = folder / 'runs' / f'{run_label}_seed{seed}'
                image = run / 'final_composited.png'
                if d0.digest(image) != d0.read_json(run / 'complete.json')['final_sha256']:
                    raise ValueError(f'Final image hash mismatch: {image}')
                images[label, seed] = image
                if is_new:
                    row, trace = new_metrics(root, case, label, seed, folder, by_seed[seed],
                                             old[case, d0.B0, seed]['final_mask_error_diag'])
                    case_steps.extend(trace)
                else:
                    row = dict(old[case, label, seed], source_batch=source,
                               sum_step_sizes=0. if label == d0.B0 else BASE_DOSE)
                    error, base_error = row['final_mask_error_diag'], old[case, d0.B0, seed]['final_mask_error_diag']
                    row['final_mask_error_diag_minus_b0'] = (
                        error - base_error if error is not None and base_error is not None else None)
                trajectories.append(row)
        if phase == 'sx':
            pictures.append((final_grid(out, case, images, REFERENCES[phase], 'references'), case+' · references'))
            pictures.append((sx_grid(out, case, images), case+' · frequency × total step size'))
        else:
            pictures.append((final_grid(out, case, images, tuple(sources)), case+' · final images'))
        if phase in ('sx', 'idea2'):
            pictures.append((plot_guidance(out, case, phase, case_steps), case+' · joint guidance'))
        steps.extend(case_steps)
    if phase == 'sx':
        pictures.append((plot_schedule(out), 'Nominal step size and Direct weight by sampling step'))
    by_label = {row['label']: row for row in dose.summarize(trajectories)}
    groups = []
    for label, source in group_sources.items():
        group = dict(by_label[label], source_batch=source)
        group_rows = [row for row in trajectories if row['label'] == label]
        for field in ('hybrik_to_fixed_target_deg', 'hybrik_final_to_fixed_target_deg', 'final_mask_error_diag_minus_b0',
                      'direct_acceptance_rate', 'mean_gradient_cosine', 'sum_step_sizes'):
            values = [row[field] for row in group_rows if row.get(field) is not None]
            group.update({field+'_mean': mean(values), field+'_n': len(values)})
        groups.append(group)
    d0.write_csv(out / 'trajectories.csv', trajectories)
    d0.write_csv(out / 'steps.csv', steps)
    d0.write_csv(out / 'groups.csv', groups)
    d0.write_json(out / 'summary.json', dict(phase=phase, groups=groups, trajectories=trajectories,
                  recipes={label: RECIPES[label].protocol() for label in PHASES[phase]}, source_batches=group_sources))
    report(out, phase, group_sources, pictures, groups)
    available = [key for key in PHASES if (out.parent / key / 'index.html').is_file()]
    write_page(out.parent / 'index.html', 'Add1 pose guidance comparisons',
               '<ul>' + ''.join(f'<li><a href="{key}/index.html">{TITLES[key]}</a></li>' for key in available) + '</ul>')
