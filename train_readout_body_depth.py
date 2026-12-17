"""DDP training and held-out evaluation of the EFT SMPL body-depth head."""

import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import timedelta
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent
sys.path[:0] = [str(PROJECT / 'runtime'), str(PROJECT.parent), str(PROJECT.parent / 'workstation')]

import numpy as np
from PIL import Image
import torch
import torch.distributed as dist
import torch.nn.functional as F
from torch.nn.parallel import DistributedDataParallel

from body_depth import (BodyDepthHead, body_config, depth_image, probability_image, torso_depth,
                        torso_length, training_losses)
from body_depth_data import EFTMeshes, grid_hole, sample
from common import digest, read_json, write_json
from geometry import PARENTS
from kp25d_data import TRAIN_FILES, checked_source, eft_points
from model import Features
from prepare_bone3d_data import CASES, SEED, SIZE, hidden_bones
from readout_kp25d_v2 import KP25DV2Head, kp25d_v2_config
from train_readout_bone3d import (BATCH, LEARNING_RATE, SCORE_STEPS, STEPS, VALIDATE_EVERY, load_dataset,
                                 pixel_mask, save_checkpoint)
from train_readout_kp25d_v2 import (KP25DV2Extractor, LR_MILESTONES, UPDATES, check_training_memory,
                                   load_training_pipeline)

SMOKE_UPDATES = 50


def forward(extractor, image, box, step, seed):
    latent, noise, mask, masked = extractor.latents(image, pixel_mask(box), seed)
    return extractor.features(extractor.noisy(latent, noise, step), step, mask, masked)


def draw_indices(count, step):
    start = (step - 1) * BATCH
    epoch, offset = divmod(start, count)
    order = np.random.default_rng(SEED + epoch).permutation(count)
    batch = order[offset:offset + BATCH]
    if len(batch) < BATCH:
        following = np.random.default_rng(SEED + epoch + 1).permutation(count)
        batch = np.r_[batch, following[:BATCH - len(batch)]]
    return batch


def show_sample(path, image, box, maps, depth, body):
    available = Image.composite(Image.new('RGB', image.size), image,
                                Image.fromarray(pixel_mask(box)))
    size = 256
    label = Image.merge('RGB', (depth_image(depth, body), probability_image(body), depth_image(depth, body)))
    panels = (available, depth_image(maps[0]), probability_image(maps[1]), label)
    tile = Image.new('RGB', (size * len(panels), size))
    for index, pane in enumerate(panels):
        tile.paste(pane.resize((size, size), Image.Resampling.NEAREST), (size * index, 0))
    tile.save(path)


def validation_cases(val, black_probability):
    from prepare_bone3d_data import mixed_box

    rng = np.random.default_rng(SEED + 1)
    examples = 0
    for index, row in enumerate(val):
        box, mode = mixed_box(row, rng, black_probability)
        example = None
        if mode != 'all_black' and examples < 8:
            examples += 1
            example = examples
        yield index, row, box, mode, example


def masked_depth_stats(stats, maps, target, body, hole, scope):
    depth, logits = maps
    error = (depth - target).abs()
    hidden = body & hole
    predicted = logits >= 0
    for name, value in {
        'body_error_sum': error[body].sum(), 'body_pixels': body.sum(),
        'hole_error_sum': error[hidden].sum(), 'hole_body_pixels': hidden.sum(),
        'hole_intersection': (predicted & hidden).sum(),
        'hole_union': ((predicted | body) & hole).sum(),
    }.items():
        stats[f'{scope}/{name}'] += float(value)


