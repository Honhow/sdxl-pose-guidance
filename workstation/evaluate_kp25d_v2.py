"""Evaluate v2 on the pinned COCO EFT test, paired precision subset, and case traces."""

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path

import numpy as np
import torch

from kp25d_data import PRIOR_CSV, SOURCE_FILES, TRAIN_FILES, checked_source, eft_points, hidden_joints, load_coco_test
from common import digest, write_csv, write_json
from evaluate_bone3d import Metrics, add_validation, donor_match, swap_latents
from evaluate_kp25d import ANGLE_KEYS, PixelMetrics, case_eval, comparison_rows
from prepare_bone3d_data import SEED, SIZE, area_bin, box_area, hidden_bones, sample_box
from readout_kp25d import JOINTS, bone_directions
from readout_kp25d_v2 import load_kp25d_v2_head
from train_readout_bone3d import SCORE_STEPS, clean_canvas, load_dataset, load_pipeline, pixel_mask
from train_readout_kp25d_v2 import KP25DV2Extractor

PRECISION_COUNT = 200
PRECISION_SEED = SEED + 55
FULL_BOX = (0, 0, SIZE, SIZE)
FULL_SUPPORT = np.ones(23, dtype=bool)
V1_BATCH = 'readout_kp25d_20261128_175922_ws2'


class JointDepthMetrics:
    def __init__(self):
        self.values = defaultdict(lambda: np.zeros(2))

    def add(self, mode, step, area, points, target, box):
        uv = target[:, :2] * SIZE
        on_canvas = ((uv >= 0) & (uv < SIZE)).all(axis=-1)
        hidden = hidden_joints(uv, box)
        depth = points[0, :, 2].cpu().numpy()
        error = np.abs(depth - target[:, 2])
        for scope, selected in (('visible', on_canvas & ~hidden), ('hidden', on_canvas & hidden)):
            if selected.any():
                for region in ('all_areas', area):
                    self.values[mode, step, region, scope] += (error[selected].sum(), selected.sum())

    def rows(self):
        return [dict(mode=mode, target='EFT', step=step, area_bin=area, scope=scope,
                     mean_depth_canvas=total / count, joints=int(count))
                for (mode, step, area, scope), (total, count) in sorted(self.values.items())]


class TestMetrics:
    def __init__(self):
        self.angles = Metrics()
        self.pixels = PixelMetrics()
        self.depth = JointDepthMetrics()

    def add(self, mode, step, area, points, directions, fixed, label, target, box, support):
        add_validation(self.angles, mode, 'EFT', step, area, directions, fixed, label, support)
        self.pixels.add(mode, step, area, points, label['uv'], box)
        self.depth.add(mode, step, area, points, target, box)


def test_masks(test):
    rng = np.random.default_rng(SEED + 53)
    return [sample_box(row['label']['uv'], rng, rectangular=True) if row['rectangle_feasible'] else None
            for row in test]


@torch.no_grad()
def coco_test_eval(out, extractor, head, fixed, test, swap_recipients, rectangles, paired_indices):
    metrics, fp32 = TestMetrics(), TestMetrics()
    donor_rng = np.random.default_rng(SEED + 54)
    all_uv = np.array([row['label']['uv'] for row in test])
    image_ids = np.array([row['image_id'] for row in test])
    black_pixels = pixel_mask(FULL_BOX)
    masks, swap_stats, teacher_stats = Counter(), Counter(), Counter()
    pairs = []
    for index, (row, rectangle) in enumerate(zip(test, rectangles)):
        clean, label, target = clean_canvas(row), row['label'], eft_points(row)
        partner = None
        seed = SEED + 20000 + index
        z, noise, black_mask, black_condition = extractor.latents(clean, black_pixels, seed)
        masks['all_black/100%'] += 1
        if rectangle is not None:
            box, mode = rectangle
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
            if rectangle is not None:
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
            add_validation(metrics.angles, 'hybrik_clean', 'EFT', 0, '100%', teacher, fixed, label, FULL_SUPPORT)
            if rectangle is not None:
                add_validation(metrics.angles, 'hybrik_clean_rectangular', 'EFT', 0, area, teacher, fixed, label, hidden)
        else:
            teacher_stats['failed'] += 1
        accumulators = (metrics, fp32) if index in paired_indices else (metrics,)
        for step in SCORE_STEPS:
            original = extractor.noisy(z, noise, step)
            points = head.decode(head(*extractor.features(original, step, black_mask, black_condition)))
            directions = bone_directions(points)
            for accumulator in accumulators:
                accumulator.add('all_black', step, '100%', points, directions, fixed, label, target, FULL_BOX,
                                FULL_SUPPORT)
            if rectangle is not None:
                points = head.decode(head(*extractor.features(original, step, mask, masked)))
                pred = bone_directions(points)
                for accumulator in accumulators:
                    accumulator.add('rectangular', step, area, points, pred, fixed, label, target, box, hidden)
            if partner is not None:
                replaced = swap_latents(original, extractor.noisy(donor, noise, step), mask)
                swap = bone_directions(head.decode(head(*extractor.features(replaced, step, mask, masked))))
                for name, reference in (('original', label), ('donor', partner['label'])):
                    for model, prediction in (('latent_swap', swap), ('unswapped_control', pred)):
                        add_validation(metrics.angles, model, name, step, area, prediction, fixed, reference,
                                       common, include_all=False)
        if (index + 1) % 25 == 0:
            print('EVAL_COCO_EFT', index + 1, len(test), flush=True)
            write_json(out.parent / 'running.json', dict(stage='evaluation', tested=index + 1, total=len(test)))
    angle_rows = metrics.angles.rows()
    write_csv(out / 'coco_test_angles.csv', angle_rows)
    write_csv(out / 'coco_test_joint_pixels.csv', metrics.pixels.rows())
    write_csv(out / 'coco_test_joint_depth.csv', metrics.depth.rows())
    write_csv(out / 'latent_swap_pairs.csv', pairs)
    outside = ((all_uv < 0) | (all_uv >= SIZE)).any(axis=-1)
    write_json(out / 'coco_test_distribution.json', dict(
        mask_counts=masks, swap=swap_stats, hybrik=teacher_stats, test_target='COCO2014-Val EFT fit',
        static_teacher_step=0, scope='hidden bones have both endpoints under the hole; swap uses the intersection',
        swap_noise='paired images receive exactly the same latent epsilon at the same Euler step',
        joint_pixel_scope='on-canvas EFT joints, split by the pixel mask',
        joint_depth_scope='on-canvas EFT joints, absolute pelvis-relative depth error in canvas fractions',
        off_canvas_test_joints=int(outside.sum()), off_canvas_test_fits=int(outside.any(axis=-1).sum())))
    return angle_rows, fp32


