"""Train either RGB Pose2D head on frozen FP16 SDXL Inpainting features."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from train_readout_kp25d_v2 import KP25DV2Extractor, check_training_memory, load_training_pipeline
from common import digest, read_json, write_json
from kp25d_data import TRAIN_FILES, checked_source
from model import Features
from pose2d_data import augmented_pose_sample, load_projections, pose_raster, training_box
from prepare_bone3d_data import CASES, SEED, area_bin, box_area, mixed_box
from readout_pose2d import HEADS, foreground, head_config, make_head, sparse_loss, sparse_sums, sparse_weights
from train_readout_bone3d import (BATCH, LEARNING_RATE, SCORE_STEPS, STEPS, UPDATES, VALIDATE_EVERY,
                                 clean_canvas, load_dataset, pixel_mask, save_checkpoint)

LR_MILESTONES = (7000, 9000)
MEMORY_LIMIT_BYTES = 30_000_000_000
# Leave room for the CUDA context and allocations outside the PyTorch pool.
ALLOCATOR_LIMIT_BYTES = 28_000_000_000


def cap_memory():
    free, total = torch.cuda.mem_get_info()
    torch.cuda.set_per_process_memory_fraction(min(.98, ALLOCATOR_LIMIT_BYTES / total))
    torch.cuda.reset_peak_memory_stats()
    return free, total


def target_tensor(points):
    return torch.from_numpy(pose_raster(points)).permute(2, 0, 1).contiguous()[None] - .5


def read_features(extractor, clean, box, step, seed):
    z, noise, mask, condition = extractor.latents(clean, pixel_mask(box), seed)
    return extractor.features(extractor.noisy(z, noise, step), step, mask, condition)


@torch.no_grad()
def validate(extractor, head, rows, black_probability):
    # The held-out mixed-mask protocol is shared by both variants.
    head.eval()
    rng = np.random.default_rng(SEED + 1)
    totals, counts = Counter(), Counter()
    for index, row in enumerate(rows):
        box, mode = mixed_box(row, rng, black_probability)
        step = SCORE_STEPS[index % len(SCORE_STEPS)]
        features = read_features(extractor, clean_canvas(row), box, step, SEED + index)
        target = target_tensor(row['pose2d']).to(extractor.device)
        loss = float(sparse_loss(head(*features), target))
        for key in ('all', 'all_black' if mode == 'all_black' else 'rectangular'):
            totals[key] += loss
            counts[key] += 1
    return {key: totals[key] / count for key, count in counts.items()}


def batches(rows, steps, rng):
    order = iter(())
    for _ in range(steps):
        batch = []
        for _ in range(BATCH):
            index = next(order, None)
            if index is None:
                order = iter(rng.permutation(len(rows)))
                index = next(order)
            batch.append(rows[index])
        yield batch


def train(root, variant):
    out = root / variant
    out.mkdir(exist_ok=True)
    source, manifest = checked_source(root, TRAIN_FILES)
    data, rows, val = load_dataset(source)
    if (len(rows), len(val)) != (19046, 1000):
        raise ValueError('Unexpected training or validation split size')
    load_projections(root, 'train', rows)
    load_projections(root, 'validation', val)
    black_probability = data['feasible_full_black_probability']
    free, total = cap_memory()
    pipe, official = load_training_pipeline(root)
    config = head_config(official, pipe.unet)
    if config['spatial_sha256'] != read_json(source / 'cases' / CASES[0] / 'reference.json')['spatial_sha256']:
        raise ValueError('Official Spatial head differs from the pinned experiment')
    config.update(updates=UPDATES, batch=BATCH, lr=LEARNING_RATE, lr_milestones=list(LR_MILESTONES),
                  validate_every=VALIDATE_EVERY, seed=SEED, training_unet_dtype='float16', head_dtype='float32',
                  initialization='random', optimizer='AdamW', weight_decay=0., lr_gamma=.1,
                  training_sha256={name: manifest['sha256'][name] for name in TRAIN_FILES},
                  projected_label_sha256={name: digest(root / 'labels' / f'{name}.json')
                                          for name in ('train', 'validation')},
                  validation_input='shared pinned 70/30 mask rule', validation_metric='mean sparse MSE',
                  euler_timesteps=pipe.scheduler.timesteps.cpu().tolist(), max_memory_bytes=MEMORY_LIMIT_BYTES)
    write_json(out / 'config.json', dict(config=config, variant=variant,
                                        full_black_probability=1. if variant == 'P2f' else .3))
    hooks = Features(pipe.unet, config['idxs'])
    try:
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('Official and inpainting U-Net hook dimensions differ')
        extractor = KP25DV2Extractor(pipe, hooks)
        torch.manual_seed(SEED)
        head = make_head(config, extractor.device)
        optimizer = torch.optim.AdamW(head.parameters(), lr=LEARNING_RATE, weight_decay=0.)
        schedule = torch.optim.lr_scheduler.MultiStepLR(optimizer, milestones=LR_MILESTONES, gamma=.1)
        order_rng, motion_rng, mask_rng, noise_rng = [np.random.default_rng(SEED + offset) for offset in range(2, 6)]
        history, best, distribution = [], None, Counter()
        for step, batch in enumerate(batches(rows, UPDATES, order_rng), 1):
            optimizer.zero_grad(set_to_none=True)
            samples = []
            for row in batch:
                clean, pose, box, mode = augmented_pose_sample(row, mask_rng, motion_rng,
                                                                 black_probability['train'])
                box = training_box(variant, box)
                distribution[f'{mode if variant == "P2b" else "all_black"}/{area_bin(box_area(box))}'] += 1
                samples.append((clean, box, target_tensor(pose)))
            ink = sum(int(foreground(target).sum()) for _, _, target in samples)
            pixels = sum(target.numel() for _, _, target in samples)
            weights = sparse_weights(ink, pixels - ink)
            total_loss = 0.
            lr = optimizer.param_groups[0]['lr']
            for clean, box, target in samples:
                timestep, seed = int(noise_rng.integers(1, STEPS + 1)), int(noise_rng.integers(2**31))
                prediction = head(*read_features(extractor, clean, box, timestep, seed))
                parts = sparse_sums(prediction, target.to(extractor.device))
                loss = sum(value * weight for value, weight in zip(parts, weights))
                if not torch.isfinite(loss):
                    raise ValueError(f'Nonfinite {variant} loss at update {step}')
                loss.backward()
                total_loss += float(loss.detach())
                del prediction, loss, parts
            optimizer.step()
            schedule.step()
            check_training_memory(out / 'memory.json', free, total, step, persist=(step == 2))
            if step == 1 or step % 25 == 0:
                print(variant, step, total_loss, 'lr', lr, flush=True)
                write_json(out / 'progress.json', dict(stage='training', step=step, total=UPDATES, loss=total_loss, lr=lr))
            if step % VALIDATE_EVERY == 0:
                optimizer.zero_grad(set_to_none=True)
                write_json(out / 'progress.json', dict(stage='validation', step=step, total=UPDATES))
                result = dict(step=step, **validate(extractor, head, val, black_probability['validation']))
                check_training_memory(out / 'memory.json', free, total, step, persist=True)
                history.append(result)
                if best is None or result['all'] < best['all']:
                    best = result
                    save_checkpoint(out / 'best.pt', dict(config=config, variant=variant, best=best,
                                                          aggregation_network=head.state_dict()))
                write_json(out / 'metrics.json', dict(best=best, history=history, mask_distribution=distribution))
                head.train()
        write_json(out / 'complete.json', dict(updates=UPDATES, best=best))
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('variant', choices=HEADS)
    args = parser.parse_args()
    train(args.batch.resolve(), args.variant)
