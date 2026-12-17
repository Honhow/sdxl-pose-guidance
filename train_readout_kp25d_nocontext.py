"""Train kp25dF with the v2 supervision and all-black inpainting conditioning."""

import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import timedelta
import os
from pathlib import Path

import numpy as np
import torch
import torch.distributed as dist
from torch.nn.functional import normalize
from torch.nn.parallel import DistributedDataParallel

import train_readout_kp25d_v2 as v2
from prepare_bone3d_data import SIZE

GROUP = 'kp25dF'
FULL_BOX = (0, 0, SIZE, SIZE)
FULL_MASK = v2.pixel_mask(FULL_BOX)
ALLOCATOR_LIMIT_BYTES = 28_000_000_000


class AllBlackExtractor(v2.KP25DV2Extractor):
    def latents(self, clean, hole, seed, available=None):
        # Extractor.latents zeros the normalized known image before VAE encoding.
        # The original hole still determines v2's supervision and validation groups.
        return super().latents(clean, FULL_MASK, seed)


def global_batches(count):
    """Shuffle complete epochs, keeping eight distinct fits in every update."""
    rng = np.random.default_rng(v2.SEED + 2)
    order, offset = np.empty(0, dtype=int), 0
    while True:
        indices = order[offset:offset + v2.BATCH]
        offset += len(indices)
        if len(indices) < v2.BATCH:
            needed = v2.BATCH - len(indices)
            order = rng.permutation(count)
            while np.isin(order[:needed], indices).any():
                order = rng.permutation(count)
            indices = np.concatenate((indices, order[:needed]))
            offset = needed
        yield indices


def rank_batches(count, rank, world):
    if world not in (1, 2) or not 0 <= rank < world or count < v2.BATCH:
        raise ValueError('Expected one or two ranks and at least one full global batch')
    local_batch = v2.BATCH // world
    start = rank * local_batch
    for indices in global_batches(count):
        yield indices[start:start + local_batch]


def training_source(root, source_override=None):
    source, manifest = v2.checked_source(root, v2.TRAIN_FILES, source_override=source_override)
    archived = v2.read_json(root / 'prior_v2' / 'kp25d_v2_config.json')
    hashes = {name: manifest['sha256'][name] for name in v2.TRAIN_FILES}
    if archived['training_sha256'] != hashes or archived['training_source'] != manifest['source_batch']:
        raise ValueError('Training and validation differ from the v2 archive')
    data, rows, validation = v2.load_dataset(source)
    if (len(rows), len(validation)) != (19046, 1000):
        raise ValueError('Expected 19,046 training and 1,000 validation fits')
    return source, hashes, data, rows, validation, archived


def training_config(config, time, source, hashes, data, archived):
    config = dict(config, steps=v2.UPDATES, batch=v2.BATCH, unet_microbatch=1,
                  validate_every=v2.VALIDATE_EVERY, train_count=19046, validation_count=1000,
                  optimizer='AdamW', lr=v2.LEARNING_RATE, lr_milestones=list(v2.LR_MILESTONES),
                  lr_gamma=.1, weight_decay=0., noise='uniform Euler steps 1-100',
                  euler_timesteps=time, prompt='', train_unet_dtype='float16', validation_unet_dtype='float16',
                  evaluation_unet_dtype='float32', vae_dtype='float32', head_dtype='float32',
                  augmentation=dict(flip_probability=v2.FLIP_PROBABILITY, rotation_deg=v2.MAX_ROTATION,
                                    scale_change=v2.MAX_SCALE_CHANGE, rectangle_attempts=v2.RECTANGLE_ATTEMPTS,
                                    bbox_expansion=[v2.MIN_EXPANSION, v2.MAX_EXPANSION],
                                    edge_probability=v2.EDGE_PROBABILITY, edge_margin=v2.EDGE_MARGIN,
                                    max_edge_crop=v2.MAX_EDGE_CROP, off_canvas_joint_supervision=False),
                  training_peak_limit_bytes=v2.MEMORY_LIMIT_BYTES, best_metric='rectangular_hidden',
                  seed=v2.SEED, initialization='random', full_black_probability=1.,
                  supervision=data['label_source'], training_source=str(source), training_sha256=hashes)
    if dict(config, full_black_probability=data['full_black_probability']) != archived:
        differences = sorted(key for key in config.keys() | archived.keys()
                             if key != 'full_black_probability' and config.get(key) != archived.get(key))
        raise ValueError(f'Unexpected differences from the v2 training configuration: {differences}')
    return config


