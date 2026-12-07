"""Score the four no-context heads on the paired FP32 COCO EFT protocol."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import sys

import numpy as np
import torch

from prepare_bone3d_data import PROJECT, SEED, area_bin, box_area
sys.path.insert(0, str(PROJECT))

from common import digest, read_json, write_csv, write_json
from evaluate_bone3d import swap_latents
from evaluate_kp25d_v2 import test_masks
from evaluate_pose2d import Metrics, decode, match_swaps, under_box
from kp25d_data import TRAIN_FILES, checked_source, load_coco_test
from model import load_head
from pose2d_data import FULL_BOX, on_canvas
from evaluate_skel25d import DepthMetrics
from readout_pose2d import sparse_loss
from readout_nocontext import HEADS, RGB_HEADS, checkpoint_path, load_head as load_skel
from readout_skel25d import BODY_LINKS, raster_depth
from skel25d_data import load_depth_labels
from train_readout_bone3d import SCORE_STEPS, clean_canvas, load_dataset, load_pipeline, pixel_mask
from train_readout_kp25d_v2 import KP25DV2Extractor, check_training_memory
from train_readout_pose2d import cap_memory, target_tensor


from nocontext_batch import POSE2D_BATCH, SKEL_BATCH


def archived_rows(root, filename, heads, batch):
    with (root / filename).open(newline='', encoding='utf-8-sig') as file:
        rows = [dict(row, source_batch=batch) for row in csv.DictReader(file) if row['head'] in heads]
    if {row['head'] for row in rows} != set(heads):
        raise ValueError(f'Missing archived heads in {root / filename}: {heads}')
    return rows


def check_priors(root, source, distribution, pairs):
    for folder in ('prior_pose2d', 'prior_skel25d'):
        archived = root / folder
        protocol = read_json(archived / 'coco_protocol.json')
        if (protocol['test_sha256'] != source or protocol['steps'] != list(SCORE_STEPS)
                or protocol['masks'] != distribution or protocol['people'] != 2000
                or protocol['swap_recipients'] != 500 or protocol['feature_dtype'] != 'float32'):
            raise ValueError(f'Archived COCO protocol differs: {folder}')
        with (archived / 'latent_swap_pairs.csv').open(newline='', encoding='utf-8-sig') as file:
            recorded = list(csv.DictReader(file))
        expected = [{key: str(value) for key, value in pair.items()} for _, _, pair in pairs.values()]
        if recorded != expected:
            raise ValueError(f'Archived donor/recipient selection differs: {folder}')


def swap_preference(rows, metric):
    """Positive recipient-minus-donor error means the readout is closer to the donor."""
    grouped = {}
    for row in rows:
        if ('scope' in row and row['scope'] != 'hidden') or (
                'metric' in row and row['metric'] != 'hidden_bone_deg'):
            continue
        key = tuple(row[name] for name in ('head', 'step', 'area_bin', 'source_batch'))
        if row[metric] not in (None, ''):
            grouped.setdefault(key, {})[row['input'], row['reference']] = float(row[metric])
    for key, scores in grouped.items():
        required = [(mode, ref) for mode in ('latent_swap', 'unswapped_control') for ref in ('donor', 'recipient')]
        if all(item in scores for item in required):
            swapped = scores['latent_swap', 'recipient'] - scores['latent_swap', 'donor']
            control = scores['unswapped_control', 'recipient'] - scores['unswapped_control', 'donor']
            yield dict(zip(('head', 'step', 'area_bin', 'source_batch'), key), metric=metric,
                       swapped_recipient_minus_donor=swapped, control_recipient_minus_donor=control,
                       shift_toward_donor=swapped - control)


@torch.no_grad()
def evaluate(root):
    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU')
    source, manifest = checked_source(root, (*TRAIN_FILES, 'test.json'))
    data, train, val = load_dataset(source)
    test, swap_ids = load_coco_test(source, data, train, val)
    load_depth_labels(root, 'test', test)
    calibration = read_json(root / 'depth_config.json')
    scale = calibration['scale']
    masks = test_masks(test)
    pairs = match_swaps(test, swap_ids, masks)
    distribution = Counter({'all_black/100%': len(test)})
    distribution.update(f'rectangular/{area_bin(box_area(item[0]))}' for item in masks if item is not None)
    check_priors(root, manifest['sha256']['test.json'], distribution, pairs)
    free, total = cap_memory()
    pipe, official = load_pipeline(root)
    _, hooks, _ = load_head(official, pipe)
    try:
        heads = {name: load_skel(checkpoint_path(root, name), name, pipe, hooks, official, calibration)
                 for name in HEADS}
        extractor = KP25DV2Extractor(pipe, hooks)
        rgb, rgb_swaps, depth, swaps = Metrics(), Metrics(), DepthMetrics(), DepthMetrics()
        for index, (row, rectangle) in enumerate(zip(test, masks)):
            clean, truth = clean_canvas(row), row['pose2d']
            target = target_tensor(truth).to(extractor.device)
            raster = raster_depth(truth, row['openpose_depth'], scale)
            seed = SEED + 20000 + index
            z, noise, black_mask, black_condition = extractor.latents(clean, pixel_mask(FULL_BOX), seed)
            inputs = [('all_black', FULL_BOX, black_mask, black_condition)]
            partner, joint_support, _ = pairs.get(index, (None, None, None))
            donor, swap_refs = None, ()
            if rectangle is not None:
                box, _ = rectangle
                hole = pixel_mask(box)
                _, _, mask, condition = extractor.latents(clean, hole, seed)
                inputs.append(('rectangular', box, mask, condition))
                if partner is not None:
                    other = test[partner]
                    donor, _, _, _ = extractor.latents(clean_canvas(other), hole, seed + 100000)
                    a, b = BODY_LINKS.T
                    body_support = joint_support[b] & on_canvas(truth)[a] & on_canvas(other['pose2d'])[a]
                    swap_refs = (('recipient', row, raster), ('donor', other,
                                 raster_depth(other['pose2d'], other['openpose_depth'], scale)))
            for mode, box, mask, condition in inputs:
                area = area_bin(box_area(box))
                for step in SCORE_STEPS:
                    original = extractor.noisy(z, noise, step)
                    for swapped in (False, True) if mode == 'rectangular' and swap_refs else (False,):
                        latent = swap_latents(original, extractor.noisy(donor, noise, step), mask) if swapped else original
                        features = extractor.features(latent, step, mask, condition)
                        maps = {name: head(*features) for name, head in heads.items()}
                        del features
                        pixels = {name: value[0, -1].cpu().numpy() for name, value in maps.items()}
                        if not swapped:
                            for name in RGB_HEADS:
                                rgb.add(name, mode, 'EFT', step, area, truth, truth, box,
                                        mse=float(sparse_loss(maps[name][:, :3], target)))
                            for name, prediction in pixels.items():
                                depth.score(name, mode, 'EFT', step, area, row, box, raster, scale, prediction=prediction)
                        if mode == 'rectangular' and swap_refs:
                            swap_mode = 'latent_swap' if swapped else 'unswapped_control'
                            decoded = {name: decode(maps[name][:, :3]) for name in RGB_HEADS}
                            for ref, person, person_raster in swap_refs:
                                for name, points in decoded.items():
                                    rgb_swaps.add(name, swap_mode, ref, step, area, points, person['pose2d'], box,
                                                  support=joint_support)
                                for name, prediction in pixels.items():
                                    swaps.score(name, swap_mode, ref, step, area, person, box, person_raster, scale,
                                                prediction=prediction, common=body_support)
            if (index + 1) % 25 == 0:
                print('EVAL_COCO_EFT', index + 1, len(test), flush=True)
                write_json(root / 'evaluation_progress.json', dict(tested=index + 1, total=len(test)))
            check_training_memory(root / 'evaluation_memory.json', free, total, index + 1, persist=(index + 1 == len(test)))
    finally:
        hooks.close()
    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    pose2d, skel = root / 'prior_pose2d', root / 'prior_skel25d'
    rgb_refs = ('official', 'P2b', 'P2f')
    depth_refs = ('S25a', 'S25b', 'kp25d_v2')
    rgb_rows = archived_rows(pose2d, 'coco_sparse_mse.csv', rgb_refs, POSE2D_BATCH)
    rgb_rows += archived_rows(skel, 'coco_sparse_mse.csv', ('S25b',), SKEL_BATCH)
    rgb_rows += [dict(row, source_batch=root.name) for row in rgb.rows(maps=True)]
    depth_rows = archived_rows(skel, 'coco_depth.csv', depth_refs, SKEL_BATCH)
    depth_rows += [dict(row, source_batch=root.name) for row in depth.rows()]
    rgb_swap_rows = archived_rows(pose2d, 'latent_swap_joint_pixels.csv', rgb_refs, POSE2D_BATCH)
    rgb_swap_rows += archived_rows(skel, 'latent_swap_rgb.csv', ('S25b',), SKEL_BATCH)
    rgb_swap_rows += [dict(row, source_batch=root.name) for row in rgb_swaps.rows(maps=False)]
    depth_swap_rows = archived_rows(skel, 'latent_swap_depth.csv', depth_refs, SKEL_BATCH)
    depth_swap_rows += [dict(row, source_batch=root.name) for row in swaps.rows()]
    write_csv(out / 'coco_sparse_mse.csv', rgb_rows)
    write_csv(out / 'coco_depth.csv', depth_rows)
    write_csv(out / 'latent_swap_depth.csv', depth_swap_rows)
    write_csv(out / 'latent_swap_rgb.csv', rgb_swap_rows)
    write_csv(out / 'latent_swap_donor_preference.csv', [
        *swap_preference(rgb_swap_rows, 'mean_px'), *swap_preference(depth_swap_rows, 'mean')])
    write_csv(out / 'latent_swap_pairs.csv', [pair for _, _, pair in pairs.values()])
    write_json(out / 'coco_protocol.json', dict(
        people=len(test), steps=list(SCORE_STEPS), masks=distribution, test_sha256=manifest['sha256']['test.json'],
        feature_dtype='float32', swap_recipients=len(pairs), rgb_loss='archived P2b sparse MSE convention',
        pixel_depth='foreground L1 in kp25d canvas units by covered bone/joint visibility',
        bone_depth='EFT XY and predicted Z on the 12 shared OpenPose body edges, hidden distal joint',
        swap='same noise, recipient conditioning, rectangular latent replacement, endpoints on both canvases',
        body_edges=BODY_LINKS.tolist()))
    write_json(root / 'evaluation_complete.json', dict(people=len(test), swap_recipients=len(pairs)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    evaluate(parser.parse_args().batch.resolve())
