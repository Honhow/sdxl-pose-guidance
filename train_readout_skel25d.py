"""Train S25a or S25b using the P2b input and optimization protocol."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from common import digest, read_json, write_json
from kp25d_data import TRAIN_FILES, checked_source
from model import Features
from prepare_bone3d_data import SEED, area_bin, box_area, mixed_box
from readout_pose2d import foreground, head_config, make_head
from readout_skel25d import CHANNELS, FORMAT, batch_sparse_weights, channel_sparse_loss, raster_depth, training_config
from skel25d_data import augmented_sample, load_depth_labels
from train_readout_bone3d import (BATCH, LEARNING_RATE, SCORE_STEPS, STEPS, UPDATES, VALIDATE_EVERY,
                                 clean_canvas, load_dataset, save_checkpoint)
from train_readout_kp25d_v2 import KP25DV2Extractor, check_training_memory, load_training_pipeline
from train_readout_pose2d import LR_MILESTONES, batches, cap_memory, read_features, target_tensor


def labels(variant, xy, z, scale):
    depth, support, _ = raster_depth(xy, z, scale)
    depth, support = torch.from_numpy(depth)[None, None], torch.from_numpy(support)[None, None]
    if variant == 'S25a':
        return depth, support
    rgb = target_tensor(xy)
    return torch.cat((rgb, depth), dim=1), torch.cat((foreground(rgb), support), dim=1)


@torch.no_grad()
def validate(extractor, head, variant, rows, black_probability, scale):
    head.eval()
    rng = np.random.default_rng(SEED + 1)
    totals, counts = Counter(), Counter()
    for index, row in enumerate(rows):
        box, mode = mixed_box(row, rng, black_probability)
        step = SCORE_STEPS[index % len(SCORE_STEPS)]
        prediction = head(*read_features(extractor, clean_canvas(row), box, step, SEED + index))
        target, ink = labels(variant, row['pose2d'], row['openpose_depth'], scale)
        weights = batch_sparse_weights([(target, ink)]).to(extractor.device)
        loss = float(channel_sparse_loss(prediction, target.to(extractor.device), ink.to(extractor.device), weights).mean())
        if not np.isfinite(loss):
            raise ValueError(f'Nonfinite validation loss for {variant}, row {index}')
        for key in ('all', 'all_black' if mode == 'all_black' else 'rectangular'):
            totals[key] += loss
            counts[key] += 1
    return {key: totals[key] / count for key, count in counts.items()}


def check_protocol(root, manifest, pipe, official):
    prior = read_json(root / 'P2b_config.json')
    config = prior['config']
    expected = head_config(official, pipe.unet)
    expected.update(updates=UPDATES, batch=BATCH, lr=LEARNING_RATE, lr_milestones=list(LR_MILESTONES),
                    validate_every=VALIDATE_EVERY, seed=SEED, optimizer='AdamW', weight_decay=0., lr_gamma=.1,
                    training_unet_dtype='float16', head_dtype='float32', initialization='random',
                    training_sha256={name: manifest['sha256'][name] for name in TRAIN_FILES},
                    projected_label_sha256={key: digest(root / 'labels' / f'{key}.json') for key in ('train', 'validation')},
                    euler_timesteps=pipe.scheduler.timesteps.cpu().tolist())
    if (prior['variant'] != 'P2b' or prior['full_black_probability'] != .3
            or any(config.get(key) != value for key, value in expected.items())):
        raise ValueError('Training source or settings differ from P2b')
    return config


def train(root, variant):
    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU')
    out = root / variant
    out.mkdir(exist_ok=True)
    source, manifest = checked_source(root, TRAIN_FILES)
    data, rows, val = load_dataset(source)
    if (len(rows), len(val)) != (19046, 1000):
        raise ValueError('Unexpected P2b split size')
    calibration = read_json(root / 'depth_config.json')
    if (calibration['split'] != 'train' or calibration['training_sha256'] != manifest['sha256']['train.json']
            or any(digest(root / 'labels' / f'{split}_depth.json') != calibration[f'{split}_depth_sha256']
                   for split in ('train', 'validation'))):
        raise ValueError('Unpinned depth calibration data')
    load_depth_labels(root, 'train', rows)
    load_depth_labels(root, 'validation', val)
    scale = calibration['scale']
    black_probability = data['feasible_full_black_probability']
    free, total = cap_memory()
    pipe, official = load_training_pipeline(root)
    before = digest(official)
    config = training_config(check_protocol(root, manifest, pipe, official), variant)
    metadata = dict(format=FORMAT, config=config, variant=variant, depth=calibration,
                    full_black_probability=.3, loss='mean of equally weighted per-channel sparse MSEs')
    write_json(out / 'config.json', metadata)
    hooks = Features(pipe.unet, config['idxs'])
    try:
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('P2b hook dimensions differ')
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
                clean, pose, depth, box, mode = augmented_sample(row, mask_rng, motion_rng, black_probability['train'])
                distribution[f'{mode}/{area_bin(box_area(box))}'] += 1
                samples.append((clean, box, labels(variant, pose, depth, scale)))
            weights = batch_sparse_weights([label for _, _, label in samples]).to(extractor.device)
            total_loss = 0.
            lr = optimizer.param_groups[0]['lr']
            for clean, box, (target, ink) in samples:
                timestep, seed = int(noise_rng.integers(1, STEPS + 1)), int(noise_rng.integers(2**31))
                prediction = head(*read_features(extractor, clean, box, timestep, seed))
                loss = channel_sparse_loss(prediction, target.to(extractor.device), ink.to(extractor.device), weights).mean()
                if not torch.isfinite(loss):
                    raise ValueError(f'Nonfinite {variant} loss at update {step}')
                loss.backward()
                total_loss += float(loss.detach())
                del prediction, loss
            optimizer.step()
            schedule.step()
            check_training_memory(out / 'memory.json', free, total, step, persist=(step == 2))
            if step == 1 or step % 25 == 0:
                print(variant, step, total_loss, 'lr', lr, flush=True)
                write_json(out / 'progress.json', dict(stage='training', step=step, total=UPDATES, loss=total_loss, lr=lr))
            if step % VALIDATE_EVERY == 0:
                optimizer.zero_grad(set_to_none=True)
                write_json(out / 'progress.json', dict(stage='validation', step=step, total=UPDATES))
                result = dict(step=step, **validate(extractor, head, variant, val, black_probability['validation'], scale))
                check_training_memory(out / 'memory.json', free, total, step, persist=True)
                history.append(result)
                if best is None or result['all'] < best['all']:
                    best = result
                    save_checkpoint(out / 'best.pt', dict(metadata, best=best, aggregation_network=head.state_dict()))
                write_json(out / 'metrics.json', dict(best=best, history=history, mask_distribution=distribution))
                head.train()
    finally:
        hooks.close()
        after = digest(official)
        write_json(out / 'official_head_hashes.json', dict(before=before, after=after, unchanged=before == after))
        if before != after:
            raise RuntimeError('Official 2D checkpoint hash changed during training')
    write_json(out / 'complete.json', dict(updates=UPDATES, best=best, checkpoint_sha256=digest(out / 'best.pt')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('variant', choices=CHANNELS)
    args = parser.parse_args()
    train(args.batch.resolve(), args.variant)