def line_stats(stats, maps, v2_points, target, body, row, joints, box, scope):
    points = eft_points(row)
    children = np.flatnonzero(hidden_bones(points[:, :2] * SIZE, box)) + 1
    bones = np.column_stack((PARENTS[children], children))
    if not len(bones):
        return
    t = np.linspace(0, 1, 5)[None, :, None]
    ends = points[bones, :2]
    uv = ends[:, :1] * (1 - t) + ends[:, 1:] * t
    px = uv * SIZE
    in_hole = ((px >= box[:2]) & (px < box[2:])).all(axis=-1)
    size = maps.shape[-1]
    x, y = np.clip(np.floor(uv * size).astype(int), 0, size - 1).transpose(2, 0, 1)
    # Evaluate the 5 centerline samples on the visible surface where it exists.
    surface_points = torch.as_tensor(in_hole, device=maps.device) & body[y, x]
    readings = F.grid_sample(maps[None, None, 0], maps.new_tensor(uv[None] * 2 - 1),
                             padding_mode='border', align_corners=False)[0, 0]
    # Masked, renormalized bilinear sampling prevents background depths from biasing the label.
    label_planes = torch.stack((target * body, body.to(target)))[None]
    z, mass = F.grid_sample(label_planes, maps.new_tensor(uv[None] * 2 - 1),
                            padding_mode='border', align_corners=False)[0]
    surface_error = (readings - z / mass.clamp_min(1e-8)).abs()
    stats[f'{scope}/line_surface_sum'] += float(surface_error[surface_points].sum())
    stats[f'{scope}/line_surface_count'] += int(surface_points.sum())
    joint_z = torso_depth(joints[:, 2], joints)
    endpoints = joint_z[bones]
    goals = endpoints[:, :1] * (1 - t[0, :, 0]) + endpoints[:, 1:] * t[0, :, 0]
    error = (readings - maps.new_tensor(goals)).abs()
    stats[f'{scope}/line_joint_sum'] += float(error[surface_points].sum())
    endpoint = surface_points[:, [0, -1]]
    stats[f'{scope}/bd_joint_sum'] += float(error[:, [0, -1]][endpoint].sum())
    # kp25d v2 emits pelvis-relative canvas z; undo the EFT weak-perspective scale.
    left, _, right, _ = row['source_bbox']
    pixels_per_unit = row['label']['camera'][0] * (right - left) / 2 * row['scale'][0]
    v2_z = v2_points[0, :, 2] * (SIZE / (pixels_per_unit * torso_length(joints)))
    v2_error = (v2_z[bones] - maps.new_tensor(joint_z[bones])).abs()
    stats[f'{scope}/v2_joint_sum'] += float(v2_error[endpoint].sum())
    stats[f'{scope}/paired_joint_count'] += int(endpoint.sum())


@torch.no_grad()
def validate(extractor, head, meshes, val, probability, rank, world, *, v2=None, samples=None):
    head.eval()
    stats = Counter()
    for index, row, box, mode, example in validation_cases(val, probability):
        if index % world != rank:
            continue
        image, depth, body, joints = meshes.validation_sample(row)
        step = SCORE_STEPS[index % len(SCORE_STEPS)]
        features = forward(extractor, image, box, step, SEED + index)
        maps = head(*features)
        target = torch.as_tensor(depth, device=maps.device)
        foreground = torch.as_tensor(body, device=maps.device)
        hole = torch.as_tensor(grid_hole(box), device=maps.device)
        loss_d, loss_m = training_losses(maps, target[None], foreground[None])
        stats.update(loss_sum=float(loss_d + loss_m), samples=1)
        if v2 is not None:
            v2_points = v2.decode(v2(*features))
        for scope in ('all', mode if mode == 'all_black' else 'rectangular'):
            masked_depth_stats(stats, maps[0], target, foreground, hole, scope)
            if v2 is not None:
                line_stats(stats, maps[0], v2_points, target, foreground, row, joints, box, scope)
        if samples is not None and example is not None:
            view = torch.stack((maps[0, 0], maps[0, 1].sigmoid())).cpu().numpy()
            show_sample(samples / f'example_{example:02d}.png', image, box, view, depth, body)
    gathered = [None] * world
    dist.all_gather_object(gathered, dict(stats))
    totals = Counter()
    for values in gathered:
        totals.update(values)
    report = dict(loss=totals['loss_sum'] / totals['samples'], samples=totals['samples'])
    for scope in ('all', 'rectangular', 'all_black'):
        values = {key.split('/')[1]: value for key, value in totals.items() if key.startswith(scope + '/')}
        if not values:
            continue
        measures = {
            'silhouette_depth_mae': ('body_error_sum', 'body_pixels'),
            'black_box_depth_mae': ('hole_error_sum', 'hole_body_pixels'),
            'black_box_mask_iou': ('hole_intersection', 'hole_union'),
        }
        if v2 is not None:
            measures.update(hidden_line_surface_mae=('line_surface_sum', 'line_surface_count'),
                            hidden_line_joint_interpolation_mae=('line_joint_sum', 'line_surface_count'),
                            bd_joint_mae=('bd_joint_sum', 'paired_joint_count'),
                            kp25d_v2_joint_mae=('v2_joint_sum', 'paired_joint_count'))
        report[scope] = {key: values[a] / values[b] if values.get(b) else None
                         for key, (a, b) in measures.items()}
        report[scope]['counts'] = {key: int(value) for key, value in values.items()
                                   if key.endswith(('count', 'pixels', 'union'))}
    return report


