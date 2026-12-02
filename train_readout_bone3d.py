"""Train the SDXL inpainting SMPL readout from MPII and LSPet EFT fits."""

import argparse
from collections import Counter
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

PROJECT = Path(__file__).resolve().parent
sys.path[:0] = [str(PROJECT / 'runtime'), str(PROJECT.parent), str(PROJECT.parent / 'workstation')]
from common import digest, read_json, write_json
from model import Features
from prepare_bone3d_data import (SEED, SIZE, area_bin, box_area, check_split, hidden_bones,
                                 mixed_box, warp)
from readout_bone3d import Bone3DHead, angle_deg, cosine_loss, inpaint_features, spatial_config

STEPS = 100
SCORE_STEPS = tuple(range(5, 61, 5))
BATCH = 8
UPDATES = 10000
VALIDATE_EVERY = 1000
HIDDEN_WEIGHT = 2.
LEARNING_RATE = .001


def load_pipeline(root):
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
    for module in (pipe.unet, pipe.vae):
        module.to(device='cuda', dtype=torch.float32).eval().requires_grad_(False)
    for module in (pipe.text_encoder, pipe.text_encoder_2):
        module.to(device='cpu', dtype=torch.float32).eval().requires_grad_(False)
    if pipe.unet.config.in_channels != 9:
        raise ValueError('Generation snapshot must have a nine-channel inpainting U-Net')
    pipe.scheduler = EulerDiscreteScheduler.from_config(manifest['scheduler'])
    pipe.scheduler.set_timesteps(STEPS, device=pipe.unet.device)
    if len(pipe.scheduler.timesteps) != STEPS:
        raise ValueError('Unexpected Euler timetable length')
    return pipe, Path(host['paths']['spatial_head'])


def clean_canvas(record):
    with Image.open(record['source']) as image:
        return warp(image.convert('RGB'), record['scale'], record['offset'])


def pixel_mask(box):
    left, top, right, bottom = box
    mask = np.zeros((SIZE, SIZE), dtype=bool)
    mask[top:bottom, left:right] = True
    return mask


class Extractor:
    def __init__(self, pipe, hooks):
        self.pipe, self.hooks = pipe, hooks
        self.device = pipe.unet.device
        with torch.no_grad():
            context, _, pooled, _ = pipe.encode_prompt('', device=torch.device('cpu'),
                                                       do_classifier_free_guidance=False)
        self.context = context.to(self.device, torch.float32)
        self.extra = dict(text_embeds=pooled.to(self.device, torch.float32),
                          time_ids=torch.tensor([[SIZE, SIZE, 0, 0, SIZE, SIZE]],
                                                device=self.device, dtype=torch.float32))

    def generator(self, seed):
        return torch.Generator(device=self.device).manual_seed(int(seed))

    def rgb(self, image):
        return self.pipe.image_processor.preprocess(image, height=SIZE, width=SIZE).to(self.device, torch.float32)

    @torch.no_grad()
    def latents(self, clean, hole, seed, available=None):
        pipe = self.pipe
        rng = self.generator(seed)
        clean_latent = pipe._encode_vae_image(self.rgb(clean), rng)
        binary = torch.from_numpy(hole.copy()).to(self.device, torch.float32)[None, None]
        # Generation preprocesses a black-masked RGB image and zeros normalized pixels under its mask.
        conditioning_image = clean if available is None else available
        known = self.rgb(conditioning_image) * (binary < .5)
        mask, masked = pipe.prepare_mask_latents(binary, known, 1, SIZE, SIZE,
                                                 torch.float32, self.device, rng, False)
        noise = torch.randn(clean_latent.shape, device=self.device, dtype=torch.float32,
                            generator=self.generator(seed ^ 0x5D74))
        return clean_latent, noise, mask, masked

    def noisy(self, clean_latent, noise, step):
        return clean_latent + noise * self.pipe.scheduler.sigmas[step - 1].to(clean_latent)

    @torch.no_grad()
    def features(self, latent, step, mask, masked, context=None, extra=None):
        if not 1 <= step <= STEPS:
            raise ValueError(f'Invalid Euler step: {step}')
        scheduler = self.pipe.scheduler
        # Training visits Euler timesteps out of order and performs no scheduler update.
        scheduler._step_index = None
        time = scheduler.timesteps[step - 1]
        return inpaint_features(self.pipe, self.hooks, latent, time, mask, masked,
                                self.context if context is None else context,
                                self.extra if extra is None else extra)


def load_label_rows(root, data, name):
    path = root / f'{name}.json'
    if digest(path) != data['split_sha256'][name]:
        raise ValueError(f'Dataset labels changed after preparation: {name}')
    rows = read_json(path)
    if [row['sample_id'] for row in rows] != data['split_sample_ids'][name]:
        raise ValueError(f'EFT fit IDs do not match data.json: {name}')
    vectors = np.array([row['label']['directions'] for row in rows])
    if vectors.shape != (len(rows), 23, 3) or not np.allclose(np.linalg.norm(vectors, axis=-1), 1., atol=1e-5):
        raise ValueError(f'Invalid EFT bone labels: {name}')
    return rows


