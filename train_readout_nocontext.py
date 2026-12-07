"""Train the skeleton-map heads on all-black Inpainting or whole-image base inputs."""

import argparse
from collections import Counter
from functools import partial
from pathlib import Path

import numpy as np
import torch

from train_readout_skel25d import check_protocol, labels
from common import digest, read_json, write_json
from kp25d_data import TRAIN_FILES, checked_source
from model import Features
from pose2d_data import FULL_BOX
from prepare_bone3d_data import SEED
from readout_kp25d_v2 import captured_features
from readout_nocontext import BASE_MODEL, FORMAT, HEADS, training_input
from readout_pose2d import head_config, make_head
from readout_skel25d import batch_sparse_weights, channel_sparse_loss, training_config
from skel25d_data import augmented_sample, load_depth_labels
from train_readout_bone3d import (LEARNING_RATE, PROJECT, SCORE_STEPS, STEPS, UPDATES, VALIDATE_EVERY,
                                 clean_canvas, load_dataset, save_checkpoint)
from train_readout_kp25d_v2 import KP25DV2Extractor, check_training_memory, load_training_pipeline
from train_readout_pose2d import LR_MILESTONES, batches, cap_memory, read_features


class BaseExtractor(KP25DV2Extractor):
    @torch.no_grad()
    def read(self, clean, step, seed):
        pipe = self.pipe
        clean_latent = pipe._encode_vae_image(self.rgb(clean), self.generator(seed))
        noise = torch.randn(clean_latent.shape, device=self.device, dtype=torch.float32,
                            generator=self.generator(seed ^ 0x5D74))
        timestep = pipe.scheduler.timesteps[step - 1]
        pipe.scheduler._step_index = None
        sample = pipe.scheduler.scale_model_input(self.noisy(clean_latent, noise, step), timestep)
        if sample.shape[1] != 4 or sample.dtype != torch.float32:
            raise ValueError('Expected a four-channel FP32 noisy latent before the base U-Net cast')
        self.hooks.clear()
        try:
            dtype = pipe.unet.dtype
            pipe.unet(sample.to(dtype), timestep, encoder_hidden_states=self.context.to(dtype),
                      added_cond_kwargs={key: value.to(dtype) for key, value in self.extra.items()},
                      return_dict=False)
            return captured_features(pipe, self.hooks, timestep)
        finally:
            self.hooks.clear()


def all_black_features(extractor, clean, step, seed):
    return read_features(extractor, clean, FULL_BOX, step, seed)


def load_base_pipeline(root):
    from diffusers import EulerDiscreteScheduler, StableDiffusionXLInpaintPipeline, UNet2DConditionModel
    from hybrik_native import precision

    receipt = read_json(root / 'base_snapshot.json')
    if receipt['repo'] != BASE_MODEL:
        raise ValueError('Unexpected base model repo')
    base = Path(receipt['path']) / 'unet'
    if digest(base / 'diffusion_pytorch_model.fp16.safetensors') != receipt['unet_sha256']:
        raise ValueError('SDXL base U-Net differs from the resolved snapshot')
    host = read_json(root / 'host.json')
    manifest = read_json(PROJECT / 'model_manifest.json')
    snapshot = Path(host['paths']['sdxl_snapshot'])
    if snapshot.name != manifest['model']['revision']:
        raise ValueError('Wrong pinned SDXL conditioning snapshot revision')
    for relative, record in manifest['model']['files'].items():
        if not relative.startswith('unet/') and digest(snapshot / relative) != record['sha256']:
            raise ValueError(f'Conditioning model hash mismatch: {relative}')
    precision(torch)
    load_options = dict(torch_dtype=torch.float16, variant='fp16', use_safetensors=True, local_files_only=True)
    unet = UNet2DConditionModel.from_pretrained(str(base), **load_options)
    # Keep the original VAE, tokenizers and text encoders. Only the U-Net receives a different input.
    pipe = StableDiffusionXLInpaintPipeline.from_pretrained(
        str(snapshot), unet=unet, **load_options,
        add_watermarker=False)
    pipe.unet.to(device='cuda', dtype=torch.float16).eval().requires_grad_(False)
    pipe.vae.to(device='cuda', dtype=torch.float32).eval().requires_grad_(False)
    for encoder in (pipe.text_encoder, pipe.text_encoder_2):
        encoder.to(device='cpu', dtype=torch.float32).eval().requires_grad_(False)
    if pipe.unet.config.in_channels != 4:
        raise ValueError('Expected the four-channel base U-Net')
    pipe.scheduler = EulerDiscreteScheduler.from_config(manifest['scheduler'])
    pipe.scheduler.set_timesteps(STEPS, device=pipe.unet.device)
    return pipe, Path(host['paths']['spatial_head'])


def verify_training_config(root, manifest, pipe, official, variant):
    family = HEADS[variant]
    prior = read_json(root / 'prior_skel25d' / f'{family}_config.json')
    rgb_reference = read_json(root / 'P2b_config.json')['config']
    if variant.endswith('F'):
        rgb_reference = check_protocol(root, manifest, pipe, official)
    else:
        actual = head_config(official, pipe.unet)
        actual.pop('model_snapshot')
        if (any(rgb_reference.get(key) != value for key, value in actual.items())
                or rgb_reference['euler_timesteps'] != pipe.scheduler.timesteps.cpu().tolist()):
            raise ValueError('Base hooks or Euler timetable differ from the official Inpainting readout')
    config = training_config(rgb_reference, family)
    if (config != prior['config']
            or config['training_sha256'] != {name: manifest['sha256'][name] for name in TRAIN_FILES}
            or config['projected_label_sha256'] != {name: digest(root / 'labels' / f'{name}.json')
                                                    for name in ('train', 'validation')}):
        raise ValueError('Training protocol differs from the archived skeleton-map head')
    return dict(config, validation_input=training_input(variant)['mode'])


