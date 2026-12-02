"""Paired COCO EFT evaluation of official Spatial, P2b and P2f."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

import numpy as np
import torch

from prepare_bone3d_data import PROJECT
sys.path.insert(0, str(PROJECT))

from train_readout_pose2d import cap_memory, target_tensor
from common import write_csv, write_json
from evaluate_bone3d import donor_match, swap_latents
from evaluate_kp25d_v2 import test_masks
from kp25d_data import TRAIN_FILES, checked_source, load_coco_test
from model import load_head
from pose2d_data import FULL_BOX, load_projections, on_canvas
from prepare_bone3d_data import SEED, SIZE, area_bin, box_area, hidden_bones
from probe_readout_skeleton import parse_pose
from readout_pose2d import GRID, HEADS, sparse_loss, verify_checkpoint
from train_readout_bone3d import SCORE_STEPS, clean_canvas, load_dataset, load_pipeline, pixel_mask
from train_readout_kp25d_v2 import KP25DV2Extractor


def under_box(points, box):
    return on_canvas(points) & ((points >= box[:2]) & (points < box[2:])).all(axis=-1)


def decode(prediction):
    rgb = (prediction[0].movedim(0, -1).float().cpu().numpy() + .5).clip(0, 1)
    lookup, _, _ = parse_pose(rgb)
    return (lookup + .5) * (SIZE / GRID)


class Metrics:
    def __init__(self):
        self.maps = defaultdict(lambda: [0., 0])
        self.joints = defaultdict(lambda: [0., 0, 0])

    def add(self, head, mode, reference, step, area, points, truth, box, *, mse=None, support=None):
        error = np.linalg.norm(points - truth, axis=-1)
        valid = np.isfinite(error)
        on_screen = on_canvas(truth)
        hidden = under_box(truth, box)
        select = (('visible', on_screen & ~hidden), ('hidden', hidden))
        for region in ('all_areas', area):
            key = (head, mode, reference, step, region)
            if mse is not None:
                self.maps[key][0] += mse
                self.maps[key][1] += 1
            for section, desired in select:
                if support is not None:
                    desired &= support
                measured = desired & valid
                totals = self.joints[(*key, section)]
                totals[0] += float(error[measured].sum())
                totals[1] += int(measured.sum())
                totals[2] += int(desired.sum())

    def rows(self, *, maps):
        keys = ('head', 'input', 'reference', 'step', 'area_bin')
        if maps:
            return [dict(zip(keys, key), sparse_mse=error / count, people=count)
                    for key, (error, count) in sorted(self.maps.items())]
        return [dict(zip((*keys, 'scope'), key), mean_px=error / detected if detected else None,
                     detected=detected, eligible=eligible, recall=detected / eligible if eligible else None)
                for key, (error, detected, eligible) in sorted(self.joints.items())]


def match_swaps(test, selected, masks):
    rng = np.random.default_rng(SEED + 54)
    image_ids = np.array([row['image_id'] for row in test])
    all_uv = np.array([row['label']['uv'] for row in test])
    all_pose = np.array([row['pose2d'] for row in test])
    pairs = {}
    for index, row in enumerate(test):
        if row['sample_id'] not in selected:
            continue
        pair = dict(recipient=row['sample_id'], donor=None, status='no_feasible_rectangle')
        partner, support = None, None
        if masks[index] is not None:
            box, _ = masks[index]
            latent_box = tuple(8 * ((int(coord) + 7) // 8) for coord in box)
            bones = hidden_bones(all_uv, box) & hidden_bones(all_uv, latent_box)
            partner, common = donor_match(index, bones, bones[index], rng, different_image=image_ids != row['image_id'])
            pair.update(box=list(box), latent_box=list(latent_box), status='no_donor')
            if partner is not None:
                support = under_box(all_pose[index], box) & under_box(all_pose[partner], box)
                support &= under_box(all_pose[index], latent_box) & under_box(all_pose[partner], latent_box)
                pair.update(donor=test[partner]['sample_id'], status='matched',
                            common_hidden_bones=int(common.sum()), common_hidden_joints=int(support.sum()))
        pairs[index] = (partner, support, pair)
    return pairs


@torch.no_grad()
def evaluate(root):
    names = (*TRAIN_FILES, 'test.json')
    source, manifest = checked_source(root, names)
    data, train, val = load_dataset(source)
    test, swap_ids = load_coco_test(source, data, train, val)
    load_projections(root, 'test', test)
    masks = test_masks(test)
    pairs = match_swaps(test, swap_ids, masks)
    cap_memory()
    pipe, official = load_pipeline(root)
    models = {}
    models['official'], hooks, official_spec = load_head(official, pipe)
    expected = manifest['sha256']
    try:
        training_config = None
        for variant in HEADS:
            path = root / variant / 'best.pt'
            saved = verify_checkpoint(path, official, pipe.unet, variant)
            if saved['config']['training_sha256'] != {name: expected[name] for name in TRAIN_FILES}:
                raise ValueError(f'{variant} used different training data')
            if training_config is not None and saved['config'] != training_config:
                raise ValueError('Training configurations differ between the two Pose2D heads')
            training_config = saved['config']
            models[variant], _, _ = load_head(path, pipe, shared_hooks=hooks)
        if not official_spec['use_emb']:
            raise ValueError('Expected time-conditioned official RGB readout')
        extractor = KP25DV2Extractor(pipe, hooks)
        scores, swaps, distribution = Metrics(), Metrics(), Counter()
        black_pixels = pixel_mask(FULL_BOX)
        for index, (row, rectangle) in enumerate(zip(test, masks)):
            clean = clean_canvas(row)
            truth = row['pose2d']
            target = target_tensor(truth).to(extractor.device)
            seed = SEED + 20000 + index
            z, noise, black_mask, black_condition = extractor.latents(clean, black_pixels, seed)
            inputs = [('all_black', FULL_BOX, black_mask, black_condition)]
            partner, support, _ = pairs.get(index, (None, None, None))
            donor = None
            if rectangle is not None:
                box, _ = rectangle
                hole = pixel_mask(box)
                _, _, mask, condition = extractor.latents(clean, hole, seed)
                inputs.append(('rectangular', box, mask, condition))
                if partner is not None:
                    donor, _, _, _ = extractor.latents(clean_canvas(test[partner]), hole, seed + 100000)
            for mode, box, mask, condition in inputs:
                area = area_bin(box_area(box))
                distribution[f'{mode}/{area}'] += 1
                for step in SCORE_STEPS:
                    original = extractor.noisy(z, noise, step)
                    features = extractor.features(original, step, mask, condition)
                    for name, model in models.items():
                        predicted = model(*features)
                        points = decode(predicted)
                        scores.add(name, mode, 'EFT', step, area, points, truth, box,
                                   mse=float(sparse_loss(predicted, target)))
                        if mode == 'rectangular' and donor is not None:
                            for ref, pose in (('recipient', truth), ('donor', test[partner]['pose2d'])):
                                swaps.add(name, 'unswapped_control', ref, step, area, points, pose, box,
                                          support=support)
                    del features
                    if mode == 'rectangular' and donor is not None:
                        replacement = swap_latents(original, extractor.noisy(donor, noise, step), mask)
                        features = extractor.features(replacement, step, mask, condition)
                        for name, model in models.items():
                            points = decode(model(*features))
                            for ref, pose in (('recipient', truth), ('donor', test[partner]['pose2d'])):
                                swaps.add(name, 'latent_swap', ref, step, area, points, pose, box,
                                          support=support)
                        del features
            if (index + 1) % 25 == 0:
                print('EVAL_COCO_EFT', index + 1, len(test), flush=True)
                write_json(root / 'evaluation_progress.json', dict(tested=index + 1, total=len(test)))
        out = root / 'analysis'
        out.mkdir(exist_ok=True)
        write_csv(out / 'coco_sparse_mse.csv', scores.rows(maps=True))
        write_csv(out / 'coco_joint_pixels.csv', scores.rows(maps=False))
        write_csv(out / 'latent_swap_joint_pixels.csv', swaps.rows(maps=False))
        pair_rows = [pair for _, _, pair in pairs.values()]
        write_csv(out / 'latent_swap_pairs.csv', pair_rows)
        write_json(out / 'coco_protocol.json', dict(
            people=len(test), steps=list(SCORE_STEPS), masks=distribution,
            test_sha256=expected['test.json'], swap_recipients=len(pairs),
            swap_status=Counter(pair['status'] for pair in pair_rows), feature_dtype='float32',
            parser='probe_readout_skeleton.parse_pose: hue bands and OpenPose tree; 128-grid pixel centers x8',
            joint_error='Mean Euclidean pixels for detected on-canvas joints, with coverage per scope',
            swap='Same Euler epsilon for donor/recipient, recipient conditioning preserved; common hidden joints',
            sparse_mse='Mean per-person sparse MSE with foreground/background split by RGB channel value',
            peak_reserved_bytes=torch.cuda.max_memory_reserved()))
    finally:
        hooks.close()
    write_json(root / 'evaluation_complete.json', dict(people=len(test), heads=list(models)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    evaluate(parser.parse_args().batch.resolve())
