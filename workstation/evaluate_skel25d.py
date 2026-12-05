"""Score paired FP32 COCO EFT predictions and the pinned 500-person latent swaps."""

import argparse
from collections import Counter, defaultdict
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
from readout_kp25d_v2 import load_kp25d_v2_head
from readout_pose2d import sparse_loss
from readout_skel25d import BODY_LINKS, CHANNELS, bone_errors, load_head as load_skel, openpose_depth, raster_depth, sample_depth
from skel25d_data import load_depth_labels
from train_readout_bone3d import SCORE_STEPS, clean_canvas, load_dataset, load_pipeline, pixel_mask
from train_readout_kp25d_v2 import KP25DV2Extractor, check_training_memory
from train_readout_pose2d import cap_memory, target_tensor


class DepthMetrics:
    def __init__(self):
        self.values = defaultdict(lambda: [0., 0, 0])

    def add(self, key, values, eligible):
        total = self.values[key]
        total[0] += float(values.sum())
        total[1] += int(values.size)
        total[2] += eligible

    def score(self, head, mode, reference, step, area, row, box, raster, scale, *, prediction=None,
              decoded=None, common=None):
        target, ink, owners = raster
        points, truth = row['pose2d'], row['openpose_depth']
        pred = sample_depth(prediction, points, ink) / scale if decoded is None else decoded
        angles, eligible = bone_errors(points, pred, truth, box, common)
        for area_bin_value in ('all_areas', area):
            key = (head, mode, reference, step, area_bin_value)
            self.add((*key, 'hidden_bone_deg'), angles, eligible)
            if prediction is not None and reference == 'EFT':
                is_hidden = under_box(points, box)[owners[ink]]
                error = np.abs(prediction[ink] - target[ink]) / scale
                for scope, selected in (('visible', ~is_hidden), ('hidden', is_hidden)):
                    pixels = error[selected]
                    self.add((*key, f'{scope}_foreground_l1_canvas'), pixels, int(pixels.size))

    def rows(self):
        keys = ('head', 'input', 'reference', 'step', 'area_bin', 'metric')
        return [dict(zip(keys, key), mean=total / count if count else None, measured=count, eligible=eligible)
                for key, (total, count, eligible) in sorted(self.values.items())]


def check_prior(root, source, distribution):
    archived = root / 'prior_pose2d'
    protocol = read_json(archived / 'coco_protocol.json')
    if (protocol['test_sha256'] != source or protocol['steps'] != list(SCORE_STEPS)
            or protocol['masks'] != distribution or protocol['people'] != 2000 or protocol['feature_dtype'] != 'float32'):
        raise ValueError('Archived RGB evaluation protocol differs from S25b')
    with (archived / 'coco_sparse_mse.csv').open(newline='', encoding='utf-8-sig') as file:
        rows = [dict(row, source_batch='readout_pose2d_20261129_063949_ws2') for row in csv.DictReader(file)
                if row['head'] in ('official', 'P2b')]
    if not rows or {row['head'] for row in rows} != {'official', 'P2b'}:
        raise ValueError('Expected both archived RGB comparisons')
    return rows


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
    prior = check_prior(root, manifest['sha256']['test.json'], distribution)
    free, total = cap_memory()
    pipe, official = load_pipeline(root)
    _, hooks, _ = load_head(official, pipe)
    try:
        heads = {}
        for name in CHANNELS:
            path = root / name / 'best.pt'
            if digest(path) != read_json(path.parent / 'complete.json')['checkpoint_sha256']:
                raise ValueError(f'Trained {name} checkpoint changed')
            heads[name] = load_skel(path, name, pipe, hooks, official, calibration)
        path = root / 'checkpoints/kp25d_v2.pt'
        if digest(path) != read_json(root / 'checkpoint_sources.json')['kp25d_v2']['sha256']:
            raise ValueError('kp25d v2 checkpoint differs from the pinned source')
        kp, _, _, _ = load_kp25d_v2_head(path, pipe, spatial_path=official, shared_hooks=hooks)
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
                        pred_z = openpose_depth(kp.decode(kp(*features))[0, :, 2].cpu().numpy())
                        del features
                        pixels = {name: value[0, -1].cpu().numpy() for name, value in maps.items()}
                        rgb_prediction = maps['S25b'][:, :3]
                        if not swapped:
                            rgb.add('S25b', mode, 'EFT', step, area, truth, truth, box,
                                    mse=float(sparse_loss(rgb_prediction, target)))
                            for name, prediction in pixels.items():
                                depth.score(name, mode, 'EFT', step, area, row, box, raster, scale, prediction=prediction)
                            depth.score('kp25d_v2', mode, 'EFT', step, area, row, box, raster, scale, decoded=pred_z)
                        if mode == 'rectangular' and swap_refs:
                            swap_mode = 'latent_swap' if swapped else 'unswapped_control'
                            points = decode(rgb_prediction)
                            for ref, person, person_raster in swap_refs:
                                rgb_swaps.add('S25b', swap_mode, ref, step, area, points, person['pose2d'], box,
                                              support=joint_support)
                                for name, prediction in pixels.items():
                                    swaps.score(name, swap_mode, ref, step, area, person, box, person_raster, scale,
                                                prediction=prediction, common=body_support)
                                swaps.score('kp25d_v2', swap_mode, ref, step, area, person, box, person_raster, scale,
                                            decoded=pred_z, common=body_support)
            if (index + 1) % 25 == 0:
                print('EVAL_COCO_EFT', index + 1, len(test), flush=True)
                write_json(root / 'evaluation_progress.json', dict(tested=index + 1, total=len(test)))
            check_training_memory(root / 'evaluation_memory.json', free, total, index + 1, persist=(index + 1 == len(test)))
    finally:
        hooks.close()
    out = root / 'analysis'
    out.mkdir(exist_ok=True)
    write_csv(out / 'coco_sparse_mse.csv', prior + [dict(row, source_batch=root.name) for row in rgb.rows(maps=True)])
    write_csv(out / 'coco_depth.csv', depth.rows())
    write_csv(out / 'latent_swap_depth.csv', swaps.rows())
    write_csv(out / 'latent_swap_rgb.csv', rgb_swaps.rows(maps=False))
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