@torch.no_grad()
def fp16_subset(out, extractor, head, fixed, test, rectangles, indices):
    fp16 = TestMetrics()
    black_pixels = pixel_mask(FULL_BOX)
    for completed, index in enumerate(sorted(indices), 1):
        row = test[index]
        clean, label, target = clean_canvas(row), row['label'], eft_points(row)
        seed = SEED + 20000 + index
        z, noise, black_mask, black_condition = extractor.latents(clean, black_pixels, seed)
        inputs = [('all_black', '100%', FULL_BOX, FULL_SUPPORT, black_mask, black_condition)]
        if rectangles[index] is not None:
            box, _ = rectangles[index]
            _, _, mask, masked = extractor.latents(clean, pixel_mask(box), seed)
            inputs.append(('rectangular', area_bin(box_area(box)), box, hidden_bones(label['uv'], box), mask, masked))
        for step in SCORE_STEPS:
            original = extractor.noisy(z, noise, step)
            for mode, area, box, support, mask, masked in inputs:
                points = head.decode(head(*extractor.features(original, step, mask, masked)))
                fp16.add(mode, step, area, points, bone_directions(points), fixed, label, target, box, support)
        if completed % 25 == 0:
            print('EVAL_FP16_SUBSET', completed, len(indices), flush=True)
            write_json(out.parent / 'running.json', dict(stage='precision_check', tested=completed, total=len(indices)))
    return fp16


def precision_rows(fp32_rows, fp16_rows, value, count):
    def key(row):
        return tuple(row[name] for name in ANGLE_KEYS)

    by_key = {key(row): row for row in fp16_rows}
    if set(by_key) != {key(row) for row in fp32_rows}:
        raise ValueError('FP16 and FP32 subset groups differ')
    result = []
    for row in fp32_rows:
        paired = by_key[key(row)]
        if row[count] != paired[count]:
            raise ValueError(f'Precision subset counts differ for {key(row)}')
        result.append({
            **dict(zip(ANGLE_KEYS, key(row))),
            count: row[count], f'fp32_{value}': row[value], f'fp16_{value}': paired[value],
            f'fp16_minus_fp32_{value}': paired[value] - row[value],
        })
    return result


