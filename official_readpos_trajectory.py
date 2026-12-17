"""Frozen FP32 SDXL trajectory and resume validation for the official read-position batch."""

import shutil
import time

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from official_readpos import RECIPES
from run_case_official_depth_order import depth_frame
from seq_depth import RGB


def maps_folder(recipe):
    return 'scene_maps' if recipe.head == 'scene' else 'kp25d_maps'


def verify_run(output, label, seed, identity=None):
    tag = f'{label}_seed{seed}'
    run = read_json(output / 'runs' / tag / 'complete.json')
    recipe = RECIPES[label]
    if (run['recipe'] != recipe.protocol() or run['label'] != label or run['seed'] != seed
            or run['active_depth_steps'] != list(RGB.steps)
            or run.get('active_direct_steps', []) != (list(RGB.steps) if recipe.direct else [])
            or any(run.get(key) != value for key, value in (identity or {}).items())
            or digest(output / 'runs' / tag / 'final_composited.png') != run['final_sha256']):
        raise ValueError(f'Completed trajectory differs from this protocol: {tag}')
    for step in RGB.steps:
        obs = output / 'observations' / tag
        inputs = read_json(obs / f'step_{step - 1:03d}.json')
        maps = obs / maps_folder(recipe) / f'step_{step:03d}.npz'
        if (inputs['read_positions']['sampling'] != recipe.sampling
                or digest(maps) != inputs['read_positions']['maps_sha256']):
            raise ValueError(f'Changed depth observations: {tag} step {step}')
    return run


def run_trajectory(output, label, seed, pipe, scheduler_config, common, noise, source, mask, old, target, step_fn):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    from run_case import tensor_sha

    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    stamp = dest / 'complete.json'
    recipe = RECIPES[label].protocol()
    identity = dict(target, recipe=recipe, initial_sha256=old['initial_sha256'], noise_sha256=old['noise_sha256'])
    if stamp.is_file():
        return verify_run(output, label, seed, identity)
    partial = [folder for folder in (dest, frames, observations) if folder.exists()]
    if partial:
        retry = output / 'retry_history' / f'{tag}-{time.time_ns()}'
        retry.mkdir(parents=True)
        for folder in partial:
            shutil.move(str(folder), retry / folder.parent.name)
    for folder in (dest, frames, observations):
        folder.mkdir(parents=True)
    scheduler = EulerDiscreteScheduler.from_config(scheduler_config)
    scheduler.set_timesteps(100, device='cuda')
    pipe.scheduler = scheduler
    if [int(round(float(t))) for t in scheduler.timesteps] != list(range(991, 0, -10)):
        raise ValueError('Euler timestep grid changed')
    z = noise.clone() * scheduler.init_noise_sigma
    if tensor_sha(z) != old['initial_sha256'] or tensor_sha(noise) != old['noise_sha256']:
        raise ValueError('Trajectory initialization differs from T4o_off')
    known = ~common['mask'][:1].bool().expand_as(z)
    manifest = []
    start = time.perf_counter()
    print('START', output.name, tag, flush=True)
    torch.cuda.reset_peak_memory_stats()
    step_update = step_fn(observations)
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for i, t in enumerate(scheduler.timesteps):
            step = i + 1
            scheduler.scale_model_input(z, t)
            sigma = scheduler.sigmas[scheduler.step_index].to(z)
            moved, details, eps, pose, depth = step_update(z, t, sigma, step)
            if depth is not None:
                before, after = depth
                head = 'official' if RECIPES[label].head == 'scene' else 'kp25d'
                if not torch.equal(moved[known].view(torch.uint8), z[known].view(torch.uint8)):
                    raise RuntimeError('Guidance changed unmasked latent bytes')
                details['read_positions']['maps_sha256'] = digest(observations / maps_folder(RECIPES[label]) / f'step_{step:03d}.npz')
                depth_frame(before, head).save(frames / f'depth_before_{i:03d}.png')
                depth_frame(after, head).save(frames / f'depth_{i:03d}.png')
            rgb8 = ((pose[1].float() + .5).clamp(0, 1).permute(1, 2, 0) * 255).round().byte().cpu().numpy()
            Image.fromarray(rgb8).save(frames / f'readout_{i:03d}.png')
            preview, _ = render(pipe, moved - sigma * eps)
            preview.save(frames / f'raw_{i:03d}.png')
            Image.composite(preview, source, mask).save(frames / f'composite_{i:03d}.png')
            z = scheduler.step(eps, t, moved).prev_sample
            row = dict(index=i, step=step, timestep=float(t))
            write_json(observations / f'step_{i:03d}.json', dict(row, **details))
            manifest.append(dict(row, kind='decoded clean estimate'))
            if step == 1 or step % 5 == 0:
                print('STEP', tag, step, round(time.perf_counter() - start, 1), flush=True)
        raw, _ = render(pipe, z)
    composite = Image.composite(raw, source, mask)
    visible = np.asarray(mask) <= 127
    if not np.array_equal(np.asarray(composite)[visible], np.asarray(source)[visible]):
        raise RuntimeError('Known RGB pixels changed')
    raw.save(dest / 'final_raw.png')
    composite.save(dest / 'final_composited.png')
    raw.save(frames / 'raw_099.png')
    composite.save(frames / 'composite_099.png')
    manifest[-1]['kind'] = 'actual final output'
    for row in manifest:
        index = row['index']
        row.update(raw_sha256=digest(frames / f'raw_{index:03d}.png'),
                   composite_sha256=digest(frames / f'composite_{index:03d}.png'))
    write_json(frames / 'manifest.json', manifest)
    record = dict(label=label, seed=seed, tag=tag, method='spatial', schedule=RGB.schedule, steps=100, **identity,
                  active_guidance_steps=list(RGB.steps), active_depth_steps=list(RGB.steps),
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start,
                  cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                  cuda_peak_reserved_bytes=torch.cuda.max_memory_reserved())
    if RECIPES[label].direct:
        record['active_direct_steps'] = list(RGB.steps)
    write_json(stamp, record)
    torch.cuda.empty_cache()
    return record