@torch.no_grad()
def validate(read, device, head, family, rows, scale):
    head.eval()
    total = 0.
    for index, row in enumerate(rows):
        step = SCORE_STEPS[index % len(SCORE_STEPS)]
        prediction = head(*read(clean_canvas(row), step, SEED + index))
        target, ink = labels(family, row['pose2d'], row['openpose_depth'], scale)
        weights = batch_sparse_weights([(target, ink)]).to(device)
        loss = float(channel_sparse_loss(prediction, target.to(device), ink.to(device), weights).mean())
        if not np.isfinite(loss):
            raise ValueError(f'Nonfinite validation loss at row {index}')
        total += loss
    return total / len(rows)


def train(root, variant):
    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU')
    base = variant.endswith('B')
    family = HEADS[variant]
    out = root / variant
    out.mkdir(exist_ok=True)
    source, manifest = checked_source(root, TRAIN_FILES, source_override=root / 'training_source' if base else None)
    data, rows, val = load_dataset(source)
    if (len(rows), len(val)) != (19046, 1000):
        raise ValueError('Unexpected P2b split size')
    if base:
        from nocontext_transfer import image_at
        for row in (*rows, *val):
            row['source'] = str(image_at(root, row['source']))
    calibration = read_json(root / 'depth_config.json')
    if (calibration['split'] != 'train' or calibration['training_sha256'] != manifest['sha256']['train.json']
            or any(digest(root / 'labels' / f'{split}_depth.json') != calibration[f'{split}_depth_sha256']
                   for split in ('train', 'validation'))):
        raise ValueError('Unpinned depth calibration data')
    load_depth_labels(root, 'train', rows)
    load_depth_labels(root, 'validation', val)
    scale = calibration['scale']
    black_probability = data['feasible_full_black_probability']['train']
    free, total = cap_memory()
    pipe, official = (load_base_pipeline if base else load_training_pipeline)(root)
    before = digest(official)
    hooks = None
    try:
        config = verify_training_config(root, manifest, pipe, official, variant)
        base_snapshot = read_json(root / 'base_snapshot.json') if base else None
        metadata = dict(format=FORMAT, config=config, variant=variant, depth=calibration,
                        training_input=training_input(variant),
                        training_snapshot=base_snapshot['revision'] if base else config['model_snapshot'],
                        loss='mean of equally weighted per-channel sparse MSEs')
        if base:
            metadata['training_unet_sha256'] = base_snapshot['unet_sha256']
        write_json(out / 'config.json', metadata)
        hooks = Features(pipe.unet, config['idxs'])
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('Official hook dimensions differ')
        if base:
            read = BaseExtractor(pipe, hooks).read
        else:
            read = partial(all_black_features, KP25DV2Extractor(pipe, hooks))
        torch.manual_seed(SEED)
        head = make_head(config, pipe.unet.device)
        optimizer = torch.optim.AdamW(head.parameters(), lr=LEARNING_RATE, weight_decay=0.)
        schedule = torch.optim.lr_scheduler.MultiStepLR(optimizer, milestones=LR_MILESTONES, gamma=.1)
        order_rng, motion_rng, mask_rng, noise_rng = [np.random.default_rng(SEED + offset) for offset in range(2, 6)]
        history, best, distribution = [], None, Counter()
        for step, batch in enumerate(batches(rows, UPDATES, order_rng), 1):
            optimizer.zero_grad(set_to_none=True)
            samples = []
            for row in batch:
                # Preserve the frozen augmentation and its RNG stream from S25a/S25b.
                clean, pose, depth, _, _ = augmented_sample(row, mask_rng, motion_rng, black_probability)
                distribution[metadata['training_input']['mode']] += 1
                samples.append((clean, labels(family, pose, depth, scale)))
            weights = batch_sparse_weights([label for _, label in samples]).to(pipe.unet.device)
            total_loss = 0.
            lr = optimizer.param_groups[0]['lr']
            for clean, (target, ink) in samples:
                timestep, seed = int(noise_rng.integers(1, STEPS + 1)), int(noise_rng.integers(2**31))
                prediction = head(*read(clean, timestep, seed))
                loss = channel_sparse_loss(prediction, target.to(pipe.unet.device), ink.to(pipe.unet.device), weights).mean()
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
                score = validate(read, pipe.unet.device, head, family, val, scale)
                check_training_memory(out / 'memory.json', free, total, step, persist=True)
                result = dict(step=step, all=score, **{metadata['training_input']['mode']: score})
                history.append(result)
                if best is None or score < best['all']:
                    best = result
                    save_checkpoint(out / 'best.pt', dict(metadata, best=best, aggregation_network=head.state_dict()))
                write_json(out / 'metrics.json', dict(best=best, history=history, input_distribution=distribution))
                head.train()
    finally:
        if hooks is not None:
            hooks.close()
        after = digest(official)
        write_json(out / 'official_head_hashes.json', dict(before=before, after=after, unchanged=before == after))
        if before != after:
            raise RuntimeError('Official 2D checkpoint hash changed during training')
    write_json(out / 'complete.json', dict(updates=UPDATES, best=best, checkpoint_sha256=digest(out / 'best.pt')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('variant', choices=HEADS)
    args = parser.parse_args()
    train(args.batch.resolve(), args.variant)
