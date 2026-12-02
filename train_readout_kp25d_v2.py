"""Train the v2 SMPL 2.5D head with a frozen FP16 inpainting U-Net."""

import argparse
from collections import Counter
import math
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn import functional as F

PROJECT = Path(__file__).resolve().parent
sys.path[:0] = [str(PROJECT / 'runtime'), str(PROJECT.parent), str(PROJECT.parent / 'workstation')]
from common import digest, read_json, write_json
from kp25d_data import TRAIN_FILES, checked_source, hidden_joints
from kp25d_v2_data import (EDGE_MARGIN, EDGE_PROBABILITY, FLIP_PROBABILITY, MAX_EDGE_CROP, MAX_EXPANSION,
                           MAX_ROTATION, MAX_SCALE_CHANGE, MIN_EXPANSION, RECTANGLE_ATTEMPTS, augmented_sample)
from model import Features
from prepare_bone3d_data import CASES, SEED, area_bin, box_area
from readout_kp25d_v2 import KP25DV2Head, inpaint_features, kp25d_v2_config, kp25d_v2_loss
from train_readout_bone3d import (BATCH, LEARNING_RATE, STEPS, VALIDATE_EVERY, Extractor, load_dataset,
                                 pixel_mask, save_checkpoint, validation)
from train_readout_kp25d import DirectionReadout

UPDATES = 20000
LR_MILESTONES = (14000, 18000)
MEMORY_MARGIN_MIB = 1024
MEMORY_LIMIT_BYTES = 30_000_000_000
MIB = 1024**2


class KP25DV2Extractor(Extractor):
    @torch.no_grad()
    def features(self, latent, step, mask, masked, context=None, extra=None):
        if not 1 <= step <= STEPS:
            raise ValueError(f'Invalid Euler step: {step}')
        scheduler = self.pipe.scheduler
        scheduler._step_index = None
        return inpaint_features(self.pipe, self.hooks, latent, scheduler.timesteps[step - 1], mask, masked,
                                self.context if context is None else context,
                                self.extra if extra is None else extra)


def train_sample(extractor, head, row, config, rng, augmentation_rng, black_probability):
    clean, points, uv, box, mode = augmented_sample(row, rng, augmentation_rng, black_probability)
    diffusion_step = int(rng.integers(1, STEPS + 1))
    seed = int(rng.integers(2**31))
    latent, noise, mask, masked = extractor.latents(clean, pixel_mask(box), seed)
    features, embedding = extractor.features(extractor.noisy(latent, noise, diffusion_step), diffusion_step,
                                             mask, masked)
    target = torch.as_tensor(points, device=extractor.device, dtype=torch.float32)[None]
    hidden = torch.as_tensor(hidden_joints(uv, box), device=extractor.device)[None]
    loss = kp25d_v2_loss(head(features, embedding), target, hidden, config)
    return loss, f'{mode}/{area_bin(box_area(box))}'


def check_training_memory(path, initial_free, total_memory, step, *, persist=False):
    peak_reserved = torch.cuda.max_memory_reserved()
    over_limit = peak_reserved > MEMORY_LIMIT_BYTES
    if not (persist or over_limit):
        return None
    free, _ = torch.cuda.mem_get_info()
    peak_allocated = torch.cuda.max_memory_allocated()
    measurement = dict(
        gpu=torch.cuda.get_device_name(), step=step, total_mib=total_memory // MIB,
        initial_free_mib=initial_free // MIB, free_at_measurement_mib=free // MIB,
        device_used_at_measurement_mib=(total_memory - free) // MIB,
        peak_allocated_bytes=peak_allocated, peak_allocated_mib=math.ceil(peak_allocated / MIB),
        peak_reserved_bytes=peak_reserved, peak_reserved_mib=math.ceil(peak_reserved / MIB),
        minimum_free_mib=math.ceil(peak_reserved / MIB) + MEMORY_MARGIN_MIB,
        limit_bytes=MEMORY_LIMIT_BYTES, over_limit=over_limit,
    )
    write_json(path, measurement)
    if over_limit:
        raise RuntimeError(f'FP16 reserved peak {peak_reserved:,} bytes exceeds the 30 GB limit; see {path.name}')
    return measurement


