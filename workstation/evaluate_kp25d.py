"""Evaluate the 2.5D head with the original Bone3D COCO and case protocols."""

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import torch

from kp25d_data import (PRIOR_CSV, SOURCE_FILES, TRAIN_FILES, checked_source, hidden_joints, load_coco_test)
from common import digest, read_json, write_csv, write_json
from evaluate_bone3d import (CASE_STEPS, Metrics, add_validation, archived_inputs, case_metrics,
                            donor_match, draw_pose, swap_latents)
from prepare_bone3d_data import SEED, SIZE, area_bin, box_area, hidden_bones, sample_box, warp
from readout_kp25d import JOINTS, bone_directions, load_kp25d_head
from train_readout_bone3d import SCORE_STEPS, clean_canvas, load_dataset, load_pipeline, pixel_mask
from train_readout_kp25d import KP25DExtractor

ANGLE_KEYS = ('mode', 'target', 'step', 'area_bin', 'scope')
FIGURE_STEPS = (5, 30, 50)


class PixelMetrics:
    def __init__(self):
        self.values = defaultdict(lambda: np.zeros(2))

    def add(self, mode, step, area, points, uv, box):
        uv = np.asarray(uv)
        on_canvas = ((uv >= 0) & (uv < SIZE)).all(axis=-1)
        hidden = hidden_joints(uv, box)
        error = np.linalg.norm(points[0, :, :2].cpu().numpy() * SIZE - uv, axis=-1)
        for scope, selected in (('visible', on_canvas & ~hidden), ('hidden', on_canvas & hidden)):
            if selected.any():
                for region in ('all_areas', area):
                    self.values[mode, step, region, scope] += (error[selected].sum(), selected.sum())

    def rows(self):
        return [dict(mode=mode, target='EFT', step=step, area_bin=area, scope=scope,
                     mean_px=total / count, joints=int(count))
                for (mode, step, area, scope), (total, count) in sorted(self.values.items())]