def run(root, rank, world, smoke, resume):
    source, manifest = checked_source(root, TRAIN_FILES)
    data, rows, val = load_dataset(source)
    if (len(rows), len(val)) != (19046, 1000):
        raise ValueError('Unexpected v2 EFT split size')
    if world != 2 or BATCH % world:
        raise ValueError('Body-depth training requires two ranks and total batch 8')
    torch.manual_seed(SEED)
    torch.cuda.reset_peak_memory_stats()
    free, total = torch.cuda.mem_get_info()
    memory = root / f'{"smoke" if smoke else "training"}_memory_rank{rank}.json'
    meshes = EFTMeshes(root, data)
    probability = data['feasible_full_black_probability']
    pipe, spatial = load_training_pipeline(root)
    if digest(spatial) != read_json(source / 'cases' / CASES[0] / 'reference.json')['spatial_sha256']:
        raise ValueError('Official Spatial checkpoint differs from v2')
    config = body_config(spatial, pipe.unet)
    config.update(updates=UPDATES, batch=BATCH, world_size=world, lr=LEARNING_RATE, seed=SEED,
                  lr_milestones=list(LR_MILESTONES), train_unet_dtype='float16', head_dtype='float32',
                  training_sha256={key: manifest['sha256'][key] for key in TRAIN_FILES},
                  feasible_full_black_probability=probability, best_metric='validation balanced BCE + body L1')
    hooks = Features(pipe.unet, config['idxs'])
    if hooks.layers != list(zip(config['idxs'], config['dims'])):
        raise ValueError('SDXL feature channel mismatch')
    try:
        extractor = KP25DV2Extractor(pipe, hooks)
        head = BodyDepthHead(config, extractor.device)
        ddp = DistributedDataParallel(head, device_ids=[torch.cuda.current_device()])
        optimizer = torch.optim.AdamW(ddp.parameters(), lr=LEARNING_RATE, weight_decay=0.)
        scheduler = torch.optim.lr_scheduler.MultiStepLR(optimizer, milestones=LR_MILESTONES, gamma=.1)
        latest = root / 'training_latest.pt'
        history, first = [], 1
        best_path = root / 'training_best.pt'
        best = None
        if not smoke and resume and latest.is_file():
            saved = torch.load(latest, map_location='cpu', weights_only=True)
            if saved['config'] != config:
                raise ValueError('Training resume configuration changed')
            head.load_state_dict(saved['head'])
            optimizer.load_state_dict(saved['optimizer'])
            scheduler.load_state_dict(saved['scheduler'])
            history, first, best = saved['history'], saved['step'] + 1, saved['best']
            if best['step'] == saved['step'] and rank == 0:
                save_checkpoint(best_path, dict(config=config, head=saved['head'], best=best))
            dist.barrier()
            del saved
        elif not smoke and latest.exists():
            raise FileExistsError('Pass --resume to continue an existing training run')
        progress = root / ('smoke_progress.json' if smoke else 'training_progress.json')
        if smoke:
            val = val[:32]
            baseline = validate(extractor, head, meshes, val, probability['validation'], rank, world)['loss']
        limit = SMOKE_UPDATES if smoke else UPDATES
        for step in range(first, limit + 1):
            head.train()
            optimizer.zero_grad(set_to_none=True)
            totals = torch.zeros(2, device=extractor.device)
            batch = draw_indices(len(rows), step)[rank::world]
            for slot, index in enumerate(batch):
                seed = SEED + step * BATCH + slot * world + rank
                rng, augment = (np.random.default_rng(sequence) for sequence in np.random.SeedSequence(seed).spawn(2))
                clean, depth, body, _, box, _ = sample(rows[index], meshes, rng, probability['train'], augment)
                features = forward(extractor, clean, box, int(rng.integers(1, STEPS + 1)), rng.integers(2**31))
                target = torch.as_tensor(depth, device=extractor.device)[None]
                silhouette = torch.as_tensor(body, device=extractor.device)[None]
                with ddp.no_sync() if slot < len(batch) - 1 else nullcontext():
                    losses = torch.stack(training_losses(ddp(*features), target, silhouette))
                    (losses.sum() / len(batch)).backward()
                totals += losses.detach()
            dist.all_reduce(totals)
            if not torch.isfinite(totals).all():
                raise RuntimeError(f'Nonfinite body-depth loss at update {step}')
            optimizer.step()
            scheduler.step()
            check_training_memory(memory, free, total, step, persist=step in (2, limit) or step % VALIDATE_EVERY == 0)
            if rank == 0 and (step == first or step % (5 if smoke else 25) == 0):
                depth, mask = (totals / BATCH).tolist()
                record = dict(stage='training', step=step, total=limit, depth_l1=depth, mask_bce=mask,
                              loss=depth + mask, lr=optimizer.param_groups[0]['lr'])
                write_json(progress, record)
                print('TRAIN', record, flush=True)
            if not smoke and step % VALIDATE_EVERY == 0:
                optimizer.zero_grad(set_to_none=True)
                result = dict(step=step, **validate(extractor, head, meshes, val, probability['validation'], rank, world))
                history.append(result)
                best = min(history, key=lambda value: value['loss'])
                if rank == 0:
                    state = dict(config=config, head=head.state_dict(), best=best)
                    save_checkpoint(latest, dict(state, step=step, history=history, optimizer=optimizer.state_dict(),
                                                 scheduler=scheduler.state_dict()))
                    if best['step'] == step:
                        save_checkpoint(best_path, state)
                    write_json(root / 'training_metrics.json', dict(best=best, history=history))
                dist.barrier()
        if smoke:
            final = validate(extractor, head, meshes, val, probability['validation'], rank, world)['loss']
            if rank == 0:
                write_json(root / 'smoke_result.json', dict(steps=limit, initial_loss=baseline, final_loss=final,
                                                          passed=final < baseline))
            if final >= baseline:
                raise RuntimeError('50-step smoke did not reduce the fixed validation loss')
            return
        del ddp, optimizer, scheduler
        checkpoint = torch.load(best_path, map_location='cpu', weights_only=True)
        head.load_state_dict(checkpoint['head'], strict=True)
        compare = root / 'kp25d_v2_best.pt'
        expected = read_json(root / 'weight_sha256.json')['kp25d_v2']
        if digest(compare) != expected:
            raise ValueError('kp25d v2 offline comparator changed')
        v2 = torch.load(compare, map_location='cpu', weights_only=True)
        spec = kp25d_v2_config(spatial, pipe.unet)
        if any(v2['config'].get(key) != value for key, value in spec.items()):
            raise ValueError('kp25d v2 comparator uses a different feature specification')
        comparator = KP25DV2Head(spec, extractor.device)
        comparator.load_state_dict(v2['head'], strict=True)
        comparator.eval().requires_grad_(False)
        samples = root / 'offline_samples'
        samples.mkdir(exist_ok=True)
        offline = validate(extractor, head, meshes, val, probability['validation'], rank, world,
                           v2=comparator, samples=samples)
        check_training_memory(memory, free, total, limit, persist=True)
        if rank == 0:
            write_json(root / 'offline_eval.json', dict(offline, checkpoint=checkpoint['best'],
                       kp25d_v2_sha256=expected, depth_units='pelvis-relative 3D torso lengths',
                       paired_points='masked endpoints covered by the SMPL silhouette',
                       sample_panels=['masked RGB', 'depth', 'mask probability', 'depth and silhouette label']))
            save_checkpoint(root / 'best.pt', checkpoint)
            write_json(progress, dict(stage='trained', step=limit, total=limit, best=best))
            write_json(root / 'training_complete.json',
                       dict(checkpoint_sha256=digest(root / 'best.pt'), best=best, updates=limit))
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    torch.cuda.set_device(int(os.environ['LOCAL_RANK']))
    dist.init_process_group('nccl', timeout=timedelta(hours=2))
    try:
        run(args.root.resolve(), dist.get_rank(), dist.get_world_size(), args.smoke, args.resume)
    finally:
        dist.destroy_process_group()