def load_dataset(root):
    data = read_json(root / 'data.json')
    train, val = (load_label_rows(root, data, name) for name in ('train', 'validation'))
    check_split(train, val)
    return data, train, val


def tensors(row, box, device):
    label = row['label']
    target = torch.as_tensor(label['directions'], device=device, dtype=torch.float32)[None]
    hidden = np.ones(23, dtype=bool) if box_area(box) == 1 else hidden_bones(label['uv'], box)
    return target, torch.as_tensor(hidden, device=device)[None]


def observe(extractor, row, box, step, seed):
    clean = clean_canvas(row)
    latent, noise, mask, masked = extractor.latents(clean, pixel_mask(box), seed)
    return extractor.features(extractor.noisy(latent, noise, step), step, mask, masked)


@torch.no_grad()
def validation(extractor, head, val, constant, black_probability):
    head.eval()
    rng = np.random.default_rng(SEED + 1)
    sums, counts = Counter(), Counter()
    for index, row in enumerate(val):
        box, mode = mixed_box(row, rng, black_probability)
        step = SCORE_STEPS[index % len(SCORE_STEPS)]
        pred = head(*observe(extractor, row, box, step, SEED + index))
        target, hidden = tensors(row, box, extractor.device)
        group = 'all_black' if mode == 'all_black' else 'rectangular'
        errors = angle_deg(pred, target)
        fixed_errors = angle_deg(constant, target)
        for scope, selected in (('all', torch.ones_like(hidden)), ('hidden', hidden)):
            key = f'{group}_{scope}'
            counts[key] += int(selected.sum())
            sums[key] += float(errors[selected].sum())
            sums[f'{key}_fixed'] += float(fixed_errors[selected].sum())
    return {key: sums[key] / count for key, count in counts.items() if count} | {
        f'{key}_fixed': sums[f'{key}_fixed'] / count for key, count in counts.items() if count}


def save_checkpoint(path, payload):
    temporary = path.with_name('.' + path.name + '.tmp')
    torch.save(payload, temporary)
    temporary.replace(path)


def train(root):
    data, rows, val = load_dataset(root)
    black_probability = data['feasible_full_black_probability']
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED + 2)
    pipe, official_path = load_pipeline(root)
    expected = read_json(root / 'cases/ann_430225/lower_right_region/reference.json')['spatial_sha256']
    if digest(official_path) != expected:
        raise ValueError('The official RGB Spatial checkpoint differs from generation')
    config = spatial_config(official_path, pipe.unet)
    hooks = Features(pipe.unet, config['idxs'])
    try:
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('Official Spatial dimensions differ from the inpainting U-Net')
        extractor = Extractor(pipe, hooks)
        head = Bone3DHead(config, extractor.device)
        optimizer = torch.optim.AdamW(head.parameters(), lr=LEARNING_RATE, weight_decay=0.)
        constant = F.normalize(torch.tensor([r['label']['directions'] for r in rows],
                                             device=extractor.device, dtype=torch.float32).mean(0), dim=-1)[None]
        if not torch.allclose(constant.norm(dim=-1), torch.ones_like(constant[..., 0]), atol=1e-5):
            raise ValueError('A fixed-pose bone has no mean direction')
        config.update(steps=UPDATES, batch=BATCH, unet_microbatch=1, validate_every=VALIDATE_EVERY,
                      train_count=len(rows), validation_count=len(val), optimizer='AdamW', lr=LEARNING_RATE,
                      weight_decay=0., hidden_weight=HIDDEN_WEIGHT, noise='uniform Euler steps 1–100',
                      euler_timesteps=pipe.scheduler.timesteps.cpu().tolist(), prompt='', dtype='float32',
                      best_metric='rectangular_hidden', seed=SEED, initialization='random',
                      full_black_probability=data['full_black_probability'],
                      supervision=data['label_source'],
                      data_sha256=digest(root / 'data.json'))
        progress = root / 'training_progress.json'
        write_json(root / 'bone3d_config.json', config)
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
                target, hidden = tensors(row, box, extractor.device)
                prediction = head(*observe(extractor, row, box, diffusion_step, rng.integers(2**31)))
                loss = cosine_loss(prediction, target, hidden, HIDDEN_WEIGHT)
                if not torch.isfinite(loss):
                    raise RuntimeError(f'Nonfinite bone direction loss at update {step}')
                (loss / BATCH).backward()
                total += float(loss.detach())
            optimizer.step()
            if step == 1 or step % 25 == 0:
                print('TRAIN', step, total / BATCH, flush=True)
                write_json(progress, dict(stage='training', step=step, total=UPDATES, loss=total / BATCH))
            if step % VALIDATE_EVERY == 0:
                write_json(progress, dict(stage='validation', step=step, total=UPDATES))
                result = dict(step=step, **validation(extractor, head, val, constant, black_probability['validation']))
                head.train()
                history.append(result)
                print('VALIDATION', result, flush=True)
                if best is None or result['rectangular_hidden'] < best['rectangular_hidden']:
                    best = result
                    save_checkpoint(root / 'bone3d_best.pt', dict(config=config, head=head.state_dict(),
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