def cap_memory():
    free, total = torch.cuda.mem_get_info()
    torch.cuda.set_per_process_memory_fraction(min(.98, ALLOCATOR_LIMIT_BYTES / total))
    torch.cuda.reset_peak_memory_stats()
    return free, total


def update(model, optimizer, indices, sample, backward_context):
    optimizer.zero_grad(set_to_none=True)
    total, groups = 0., Counter()
    for offset, index in enumerate(indices, 1):
        # Four separate frozen U-Net forwards per rank; one gradient reduction per update.
        with backward_context(offset == len(indices)):
            loss, group = sample(model, index, offset - 1)
            if not torch.isfinite(loss):
                raise RuntimeError('Nonfinite coordinate loss')
            (loss / len(indices)).backward()
        total += float(loss.detach())
        groups[group] += 1
    optimizer.step()
    return total, groups


@torch.no_grad()
def validate_and_save(rank, output, step, extractor, head, val, fixed, probability, config, history):
    if rank != 0:
        return
    readout = v2.DirectionReadout(head)
    result = dict(step=step, **v2.validation(extractor, readout, val, fixed, probability))
    readout.train()
    history.append(result)
    best = min(history, key=lambda row: row['rectangular_hidden'])
    if best is result:
        v2.save_checkpoint(output / 'best.pt', dict(group=GROUP, config=config, head=head.state_dict(),
                                                   fixed_pose=fixed.cpu(), best=best))
    v2.write_json(output / 'training_metrics.json', dict(best=best, history=history))
    print('VALIDATION', result, flush=True)


