"""Evaluate the bone-direction head offline, including paired latent swaps."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
import torch

from prepare_bone3d_data import (COCO_TEST_COUNT, PARENTS, PROJECT, SEED, SIZE, SWAP_COUNT, area_bin,
                                 box_area, check_split, hidden_bones, sample_box, warp)
sys.path.insert(0, str(PROJECT))
from common import digest, read_json, write_csv, write_json
from readout_bone3d import angle_deg, load_bone3d_head
from train_readout_bone3d import (Extractor, SCORE_STEPS, clean_canvas, load_dataset, load_label_rows,
                                  load_pipeline, pixel_mask)

CASE_STEPS = tuple(range(5, 51, 5))


class Metrics:
    def __init__(self):
        self.values = defaultdict(lambda: np.zeros(3, dtype=float))

    def add(self, key, error, fixed, selection):
        indices = np.asarray(selection, dtype=bool)
        if indices.any():
            self.values[key] += (error[indices].sum(), fixed[indices].sum(), indices.sum())

    def rows(self):
        return [dict(mode=mode, target=target, step=step, area_bin=area, scope=scope,
                     mean_deg=total / count, fixed_mean_deg=fixed / count, bones=int(count))
                for (mode, target, step, area, scope), (total, fixed, count) in sorted(self.values.items())]


def angles(prediction, fixed, label):
    target = prediction.new_tensor(label['directions'])
    return (angle_deg(prediction, target).flatten().cpu().numpy(),
            angle_deg(fixed, target).flatten().cpu().numpy())


def add_validation(metrics, mode, target_name, step, area, prediction, fixed, label, hidden,
                   *, include_all=True):
    error, fixed_error = angles(prediction, fixed, label)
    for region in ('all_areas', area):
        if include_all:
            metrics.add((mode, target_name, step, region, 'all'), error, fixed_error, np.ones(23, bool))
        metrics.add((mode, target_name, step, region, 'hidden'), error, fixed_error, hidden)


def donor_match(index, visibility, original_hidden, rng, *, different_image=None):
    # Compare only anatomical bones whose full projected segment is inside the hole in both images.
    common = visibility & original_hidden
    eligible = common.any(axis=1) & (np.arange(len(visibility)) != index)
    if different_image is not None:
        eligible &= different_image
    valid = np.flatnonzero(eligible)
    if len(valid) == 0:
        return None, None
    # Prefer coverage without selecting by the target angle or model error.
    coverage = common[valid].sum(axis=1)
    donor = int(rng.choice(valid[coverage == coverage.max()]))
    return donor, common[donor]


def swap_latents(original, donor, mask):
    return torch.where(mask.bool(), donor, original)


@torch.no_grad()
def coco_test_eval(out, extractor, head, fixed, test, swap_recipients):
    metrics = Metrics()
    box_rng = np.random.default_rng(SEED + 53)
    donor_rng = np.random.default_rng(SEED + 54)
    all_uv = np.array([row['label']['uv'] for row in test])
    image_ids = np.array([row['image_id'] for row in test])
    full_support = np.ones(23, dtype=bool)
    black_pixels = np.ones((SIZE, SIZE), dtype=bool)
    masks = Counter()
    swap_stats = Counter()
    teacher_stats = Counter()
    pairs = []
    for index, row in enumerate(test):
        clean = clean_canvas(row)
        label = row['label']
        partner = None
        has_rectangle = row['rectangle_feasible']
        seed = SEED + 20000 + index
        z, noise, black_mask, black_condition = extractor.latents(clean, black_pixels, seed)
        masks['all_black/100%'] += 1
        if has_rectangle:
            box, mode = sample_box(label['uv'], box_rng, rectangular=True)
            area = area_bin(box_area(box))
            hidden = hidden_bones(label['uv'], box)
            _, _, mask, masked = extractor.latents(clean, pixel_mask(box), seed)
            masks[f'{mode}/{area}'] += 1
        else:
            masks['no_feasible_rectangle'] += 1
        if row['sample_id'] in swap_recipients:
            swap_stats['selected_recipients'] += 1
            pair = dict(recipient_id=row['image_id'], recipient_fit=row['sample_id'])
            if has_rectangle:
                # Use bones inside the pixel hole and inside its nearest-downsampled latent support.
                swap_box = tuple(8 * ((int(position) + 7) // 8) for position in box)
                swap_support = hidden_bones(all_uv, box) & hidden_bones(all_uv, swap_box)
                donor_index, common = donor_match(index, swap_support, swap_support[index], donor_rng,
                                                   different_image=(image_ids != row['image_id']))
                if donor_index is not None:
                    partner = test[donor_index]
                    donor, _, _, _ = extractor.latents(clean_canvas(partner), pixel_mask(box), seed + 100000)
                    swap_stats['matched_recipients'] += 1
                    swap_stats['matched_bones_per_step'] += int(common.sum())
                    pair.update(donor_id=partner['image_id'], donor_fit=partner['sample_id'],
                                box=list(box), latent_support=list(swap_box), area=box_area(box), area_bin=area,
                                bone_children=' '.join(map(str, np.flatnonzero(common) + 1)), state='matched')
                else:
                    swap_stats['no_donor'] += 1
                    pair['state'] = 'no_donor_with_common_hidden_bones'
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
            full = head(*extractor.features(original, step, black_mask, black_condition))
            add_validation(metrics, 'all_black', 'EFT', step, '100%', full, fixed, label, full_support)
            if has_rectangle:
                pred = head(*extractor.features(original, step, mask, masked))
                add_validation(metrics, 'rectangular', 'EFT', step, area, pred, fixed, label, hidden)
            if partner is None:
                continue
            # Shared epsilon and timestep isolate the change in the clean latent under the hole.
            replaced = swap_latents(original, extractor.noisy(donor, noise, step), mask)
            swap = head(*extractor.features(replaced, step, mask, masked))
            for target_name, reference in (('original', label), ('donor', partner['label'])):
                for name, prediction in (('latent_swap', swap), ('unswapped_control', pred)):
                    add_validation(metrics, name, target_name, step, area, prediction, fixed, reference,
                                   common, include_all=False)
        if (index + 1) % 25 == 0:
            print('EVAL_COCO_EFT', index + 1, len(test), flush=True)
            write_json(out.parent / 'running.json', dict(stage='evaluation', tested=index + 1, total=len(test)))
    write_csv(out / 'coco_test_angles.csv', metrics.rows())
    write_csv(out / 'latent_swap_pairs.csv', pairs)
    write_json(out / 'coco_test_distribution.json', dict(mask_counts=masks, swap=swap_stats, hybrik=teacher_stats,
               test_target='COCO2014-Val EFT fit', static_teacher_step=0,
               scope='hidden bones have both projected endpoints under the hole; swap uses the intersection',
               swap_noise='paired images receive exactly the same latent epsilon at the same Euler step'))


def pose_projection(vectors, label):
    joints = np.zeros((24, 3), dtype=float)
    joints[0] = label['root']
    for child, parent in enumerate(PARENTS[1:], 1):
        joints[child] = joints[parent] + vectors[child - 1] * label['lengths'][child - 1]
    with np.errstate(divide='ignore', invalid='ignore'):
        pixels = joints[:, :2] / joints[:, 2:] * label['focal'] + label['principal']
    pixels[joints[:, 2] <= 0] = np.nan
    return pixels


def draw_pose(image, pixels, hidden):
    draw = ImageDraw.Draw(image)
    for child, parent in enumerate(PARENTS[1:], 1):
        segment = pixels[[parent, child]]
        if np.isfinite(segment).all():
            colour = '#fb9546' if hidden[child - 1] else '#62e0df'
            draw.line([tuple(p) for p in segment], fill='#202020', width=10)
            draw.line([tuple(p) for p in segment], fill=colour, width=6)


def make_figure(rows, path):
    panel = 384
    figure = Image.new('RGB', (3 * panel, len(rows) * (panel + 30)), '#17191d')
    draw = ImageDraw.Draw(figure)
    for index, (case, available, original, prediction, label, hidden) in enumerate(rows):
        for column, (background, points, caption) in enumerate((
                (available, None, 'SDXL input'),
                (original, pose_projection(prediction, label), 'Bone3D prediction | Euler step 30'),
                (original, np.array(label['uv']), 'HybrIK clean-image label'))):
            image = background.copy()
            if points is not None:
                draw_pose(image, points, hidden)
            x, y = column * panel, index * (panel + 30)
            figure.paste(image.resize((panel, panel), Image.Resampling.LANCZOS), (x, y + 30))
            draw.text((x + 10, y + 9), f'{case.split("/")[0]}  {caption}', fill='white')
    figure.save(path)


def case_metrics(rows, case, image_id, mode, seed, step, prediction, fixed, label, box):
    error, fixed_error = angles(prediction, fixed, label)
    hidden = hidden_bones(label['uv'], box)
    for bone, (pred, baseline) in enumerate(zip(error, fixed_error), 1):
        target_source = 'HybrIK clean COCO original' if mode == 'clean_coco' else 'HybrIK archived B0 final image'
        rows.append(dict(case=case, image_id=image_id, mode=mode, seed=seed, step=step, target_source=target_source,
                         bone_child=bone, hidden=bool(hidden[bone - 1]), box_area=box_area(box),
                         area_bin=area_bin(box_area(box)), error_deg=float(pred), fixed_error_deg=float(baseline)))
    return hidden


def archived_inputs(archive, extractor, expected_mask):
    if digest(archive['conditioning']) != archive['conditioning_sha256']:
        raise ValueError('Archived B0 conditioning changed after preparation')
    with np.load(archive['conditioning'], allow_pickle=False) as saved:
        values = {name: torch.from_numpy(saved[name].copy()).to(extractor.device)
                  for name in ('context', 'text_embeds', 'time_ids', 'mask', 'masked_image_latent')}
    if any(value.shape[0] != 2 or value.dtype != torch.float32 or not torch.isfinite(value).all()
           for value in values.values()):
        raise ValueError('B0 conditioning must be finite FP32 with two CFG branches')
    latent_mask = torch.from_numpy(expected_mask[::8, ::8].copy()).to(extractor.device)
    if not torch.equal(values['mask'][1, 0].bool(), latent_mask):
        raise ValueError('Archived B0 mask differs from the case mask')
    return {name: value[1:2] for name, value in values.items()}


@torch.no_grad()
def case_eval(root, out, extractor, head, fixed):
    rows, figures, b0 = [], [], {}
    for record in read_json(root / 'case_labels.json'):
        case, image_id = record['case'], record['image_id']
        source = Path(record['source'])
        if digest(source) != record['source_sha256']:
            raise ValueError(f'Case COCO image changed: {case}')
        files = root / 'cases' / case / 'inputs'
        with Image.open(files / 'mask.png') as mask_image, Image.open(files / 'available_rgb.png') as rgb, Image.open(source) as image:
            hole = np.array(mask_image.convert('L')) > 127
            rgb = rgb.convert('RGB')
            warped = np.array(warp(image.convert('RGB'), record['scale'], record['offset']))
        clean_pixels = np.array(rgb)
        clean_pixels[hole] = warped[hole]
        clean = Image.fromarray(clean_pixels)
        for seed in (100, 101):
            z, noise, mask, masked = extractor.latents(clean, hole, seed, available=rgb)
            for step in CASE_STEPS:
                pred = head(*extractor.features(extractor.noisy(z, noise, step), step, mask, masked))
                hidden = case_metrics(rows, case, image_id, 'clean_coco', seed, step, pred, fixed,
                                      record['label'], record['box'])
                if step == 30 and seed == 100:
                    figures.append((case, rgb, clean, pred[0].cpu().numpy(), record['label'], hidden))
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
                pred = head(*extractor.features(latent, step, condition['mask'], condition['masked_image_latent'],
                            condition['context'], {key: condition[key] for key in ('text_embeds', 'time_ids')}))
                case_metrics(rows, case, image_id, 'B0_sdxl_baseline', seed, step, pred, fixed,
                             archive['label'], record['box'])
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
    make_figure(figures, out / 'case_skeletons.png')


def evaluate(root):
    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    data, train, val = load_dataset(root)
    test = load_label_rows(root, data, 'test')
    check_split(train, val, test)
    swap_recipients = set(data['coco_test_swap_recipients'])
    if (len(test) != COCO_TEST_COUNT or len(swap_recipients) != SWAP_COUNT
            or not swap_recipients <= {row['sample_id'] for row in test}
            or data['coco_test_image_ids'] != sorted({row['image_id'] for row in test})):
        raise ValueError('Invalid COCO EFT test or swap sample manifest')
    pipe, spatial_path = load_pipeline(root)
    path = root / 'bone3d_best.pt'
    head, hooks, config = load_bone3d_head(path, pipe, spatial_path=spatial_path)
    try:
        if config['data_sha256'] != digest(root / 'data.json'):
            raise ValueError('Checkpoint was trained with a different data manifest')
        if config['euler_timesteps'] != pipe.scheduler.timesteps.cpu().tolist():
            raise ValueError('Checkpoint Euler timetable differs from evaluation')
        fixed = torch.load(path, weights_only=True, map_location=pipe.unet.device)['fixed_pose']
        if fixed.shape != (1, 23, 3) or not torch.allclose(fixed.norm(dim=-1), torch.ones_like(fixed[..., 0]), atol=1e-5):
            raise ValueError('Invalid fixed-pose baseline')
        extractor = Extractor(pipe, hooks)
        case_eval(root, out, extractor, head, fixed)
        coco_test_eval(out, extractor, head, fixed, test, swap_recipients)
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    args = parser.parse_args()
    evaluate(args.batch.resolve())
