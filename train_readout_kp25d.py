"""Train the SMPL 2.5D head on the pinned Bone3D MPII/LSPet EFT splits."""

import argparse
from collections import Counter
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

PROJECT = Path(__file__).resolve().parent
sys.path[:0] = [str(PROJECT / 'runtime'), str(PROJECT.parent), str(PROJECT.parent / 'workstation')]
from common import digest, read_json, write_json
from kp25d_data import TRAIN_FILES, checked_source, eft_points, hidden_joints
from model import Features
from prepare_bone3d_data import CASES, SEED, area_bin, box_area, mixed_box
from readout_kp25d import KP25DHead, bone_directions, inpaint_features, kp25d_config, kp25d_loss
from train_readout_bone3d import (BATCH, HIDDEN_WEIGHT, LEARNING_RATE, STEPS, UPDATES, VALIDATE_EVERY,
                                 Extractor, load_dataset, load_pipeline, observe, save_checkpoint, validation)


class KP25DExtractor(Extractor):
    @torch.no_grad()
    def features(self, latent, step, mask, masked, context=None, extra=None):
        if not 1 <= step <= STEPS:
            raise ValueError(f'Invalid Euler step: {step}')
        scheduler = self.pipe.scheduler
        scheduler._step_index = None
        time = scheduler.timesteps[step - 1]
        return inpaint_features(self.pipe, self.hooks, latent, time, mask, masked,
                                self.context if context is None else context,
                                self.extra if extra is None else extra)


class DirectionReadout(nn.Module):
    def __init__(self, head):
        super().__init__()
        self.head = head

    def forward(self, features, embedding):
        return bone_directions(self.head.decode(self.head(features, embedding)))


def train(root):
    source, manifest = checked_source(root, TRAIN_FILES)
    data, rows, val = load_dataset(source)
    training_hashes = {name: manifest['sha256'][name] for name in TRAIN_FILES}
    black_probability = data['feasible_full_black_probability']
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED + 2)
    pipe, official_path = load_pipeline(root)
    expected = read_json(source / 'cases' / CASES[0] / 'reference.json')['spatial_sha256']
    if digest(official_path) != expected:
        raise ValueError('The official RGB Spatial checkpoint differs from generation')
    config = kp25d_config(official_path, pipe.unet)
    hooks = Features(pipe.unet, config['idxs'])
    try:
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('Official Spatial dimensions differ from the inpainting U-Net')
        extractor = KP25DExtractor(pipe, hooks)
        head = KP25DHead(config, extractor.device)
        readout = DirectionReadout(head)
        optimizer = torch.optim.AdamW(head.parameters(), lr=LEARNING_RATE, weight_decay=0.)
        constant = F.normalize(torch.tensor([row['label']['directions'] for row in rows],
                                             device=extractor.device, dtype=torch.float32).mean(0), dim=-1)[None]
        if not torch.allclose(constant.norm(dim=-1), torch.ones_like(constant[..., 0]), atol=1e-5):
            raise ValueError('A fixed-pose bone has no mean direction')
        config.update(steps=UPDATES, batch=BATCH, unet_microbatch=1, validate_every=VALIDATE_EVERY,
                      train_count=len(rows), validation_count=len(val), optimizer='AdamW', lr=LEARNING_RATE,
                      weight_decay=0., hidden_weight=HIDDEN_WEIGHT, noise='uniform Euler steps 1-100',
                      euler_timesteps=pipe.scheduler.timesteps.cpu().tolist(), prompt='', dtype='float32',
                      best_metric='rectangular_hidden', seed=SEED, initialization='random',
                      full_black_probability=data['full_black_probability'],
                      supervision=data['label_source'], training_source=str(source), training_sha256=training_hashes)
        progress = root / 'training_progress.json'
        write_json(root / 'kp25d_config.json', config)
        history, best, distributions = [], None, Counter()
        order = iter(())
        for step in range(1, UPDATES + 1):
            optimizer.zero_grad(set_to_none=True)
            total = 0.
            for _ in range(BATCH):
                index = next(order, None)
                if index is None:
                    order = iter(rng.permutation(len(rows)))
                    index = next(order)
                row = rows[index]
                box, mode = mixed_box(row, rng, black_probability['train'])
                distributions[f'{mode}/{area_bin(box_area(box))}'] += 1
                diffusion_step = int(rng.integers(1, STEPS + 1))
                points = torch.as_tensor(eft_points(row), device=extractor.device, dtype=torch.float32)[None]
                hidden = torch.as_tensor(hidden_joints(row['label']['uv'], box), device=extractor.device)[None]
                maps = head(*observe(extractor, row, box, diffusion_step, rng.integers(2**31)))
                loss = kp25d_loss(maps, points, hidden, config)
                if not torch.isfinite(loss):
                    raise RuntimeError(f'Nonfinite heatmap and depth loss at update {step}')
                (loss / BATCH).backward()
                total += float(loss.detach())
            optimizer.step()
            if step == 1 or step % 25 == 0:
                print('TRAIN', step, total / BATCH, flush=True)
                write_json(progress, dict(stage='training', step=step, total=UPDATES, loss=total / BATCH))
            if step % VALIDATE_EVERY == 0:
                write_json(progress, dict(stage='validation', step=step, total=UPDATES))
                result = dict(step=step, **validation(extractor, readout, val, constant, black_probability['validation']))
                readout.train()
                history.append(result)
                print('VALIDATION', result, flush=True)
                if best is None or result['rectangular_hidden'] < best['rectangular_hidden']:
                    best = result
                    save_checkpoint(root / 'kp25d_best.pt', dict(config=config, head=head.state_dict(),
                                                                 fixed_pose=constant.cpu(), best=best))
                write_json(root / 'training_metrics.json', dict(best=best, history=history))
                write_json(root / 'training_box_distribution.json',
                           dict(updates=step, samples=step * BATCH, distribution=distributions))
        write_json(progress, dict(stage='trained', step=UPDATES, total=UPDATES, best=best))
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    args = parser.parse_args()
    train(args.batch.resolve())