def train(root, *, probe=False):
    source, manifest = checked_source(root, TRAIN_FILES)
    data, rows, val = load_dataset(source)
    if (len(rows), len(val)) != (19046, 1000):
        raise ValueError('Unexpected pinned training or validation count')
    training_hashes = {name: manifest['sha256'][name] for name in TRAIN_FILES}
    black_probability = data['feasible_full_black_probability']
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED + 2)
    augmentation_rng = np.random.default_rng(SEED + 3)
    torch.cuda.reset_peak_memory_stats()
    initial_free, total_memory = torch.cuda.mem_get_info()
    peak_path = root / ('training_probe_memory.json' if probe else 'training_peak_memory.json')
    step = 0
    hooks = None
    try:
        pipe, official_path = load_training_pipeline(root)
        check_training_memory(peak_path, initial_free, total_memory, step)
        expected = read_json(source / 'cases' / CASES[0] / 'reference.json')['spatial_sha256']
        if digest(official_path) != expected:
            raise ValueError('The official RGB Spatial checkpoint differs from generation')
        config = kp25d_v2_config(official_path, pipe.unet)
        hooks = Features(pipe.unet, config['idxs'])
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('Official Spatial dimensions differ from the inpainting U-Net')
        extractor = KP25DV2Extractor(pipe, hooks)
        head = KP25DV2Head(config, extractor.device)
        readout = DirectionReadout(head)
        optimizer = torch.optim.AdamW(head.parameters(), lr=LEARNING_RATE, weight_decay=0.)
        scheduler = torch.optim.lr_scheduler.MultiStepLR(optimizer, milestones=LR_MILESTONES, gamma=.1)
        constant = F.normalize(torch.tensor([row['label']['directions'] for row in rows],
                                             device=extractor.device, dtype=torch.float32).mean(0), dim=-1)[None]
        if not torch.allclose(constant.norm(dim=-1), torch.ones_like(constant[..., 0]), atol=1e-5):
            raise ValueError('A fixed-pose bone has no mean direction')
        config.update(steps=UPDATES, batch=BATCH, unet_microbatch=1, validate_every=VALIDATE_EVERY,
                      train_count=len(rows), validation_count=len(val), optimizer='AdamW', lr=LEARNING_RATE,
                      lr_milestones=list(LR_MILESTONES), lr_gamma=.1, weight_decay=0.,
                      noise='uniform Euler steps 1-100', euler_timesteps=pipe.scheduler.timesteps.cpu().tolist(),
                      prompt='', train_unet_dtype='float16', validation_unet_dtype='float16',
                      evaluation_unet_dtype='float32', vae_dtype='float32', head_dtype='float32',
                      augmentation=dict(flip_probability=FLIP_PROBABILITY, rotation_deg=MAX_ROTATION,
                                        scale_change=MAX_SCALE_CHANGE, rectangle_attempts=RECTANGLE_ATTEMPTS,
                                        bbox_expansion=[MIN_EXPANSION, MAX_EXPANSION],
                                        edge_probability=EDGE_PROBABILITY, edge_margin=EDGE_MARGIN,
                                        max_edge_crop=MAX_EDGE_CROP, off_canvas_joint_supervision=False),
                      training_peak_limit_bytes=MEMORY_LIMIT_BYTES,
                      best_metric='rectangular_hidden', seed=SEED, initialization='random',
                      full_black_probability=data['full_black_probability'],
                      supervision=data['label_source'], training_source=str(source), training_sha256=training_hashes)
        progress = root / 'training_progress.json'
        if not probe:
            write_json(root / 'kp25d_v2_config.json', config)
        history, best, distributions = [], None, Counter()
        order = iter(())
        # Two updates measure both backward and the steady-state AdamW allocations.
        for step in range(1, (2 if probe else UPDATES) + 1):
            optimizer.zero_grad(set_to_none=True)
            total = 0.
            lr = optimizer.param_groups[0]['lr']
            for _ in range(BATCH):
                index = next(order, None)
                if index is None:
                    order = iter(rng.permutation(len(rows)))
                    index = next(order)
                loss, group = train_sample(extractor, head, rows[index], config, rng, augmentation_rng,
                                           black_probability['train'])
                if not torch.isfinite(loss):
                    raise RuntimeError(f'Nonfinite coordinate loss at update {step}')
                (loss / BATCH).backward()
                total += float(loss.detach())
                distributions[group] += 1
            optimizer.step()
            scheduler.step()
            measurement = check_training_memory(peak_path, initial_free, total_memory, step, persist=(step == 2))
            if step == 2:
                print('FP16_MEMORY', measurement, flush=True)
                if probe:
                    print(f"FP16_MIN_FREE_MIB {measurement['minimum_free_mib']}", flush=True)
                    return
                write_json(root / 'training_startup_memory.json', dict(
                    measurement, free_after_two_updates_mib=measurement['free_at_measurement_mib'],
                    device_used_after_two_updates_mib=measurement['device_used_at_measurement_mib'],
                ))
            if not probe and (step == 1 or step % 25 == 0):
                print('TRAIN', step, total / BATCH, 'lr', lr, flush=True)
                write_json(progress, dict(stage='training', step=step, total=UPDATES, loss=total / BATCH, lr=lr))
            if step % VALIDATE_EVERY == 0:
                optimizer.zero_grad(set_to_none=True)
                write_json(progress, dict(stage='validation', step=step, total=UPDATES))
                result = dict(step=step, **validation(extractor, readout, val, constant,
                                                     black_probability['validation']))
                check_training_memory(peak_path, initial_free, total_memory, step, persist=True)
                readout.train()
                history.append(result)
                print('VALIDATION', result, flush=True)
                if best is None or result['rectangular_hidden'] < best['rectangular_hidden']:
                    best = result
                    save_checkpoint(root / 'kp25d_v2_best.pt', dict(config=config, head=head.state_dict(),
                                                                    fixed_pose=constant.cpu(), best=best))
                write_json(root / 'training_metrics.json', dict(best=best, history=history))
                write_json(root / 'training_box_distribution.json',
                           dict(updates=step, samples=step * BATCH, distribution=distributions))
        write_json(progress, dict(stage='trained', step=UPDATES, total=UPDATES, best=best))
    except torch.cuda.OutOfMemoryError:
        check_training_memory(peak_path, initial_free, total_memory, step, persist=True)
        raise
    finally:
        if hooks is not None:
            hooks.close()