def train(root, rank, world):
    source, hashes, data, rows, val, archived = training_source(root)
    probability = data['feasible_full_black_probability']
    torch.manual_seed(v2.SEED)
    free, gpu_total = cap_memory()
    output = root / GROUP
    output.mkdir(exist_ok=True)
    memory = output / f'training_peak_rank{rank}.json'
    pipe, spatial = v2.load_training_pipeline(root)
    step = 0
    hooks = None
    try:
        expected = v2.read_json(source / 'cases' / v2.CASES[0] / 'reference.json')['spatial_sha256']
        if v2.digest(spatial) != expected:
            raise ValueError('Official Spatial weights differ from the generation reference')
        config = training_config(v2.kp25d_v2_config(spatial, pipe.unet), pipe.scheduler.timesteps.tolist(),
                                 source, hashes, data, archived)
        hooks = v2.Features(pipe.unet, config['idxs'])
        if hooks.layers != list(zip(config['idxs'], config['dims'])):
            raise ValueError('Official Spatial dimensions differ from the inpainting U-Net')
        extractor = AllBlackExtractor(pipe, hooks)
        head = v2.KP25DV2Head(config, extractor.device)
        model = DistributedDataParallel(head, device_ids=[rank], gradient_as_bucket_view=True) if world > 1 else head
        optimizer = torch.optim.AdamW(head.parameters(), lr=config['lr'], weight_decay=config['weight_decay'])
        scheduler = torch.optim.lr_scheduler.MultiStepLR(optimizer, config['lr_milestones'], gamma=config['lr_gamma'])
        fixed = normalize(torch.tensor([row['label']['directions'] for row in rows],
                                       device=extractor.device, dtype=torch.float32).mean(0), dim=-1)[None]
        if not torch.allclose(fixed.norm(dim=-1), torch.ones_like(fixed[..., 0]), atol=1e-5):
            raise ValueError('A fixed-pose bone has no mean direction')
        progress = root / 'training_progress.json'
        if rank == 0:
            v2.write_json(output / 'config.json', config)
            v2.write_json(root / 'data_reuse.json', dict(source_batch=str(source), training_sha256=hashes,
                                                        train=len(rows), validation=len(val)))
            v2.write_json(output / 'training_input.json', dict(
                group=GROUP, mask='all ones', known_image='all zeros before VAE', world_size=world,
                per_rank_batch=v2.BATCH // world, global_batch=v2.BATCH,
                supervision='original v2 mixed boxes, including its whole-canvas fallback',
                feasible_full_black_supervision_probability=probability, checkpoint_rank=0))

        def backward_context(sync):
            return model.no_sync() if world > 1 and not sync else nullcontext()

        def sample(network, index, slot):
            global_slot = rank * (v2.BATCH // world) + slot
            sample_rng = np.random.default_rng([v2.SEED + 2, step, global_slot])
            augmentation_rng = np.random.default_rng([v2.SEED + 3, step, global_slot])
            return v2.train_sample(extractor, network, rows[index], config, sample_rng, augmentation_rng,
                                   probability['train'])

        history, distribution = [], Counter()
        for step, indices in enumerate(rank_batches(len(rows), rank, world), 1):
            lr = optimizer.param_groups[0]['lr']
            total, groups = update(model, optimizer, indices, sample, backward_context)
            distribution.update(groups)
            scheduler.step()
            validate = step % v2.VALIDATE_EVERY == 0
            v2.check_training_memory(memory, free, gpu_total, step, persist=(step == 2 or validate))
            if step == 1 or step % 25 == 0:
                loss = torch.tensor(total, device=extractor.device)
                if world > 1:
                    dist.reduce(loss, dst=0)
                if rank == 0:
                    mean_loss = loss.item() / v2.BATCH
                    print('TRAIN', step, mean_loss, 'lr', lr, flush=True)
                    v2.write_json(progress, dict(stage='training', step=step, total=v2.UPDATES, loss=mean_loss, lr=lr))
            if validate:
                optimizer.zero_grad(set_to_none=True)
                if rank == 0:
                    v2.write_json(progress, dict(stage='validation', step=step, total=v2.UPDATES))
                validate_and_save(rank, output, step, extractor, head, val, fixed,
                                  probability['validation'], config, history)
                v2.check_training_memory(memory, free, gpu_total, step, persist=True)
                if world > 1:
                    dist.barrier(device_ids=[rank])
            if step == v2.UPDATES:
                break
        v2.write_json(output / f'training_boxes_rank{rank}.json', dict(samples=sum(distribution.values()),
                                                                      distribution=distribution))
        if rank == 0:
            v2.write_json(progress, dict(stage='trained', step=step, total=v2.UPDATES))
            v2.write_json(output / 'complete.json', dict(checkpoint_sha256=v2.digest(output / 'best.pt'),
                                                         updates=step))
    except torch.cuda.OutOfMemoryError:
        v2.check_training_memory(memory, free, gpu_total, step, persist=True)
        raise
    finally:
        if hooks is not None:
            hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    args = parser.parse_args()
    world, rank = int(os.environ.get('WORLD_SIZE', 1)), int(os.environ.get('LOCAL_RANK', 0))
    if world not in (1, 2) or torch.cuda.device_count() != world or int(os.environ.get('RANK', rank)) != rank:
        raise RuntimeError('Expected one node with exactly one visible GPU per rank')
    torch.cuda.set_device(rank)
    if world > 1:
        dist.init_process_group('nccl', timeout=timedelta(minutes=60))
    try:
        train(args.batch.resolve(), rank, world)
    finally:
        if world > 1:
            dist.destroy_process_group()