def v2_comparison(current, prior_csv, v1_csv, *, v1_complete=True):
    def key(row):
        return tuple(str(row[name]) for name in ANGLE_KEYS)

    rows = comparison_rows(current, prior_csv)
    v1_rows, totals, hashes = {}, {}, {}
    status = 'missing_csv'
    if v1_csv.is_file() and not v1_complete:
        status = 'evaluation_incomplete'
    if v1_csv.is_file() and v1_complete:
        status = 'available'
        hashes['kp25d_v1_sha256'] = digest(v1_csv)
        with v1_csv.open(encoding='utf-8-sig', newline='') as stream:
            v1_rows = {key(row): row for row in csv.DictReader(stream)}
        if set(v1_rows) != {key(row) for row in current}:
            raise ValueError('COCO angle groups differ from kp25d v1')
        for row in current:
            value = v1_rows[key(row)]
            if int(value['bones']) != row['bones']:
                raise ValueError(f'COCO bone count differs from kp25d v1: {key(row)}')
            if not row['mode'].startswith('hybrik_clean'):
                group = tuple(str(row[name]) for name in ANGLE_KEYS if name != 'step')
                total, count = totals.get(group, (0., 0))
                totals[group] = total + float(value['mean_deg']) * row['bones'], count + row['bones']
    result = []
    for row in rows:
        v1_mean = None
        if v1_rows:
            value = v1_rows.get(key(row))
            if value is not None:
                v1_mean = float(value['mean_deg'])
            else:
                group = tuple(str(row[name]) for name in ANGLE_KEYS if name != 'step')
                total, count = totals[group]
                v1_mean = total / count
        result.append(dict(
            **{name: row[name] for name in ANGLE_KEYS},
            kp25d_v2_mean_deg=row['kp25d_mean_deg'], bone3d_mean_deg=row['bone3d_mean_deg'],
            kp25d_v1_mean_deg=v1_mean, hybrik_clean_mean_deg=row['hybrik_clean_mean_deg'],
            fixed_mean_deg=row['fixed_mean_deg'], bones=row['bones'],
            hybrik_clean_bones=row['hybrik_clean_bones']))
    return result, dict(kp25d_v1_csv=str(v1_csv), kp25d_v1_status=status,
                       bone3d_csv=str(prior_csv), **hashes)


class CaseHeatmaps(torch.nn.Module):
    """Expose peak-normalized softmax heatmaps to the shared v1 case renderer."""

    def __init__(self, head):
        super().__init__()
        self.head = head

    def forward(self, *features):
        maps = self.head(*features)
        # Divide the probabilities by their peak for display. The original maps
        # remain the decoder input, including logits outside the rendered peak.
        heat = maps[:, :JOINTS]
        display = (heat - heat.amax(dim=(-1, -2), keepdim=True)).exp()
        return CaseMaps(maps, display)

    def decode(self, maps):
        return self.head.decode(maps.raw)


class CaseMaps:
    def __init__(self, raw, display):
        self.raw = raw
        self.display = display

    def __getitem__(self, axes):
        return self.display[axes]


def evaluate(root):
    prior_csv = root / PRIOR_CSV
    source, manifest = checked_source(root, SOURCE_FILES, prior_csv=prior_csv)
    data, train, val = load_dataset(source)
    test, swap_recipients = load_coco_test(source, data, train, val)
    rectangles = test_masks(test)
    indices = set(np.random.default_rng(PRECISION_SEED).choice(len(test), PRECISION_COUNT, replace=False).tolist())
    pipe, spatial_path = load_pipeline(root)
    head, hooks, config, fixed = load_kp25d_v2_head(root / 'kp25d_v2_best.pt', pipe, spatial_path=spatial_path)
    try:
        expected = {name: manifest['sha256'][name] for name in TRAIN_FILES}
        if config['training_sha256'] != expected or config['euler_timesteps'] != pipe.scheduler.timesteps.cpu().tolist():
            raise ValueError('Kp25d v2 checkpoint data or Euler timetable differs from evaluation')
        if fixed.shape != (1, 23, 3) or not torch.allclose(fixed.norm(dim=-1), torch.ones_like(fixed[..., 0]), atol=1e-5):
            raise ValueError('Invalid fixed-pose baseline')
        out = root / 'analysis'
        out.mkdir(exist_ok=True)
        extractor = KP25DV2Extractor(pipe, hooks)
        case_eval(source, out, extractor, CaseHeatmaps(head), fixed)
        angles, fp32 = coco_test_eval(out, extractor, head, fixed, test, swap_recipients, rectangles, indices)
        torch.cuda.empty_cache()
        pipe.unet.to(dtype=torch.float16)
        torch.cuda.empty_cache()
        fp16 = fp16_subset(out, extractor, head, fixed, test, rectangles, indices)
        for name, full, half, value, count in (
                ('angles', fp32.angles, fp16.angles, 'mean_deg', 'bones'),
                ('joint_pixels', fp32.pixels, fp16.pixels, 'mean_px', 'joints'),
                ('joint_depth', fp32.depth, fp16.depth, 'mean_depth_canvas', 'joints')):
            write_csv(out / f'precision_{name}.csv', precision_rows(full.rows(), half.rows(), value, count))
        write_json(out / 'precision_subset.json', dict(
            seed=PRECISION_SEED, count=len(indices), sample_ids=[test[i]['sample_id'] for i in sorted(indices)],
            rectangular_count=sum(rectangles[i] is not None for i in indices), steps=list(SCORE_STEPS),
            pairing='same checkpoint, person, VAE seed, noise, conditioning mask and Euler step',
            dtypes='FP16 vs FP32 U-Net; VAE, resize and head in FP32'))
        v1_root = source.parent / V1_BATCH
        v1_csv = v1_root / 'analysis' / 'coco_test_angles.csv'
        rows, provenance = v2_comparison(angles, prior_csv, v1_csv,
                                         v1_complete=(v1_root / 'complete.json').is_file())
        write_csv(out / 'coco_test_comparison.csv', rows)
        write_json(out / 'coco_test_comparison_sources.json', provenance)
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    args = parser.parse_args()
    evaluate(args.batch.resolve())