# The v1 loader is a public entry point and stays intact. Load the same snapshot
# without briefly allocating a full FP32 U-Net on the training GPU.
def load_training_pipeline(root):
    from diffusers import EulerDiscreteScheduler, StableDiffusionXLInpaintPipeline
    from hybrik_native import precision

    manifest = read_json(PROJECT / 'model_manifest.json')
    host = read_json(root / 'host.json')
    snapshot = Path(host['paths']['sdxl_snapshot'])
    if snapshot.name != manifest['model']['revision']:
        raise ValueError('Wrong generation SDXL inpainting snapshot revision')
    for relative, record in manifest['model']['files'].items():
        if digest(snapshot / relative) != record['sha256']:
            raise ValueError(f'Model hash mismatch: {relative}')
    precision(torch)
    pipe = StableDiffusionXLInpaintPipeline.from_pretrained(
        str(snapshot), torch_dtype=torch.float16, variant='fp16', use_safetensors=True,
        local_files_only=True, add_watermarker=False)
    pipe.unet.to(device='cuda', dtype=torch.float16).eval().requires_grad_(False)
    pipe.vae.to(device='cuda', dtype=torch.float32).eval().requires_grad_(False)
    for module in (pipe.text_encoder, pipe.text_encoder_2):
        module.to(device='cpu', dtype=torch.float32).eval().requires_grad_(False)
    if pipe.unet.config.in_channels != 9:
        raise ValueError('Generation snapshot must have a nine-channel inpainting U-Net')
    pipe.scheduler = EulerDiscreteScheduler.from_config(manifest['scheduler'])
    pipe.scheduler.set_timesteps(STEPS, device=pipe.unet.device)
    if len(pipe.scheduler.timesteps) != STEPS:
        raise ValueError('Unexpected Euler timetable length')
    return pipe, Path(host['paths']['spatial_head'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    try:
        train(args.batch.resolve(), probe=args.probe)
    except torch.cuda.OutOfMemoryError as exc:
        if not args.probe:
            raise
        print(f'FP16_PROBE_OOM {exc}', flush=True)
        sys.exit(75)
