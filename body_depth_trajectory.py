"""Frozen FP32 SDXL trajectory and resume validation for body-depth guidance."""

import shutil
import time

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from body_depth import MAP_STEPS
from run_case_body_depth import RECIPES
from seq_depth import RGB


def verify_frames(output, tag, run):
    frames = output / 'frames' / tag
    manifest = read_json(frames / 'manifest.json')
    n = getattr(RECIPES.get(run.get('label')), 'n', 100)
    if (run['steps'] != n or [(row['index'], row['step']) for row in manifest] != list(enumerate(range(1, n + 1)))
            or manifest[-1]['composite_sha256'] != run['final_sha256']):
        raise ValueError(f'Incomplete frame manifest: {frames}')
    for row in manifest:
        index = row['index']
        for kind in ('raw', 'composite', 'readout'):
            path = frames / f'{kind}_{index:03d}.png'
            if digest(path) != row[f'{kind}_sha256']:
                raise ValueError(f'Frame hash changed: {path}')
        observations = output / 'observations' / tag / f'step_{index:03d}.json'
        if digest(observations) != row['observation_sha256']:
            raise ValueError(f'Observation changed: {observations}')


def verify_run(output, label, seed, identity=None):
    tag = f'{label}_seed{seed}'
    run = read_json(output / 'runs' / tag / 'complete.json')
    recipe = RECIPES[label]
    steps = getattr(recipe, 'steps_active', RGB.steps)
    if (run['recipe'] != recipe.protocol() or run['label'] != label or run['seed'] != seed
            or run['active_depth_steps'] != ([] if getattr(recipe, 'family', None) == 'T4a' else list(steps))
            or run.get('active_direct_steps', []) != (list(getattr(recipe, 'direct_steps', steps)) if recipe.direct else [])
            or any(run.get(key) != value for key, value in (identity or {}).items())
            or digest(output / 'runs' / tag / 'final_composited.png') != run['final_sha256']):
        raise ValueError(f'Completed trajectory differs from this protocol: {tag}')
    for step in steps:
        obs = output / 'observations' / tag
        inputs = read_json(obs / f'step_{step - 1:03d}.json')
        if getattr(recipe, 'family', None) == 'T4a':
            if inputs['depth_active'] or inputs['mask_active'] or list(inputs['substeps']) != ['rgb']:
                raise ValueError(f'Unexpected T4a guidance: {tag}')
            continue
        metrics = inputs['body_band']
        if not 0 <= metrics['rgb_fallback_fraction'] <= 1 or metrics['band_pixels'] < 0:
            raise ValueError(f'Invalid BD band diagnostics: {tag} step {step}')
        if step in getattr(recipe, 'map_steps', MAP_STEPS) and getattr(recipe, 'body_maps', True):
            names = [f'step_{step:03d}.npz'] + [
                f'step_{step:03d}_{state}_{head}.png'
                for state in ('before', 'after') for head in ('depth', 'mask')]
            if {name: digest(obs / 'body_maps' / name) for name in names} != metrics['files_sha256']:
                raise ValueError(f'Changed BD maps: {tag} step {step}')
    return run


def run_trajectory(output, label, seed, pipe, scheduler_config, common, noise, source, mask, old, target, step_fn):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    from run_case import tensor_sha

    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    stamp = dest / 'complete.json'
    spec = RECIPES[label]
    recipe = spec.protocol()
    n = getattr(spec, 'n', 100)
    steps = getattr(spec, 'steps_active', RGB.steps)
    scheduler = EulerDiscreteScheduler.from_config(scheduler_config)
    scheduler.set_timesteps(n, device='cuda')
    pipe.scheduler = scheduler
    grid = [float(t) for t in scheduler.timesteps]
    if len(grid) != n or (n == 100 and list(map(round, grid)) != list(range(991, 0, -10))):
        raise ValueError('Euler timestep grid changed')
    z = noise.clone() * scheduler.init_noise_sigma
    initial = tensor_sha(z)
    if (n == 100 and initial != old['initial_sha256']) or tensor_sha(noise) != old['noise_sha256']:
        raise ValueError('Trajectory initialization differs from T4o_off')
    identity = dict(target, recipe=recipe, initial_sha256=initial, noise_sha256=old['noise_sha256'])
    if hasattr(spec, 'n'):
        reference = EulerDiscreteScheduler.from_config(scheduler_config)
        reference.set_timesteps(100)
        identity.update(timesteps=grid, guidance_table=spec.clock.table(grid, reference.timesteps))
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
            moved, details, eps, pose = step_update(z, t, sigma, step)
            if not torch.equal(moved[known].view(torch.uint8), z[known].view(torch.uint8)):
                raise RuntimeError('Guidance changed unmasked latent bytes')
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
    raw.save(frames / f'raw_{n-1:03d}.png')
    composite.save(frames / f'composite_{n-1:03d}.png')
    manifest[-1]['kind'] = 'actual final output'
    for row in manifest:
        index = row['index']
        row.update({f'{kind}_sha256': digest(frames / f'{kind}_{index:03d}.png')
                    for kind in ('raw', 'composite', 'readout')})
        row['observation_sha256'] = digest(observations / f'step_{index:03d}.json')
    write_json(frames / 'manifest.json', manifest)
    record = dict(label=label, seed=seed, tag=tag, method=getattr(spec, 'method', 'spatial'),
                  schedule=recipe.get('clock', RGB.schedule), steps=n, **identity,
                  active_guidance_steps=list(steps), active_depth_steps=[] if recipe.get('family') == 'T4a' else list(steps),
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start,
                  cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                  cuda_peak_reserved_bytes=torch.cuda.max_memory_reserved())
    if RECIPES[label].direct:
        record['active_direct_steps'] = list(getattr(spec, 'direct_steps', steps))
    write_json(stamp, record)
    torch.cuda.empty_cache()
    return record