@torch.no_grad()
def coco_test_eval(out, extractor, head, fixed, test, swap_recipients):
    metrics, pixels = Metrics(), PixelMetrics()
    box_rng = np.random.default_rng(SEED + 53)
    donor_rng = np.random.default_rng(SEED + 54)
    all_uv = np.array([row['label']['uv'] for row in test])
    image_ids = np.array([row['image_id'] for row in test])
    full_box = (0, 0, SIZE, SIZE)
    full_support = np.ones(23, dtype=bool)
    black_pixels = pixel_mask(full_box)
    masks, swap_stats, teacher_stats = Counter(), Counter(), Counter()
    pairs = []
    for index, row in enumerate(test):
        clean, label = clean_canvas(row), row['label']
        partner = None
        has_rectangle = row['rectangle_feasible']
        seed = SEED + 20000 + index
        z, noise, black_mask, black_condition = extractor.latents(clean, black_pixels, seed)
        masks['all_black/100%'] += 1
        if has_rectangle:
            box, mode = sample_box(label['uv'], box_rng, rectangular=True)
            area = area_bin(box_area(box))
            hidden = hidden_bones(label['uv'], box)
            hole = pixel_mask(box)
            _, _, mask, masked = extractor.latents(clean, hole, seed)
            masks[f'{mode}/{area}'] += 1
        else:
            masks['no_feasible_rectangle'] += 1
        if row['sample_id'] in swap_recipients:
            swap_stats['selected_recipients'] += 1
            pair = dict(recipient_id=row['image_id'], recipient_fit=row['sample_id'])
            if has_rectangle:
                swap_box = tuple(8 * ((int(position) + 7) // 8) for position in box)
                support = hidden_bones(all_uv, box) & hidden_bones(all_uv, swap_box)
                donor_index, common = donor_match(index, support, support[index], donor_rng,
                                                   different_image=(image_ids != row['image_id']))
                if donor_index is None:
                    swap_stats['no_donor'] += 1
                    pair['state'] = 'no_donor_with_common_hidden_bones'
                else:
                    partner = test[donor_index]
                    donor, _, _, _ = extractor.latents(clean_canvas(partner), hole, seed + 100000)
                    swap_stats['matched_recipients'] += 1
                    swap_stats['matched_bones_per_step'] += int(common.sum())
                    pair.update(donor_id=partner['image_id'], donor_fit=partner['sample_id'],
                                box=list(box), latent_support=list(swap_box), area=box_area(box), area_bin=area,
                                bone_children=' '.join(map(str, np.flatnonzero(common) + 1)), state='matched')
            else:
                swap_stats['no_feasible_rectangle'] += 1
                pair['state'] = 'no_feasible_rectangle'
            pairs.append(pair)
        if 'hybrik_directions' in row:
            teacher_stats['evaluated'] += 1
            teacher = fixed.new_tensor(row['hybrik_directions'])[None]
            add_validation(metrics, 'hybrik_clean', 'EFT', 0, '100%', teacher, fixed, label, full_support)
            if has_rectangle:
                add_validation(metrics, 'hybrik_clean_rectangular', 'EFT', 0, area, teacher, fixed, label, hidden)
        else:
            teacher_stats['failed'] += 1
        for step in SCORE_STEPS:
            original = extractor.noisy(z, noise, step)
            points = head.decode(head(*extractor.features(original, step, black_mask, black_condition)))
            add_validation(metrics, 'all_black', 'EFT', step, '100%', bone_directions(points), fixed, label, full_support)
            pixels.add('all_black', step, '100%', points, label['uv'], full_box)
            if has_rectangle:
                points = head.decode(head(*extractor.features(original, step, mask, masked)))
                pred = bone_directions(points)
                add_validation(metrics, 'rectangular', 'EFT', step, area, pred, fixed, label, hidden)
                pixels.add('rectangular', step, area, points, label['uv'], box)
            if partner is not None:
                replaced = swap_latents(original, extractor.noisy(donor, noise, step), mask)
                swap = bone_directions(head.decode(head(*extractor.features(replaced, step, mask, masked))))
                for target, reference in (('original', label), ('donor', partner['label'])):
                    for name, prediction in (('latent_swap', swap), ('unswapped_control', pred)):
                        add_validation(metrics, name, target, step, area, prediction, fixed, reference,
                                       common, include_all=False)
        if (index + 1) % 25 == 0:
            print('EVAL_COCO_EFT', index + 1, len(test), flush=True)
            write_json(out.parent / 'running.json', dict(stage='evaluation', tested=index + 1, total=len(test)))
    angle_rows = metrics.rows()
    write_csv(out / 'coco_test_angles.csv', angle_rows)
    write_csv(out / 'coco_test_joint_pixels.csv', pixels.rows())
    write_csv(out / 'latent_swap_pairs.csv', pairs)
    outside = ((all_uv < 0) | (all_uv >= SIZE)).any(axis=-1)
    write_json(out / 'coco_test_distribution.json', dict(
        mask_counts=masks, swap=swap_stats, hybrik=teacher_stats, test_target='COCO2014-Val EFT fit',
        static_teacher_step=0, scope='hidden bones have both endpoints under the hole; swap uses the intersection',
        swap_noise='paired images receive exactly the same latent epsilon at the same Euler step',
        joint_pixel_scope='on-canvas EFT joints, split by the pixel mask',
        off_canvas_test_joints=int(outside.sum()), off_canvas_test_fits=int(outside.any(axis=-1).sum())))
    return angle_rows


def comparison_rows(current, prior_csv):
    def key(row):
        return tuple(str(row[column]) for column in ANGLE_KEYS)

    with prior_csv.open(encoding='utf-8-sig', newline='') as stream:
        old = {key(row): row for row in csv.DictReader(stream)}
    if set(old) != {key(row) for row in current}:
        raise ValueError('COCO angle groups differ from Bone3D')
    rows, groups = [], defaultdict(list)
    for row in current:
        mode, target, _, area, scope = key(row)
        previous = old[key(row)]
        if row['bones'] != int(previous['bones']):
            raise ValueError(f'COCO bone count differs from Bone3D: {key(row)}')
        if mode.startswith('hybrik_clean'):
            continue
        teacher_mode = {'all_black': 'hybrik_clean', 'rectangular': 'hybrik_clean_rectangular'}.get(mode)
        teacher = old.get((teacher_mode, target, '0', area, scope))
        paired = dict(zip(ANGLE_KEYS, (mode, target, row['step'], area, scope)))
        paired.update(kp25d_mean_deg=row['mean_deg'], bone3d_mean_deg=float(previous['mean_deg']),
                      fixed_mean_deg=row['fixed_mean_deg'], bones=row['bones'],
                      hybrik_clean_mean_deg=float(teacher['mean_deg']) if teacher else None,
                      hybrik_clean_bones=int(teacher['bones']) if teacher else None)
        rows.append(paired)
        groups[mode, target, area, scope].append(paired)
    for group in groups.values():
        bones = sum(row['bones'] for row in group)
        summary = dict(group[0], step=f'{SCORE_STEPS[0]}-{SCORE_STEPS[-1]}', bones=bones)
        for name in ('kp25d_mean_deg', 'bone3d_mean_deg', 'fixed_mean_deg'):
            summary[name] = sum(row[name] * row['bones'] for row in group) / bones
        rows.append(summary)
    return rows


def overlay_heatmaps(image, heatmaps, selection):
    # Fixed colors let the same joint be followed across steps.
    hues = np.linspace(0, 255, JOINTS, endpoint=False, dtype=np.uint8)
    hsv = np.column_stack((hues, np.full(JOINTS, 188), np.full(JOINTS, 255))).astype(np.uint8)
    colors = np.asarray(Image.fromarray(hsv[None], 'HSV').convert('RGB'))[0]
    selected = heatmaps.clip(0, 1) * selection[:, None, None]
    peak = selected.max(axis=0)
    rgb = colors[selected.argmax(axis=0)]
    rgba = np.dstack((rgb, (peak * 220).astype(np.uint8)))
    overlay = Image.fromarray(rgba).resize(image.size, Image.Resampling.BILINEAR)
    return Image.alpha_composite(image.convert('RGBA'), overlay).convert('RGB')


def case_figures(cases, out):
    panel, header = 384, 30
    skeleton = Image.new('RGB', (3 * panel, len(cases) * (panel + header)), '#17191d')
    hidden_maps = skeleton.copy()
    for index, (record, rgb, clean, predictions) in enumerate(cases):
        uv = np.asarray(record['label']['uv'])
        hidden = hidden_bones(uv, record['box'])
        occluded = hidden_joints(uv, record['box'])
        heat, points = predictions[30]
        middle = overlay_heatmaps(rgb, heat, np.ones(JOINTS, dtype=bool))
        draw_pose(middle, points, hidden)
        reference = clean.copy()
        draw_pose(reference, uv, hidden)
        for chart, panels in (
                (skeleton, ((rgb, 'SDXL input'), (middle, 'Step 30 prediction'), (reference, 'HybrIK reference'))),
                (hidden_maps, [(overlay_heatmaps(rgb, predictions[step][0], occluded),
                                f'Step {step} | occluded joint heatmaps') for step in FIGURE_STEPS])):
            draw = ImageDraw.Draw(chart)
            for column, (image, caption) in enumerate(panels):
                x, y = column * panel, index * (panel + header)
                chart.paste(image.resize((panel, panel), Image.Resampling.LANCZOS), (x, y + header))
                draw.text((x + 10, y + 9), f'{record["case"].split("/")[0]}  {caption}', fill='white')
    skeleton.save(out / 'case_skeletons.png')
    hidden_maps.save(out / 'case_hidden_heatmaps.png')


@torch.no_grad()
def case_eval(source, out, extractor, head, fixed):
    rows, figures, b0 = [], [], {}
    for record in read_json(source / 'case_labels.json'):
        case, image_id = record['case'], record['image_id']
        original = Path(record['source'])
        if digest(original) != record['source_sha256']:
            raise ValueError(f'Case COCO image changed: {case}')
        files = source / 'cases' / case / 'inputs'
        with Image.open(files / 'mask.png') as mask_image, Image.open(files / 'available_rgb.png') as rgb, Image.open(original) as image:
            hole = np.array(mask_image.convert('L')) > 127
            rgb = rgb.convert('RGB')
            warped = np.array(warp(image.convert('RGB'), record['scale'], record['offset']))
        clean_pixels = np.array(rgb)
        clean_pixels[hole] = warped[hole]
        clean = Image.fromarray(clean_pixels)
        predictions = {}
        for seed in (100, 101):
            z, noise, mask, masked = extractor.latents(clean, hole, seed, available=rgb)
            for step in CASE_STEPS:
                maps = head(*extractor.features(extractor.noisy(z, noise, step), step, mask, masked))
                points = head.decode(maps)
                case_metrics(rows, case, image_id, 'clean_coco', seed, step, bone_directions(points), fixed,
                             record['label'], record['box'])
                if seed == 100 and step in FIGURE_STEPS:
                    predictions[step] = maps[0, :JOINTS].cpu().numpy(), points[0, :, :2].cpu().numpy() * SIZE
            archive = record['baselines'][str(seed)]
            b0[f'{case}/seed{seed}'] = {key: value for key, value in archive.items() if key != 'label'}
            if archive['state'] != 'available':
                continue
            if digest(archive['final']) != archive['final_sha256']:
                raise ValueError(f'Archived B0 final image changed: {case} seed {seed}')
            condition = archived_inputs(archive, extractor, hole)
            for step in CASE_STEPS:
                with np.load(archive['latents'][str(step)], allow_pickle=False) as saved:
                    latent = torch.from_numpy(saved['latent'].copy()).to(extractor.device)
                if latent.shape != z.shape or latent.dtype != torch.float32 or not torch.isfinite(latent).all():
                    raise ValueError(f'Invalid archived B0 pre-step latent: {case}/{step}')
                maps = head(*extractor.features(latent, step, condition['mask'], condition['masked_image_latent'],
                            condition['context'], {key: condition[key] for key in ('text_embeds', 'time_ids')}))
                pred = bone_directions(head.decode(maps))
                case_metrics(rows, case, image_id, 'B0_sdxl_baseline', seed, step, pred, fixed,
                             archive['label'], record['box'])
        figures.append((record, rgb, clean, predictions))
    write_csv(out / 'case_bone_angles.csv', rows)
    grouped = defaultdict(list)
    for row in rows:
        for scope in ('all', 'hidden') if row['hidden'] else ('all',):
            grouped[row['case'], row['mode'], row['seed'], row['step'], scope].append(row)
    write_csv(out / 'case_angles.csv', [
        dict(case=case, mode=mode, seed=seed, step=step, scope=scope, bones=len(group),
             target_source=group[0]['target_source'],
             mean_deg=float(np.mean([row['error_deg'] for row in group])),
             fixed_mean_deg=float(np.mean([row['fixed_error_deg'] for row in group])))
        for (case, mode, seed, step, scope), group in sorted(grouped.items())])
    write_json(out / 'b0_archives.json', b0)
    case_figures(figures, out)


def evaluate(root):
    prior_csv = root / PRIOR_CSV
    source, manifest = checked_source(root, SOURCE_FILES, prior_csv=prior_csv)
    data, train, val = load_dataset(source)
    test, swap_recipients = load_coco_test(source, data, train, val)
    pipe, spatial_path = load_pipeline(root)
    head, hooks, config, fixed = load_kp25d_head(root / 'kp25d_best.pt', pipe, spatial_path=spatial_path)
    try:
        expected = {name: manifest['sha256'][name] for name in TRAIN_FILES}
        if config['training_sha256'] != expected or config['euler_timesteps'] != pipe.scheduler.timesteps.cpu().tolist():
            raise ValueError('Kp25d checkpoint data or Euler timetable differs from evaluation')
        if fixed.shape != (1, 23, 3) or not torch.allclose(fixed.norm(dim=-1), torch.ones_like(fixed[..., 0]), atol=1e-5):
            raise ValueError('Invalid fixed-pose baseline')
        out = root / 'analysis'
        out.mkdir(exist_ok=True)
        extractor = KP25DExtractor(pipe, hooks)
        case_eval(source, out, extractor, head, fixed)
        angles = coco_test_eval(out, extractor, head, fixed, test, swap_recipients)
        write_csv(out / 'coco_test_comparison.csv', comparison_rows(angles, prior_csv))
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    args = parser.parse_args()
    evaluate(args.batch.resolve())
