"""Frozen FP32 SDXL trajectory and resume validation for raw teachers."""

import shutil
import time

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from run_case_raw_teacher import RECIPES, protocol
from official_depth_order import array_hash
from run_case_official_depth_order import depth_frame
from seq_depth import RGB


def verify_run(output, label, seed, identity=None):
    tag = f'{label}_seed{seed}'
    run = read_json(output / 'runs' / tag / 'complete.json')
    recipe = RECIPES[label]
    if (run['recipe'] != protocol(label) or run['label'] != label or run['seed'] != seed
            or any(run[key] != ([] if recipe.direct == 'none' else list(RGB.steps)) for key in ('active_depth_steps', 'active_direct_steps'))
            or any(run.get(key) != value for key, value in (identity or {}).items())
            or digest(output / 'runs' / tag / 'final_composited.png') != run['final_sha256']):
        raise ValueError(f'Completed trajectory differs from this protocol: {tag}')
    obs = output / 'observations' / tag
    expected = run['P_star_qtarget_sha256']
    for step in RGB.steps:
        row = read_json(obs / f'step_{step - 1:03d}.json')
        if recipe.direct == 'none':
            if row['spatial_step_size'] != 1 / step:
                raise ValueError('Wrong T4a schedule')
            continue
        if recipe.rule == 'fixed':
            if row['direct_target_q_sha256'] != expected:
                raise ValueError('Direct target changed')
            continue
        snapshot = obs / 'moving_teacher' / f'step_{step:03d}.npz'
        with np.load(snapshot, allow_pickle=False) as data:
            if (row['q_used_sha256'] != expected or array_hash(data['q_used']) != expected
                    or array_hash(data['q_next']) != row['q_next_sha256']
                    or row['q_initial_sha256'] != run['P_star_qtarget_sha256']
                    or digest(snapshot) != row['teacher_snapshot_sha256']):
                raise ValueError(f'Changed moving teacher state: {tag} step {step}')
        if recipe.direct == 'a' and row['direct_target_q_sha256'] != expected:
            raise ValueError(f'Direct goal and guidance teacher disagree: {tag} step {step}')
        if recipe.direct == 'b':
            with np.load(obs / 'moving_teacher' / f'direct_{step:03d}.npz', allow_pickle=False) as data:
                if array_hash(data['qtarget']) != row['direct_target_q_sha256']:
                    raise ValueError(f'Changed Direct projection: {tag} step {step}')
        if recipe.scene:
            maps = obs / 'scene_maps' / f'step_{step:03d}.npz'
            if digest(maps) != row['read_positions']['maps_sha256']:
                raise ValueError(f'Changed R depth maps: {tag} step {step}')
        expected = row['q_next_sha256']
    return run


def run_trajectory(output, label, seed, pipe, scheduler_config, common, noise, source, mask, old, target, step_fn):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    from run_case import tensor_sha

    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    stamp = dest / 'complete.json'
    recipe = protocol(label)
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
            if step in RGB.steps:
                if not torch.equal(moved[known].view(torch.uint8), z[known].view(torch.uint8)):
                    raise RuntimeError('Guidance changed unmasked latent bytes')
                details['teacher'] = 'raw'
                for key in ('pose_target_source', 'depth_target_source'):
                    if details.get(key) == 'oc':
                        details[key] = 'raw'
            if depth is not None:
                before, after = depth
                head = 'official' if RECIPES[label].scene else 'kp25d'
                if RECIPES[label].scene:
                    details['read_positions']['maps_sha256'] = digest(observations / 'scene_maps' / f'step_{step:03d}.npz')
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
    record['active_direct_steps'] = list(RGB.steps)
    if RECIPES[label].direct == 'none':
        record.update(active_direct_steps=[], active_depth_steps=[])
    write_json(stamp, record)
    torch.cuda.empty_cache()
    return record
