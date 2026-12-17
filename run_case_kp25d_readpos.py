"""Generate one read-position shard using the archived F1 and F1pkFD updates."""

import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import shutil
import time
from types import SimpleNamespace

import numpy as np
import torch
from PIL import Image

from common import digest, read_json, write_json
from kp25dF_direct import D0Controller, advance_three, direct_protocol, load_direct_teacher, observe_passes
from kp25dF_guidance import verify_weights
from kp25d_readpos import RECIPES, ReadPositionLoss
from model import fixed_rgb_target
from occluded_teacher import load_teacher
from run_case_kp25dF_guidance import ef_step, ef_target
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import depth_frame, output_folder, package_client
from run_case_seq_depth import build_controller
from seq_depth import RGB
from seq_depth_1to1 import rgb_readout


def bind_step(recipe, pipe, common, heads, rgb_target, points, hidden, relative, source, mask,
              observations, identity, *, teacher=None, client=None):
    """Keep the original E/F update and place the sampler at its depth forward."""
    rgb, hooks, spec, kp = heads
    controller, evaluate = build_controller(pipe, common, heads, rgb_target, source, mask, observations)
    loss = ReadPositionLoss(points, hidden, mask, rgb_target.device, recipe.sampling)
    fixed = SimpleNamespace(fixed=dict(relative_depth=relative))
    base = f'F1{"p" if recipe.direct else ""}kF_{recipe.teacher}'
    if recipe.direct:
        d0 = D0Controller(pipe, rgb, hooks, spec, common, controller.available, controller.pixelmask,
                          rgb_target, client, 'direct_nrdf', observations)
        d0.set_input_teacher(teacher.folder / 'P_star.npz', teacher.record,
                             rotation_indices=direct_protocol(recipe.base)['direct']['rotation_indices'])

    def apply(origin, t, sigma, step):
        diagnostics = None

        def capture(value, timestep, scale, *, depth):
            nonlocal diagnostics
            result = evaluate(value, timestep, scale, depth=depth)
            if depth and diagnostics is None:
                diagnostics = loss.diagnostics(result[2], result[3], observations, step)
            elif depth and recipe.sampling == 'R':
                _, _, loss.r_grid = loss.positions(result[3])
            return result

        gradients, losses = [], []
        observed = observe_passes(capture, gradients, losses, lambda result: result[1]) if recipe.direct else capture
        moved, details, eps, pose, maps, _ = ef_step(base, origin, t, sigma, step, controller, observed,
                                                    fixed, loss, None, identity)
        if diagnostics is not None:
            details['read_positions'] = diagnostics
        hooks.clear()
        if not recipe.direct:
            return moved, details, eps, pose, maps

        def reevaluate(value):
            updated_eps, _, _, readout = evaluate(value, t, sigma, depth=False)
            hooks.clear()
            return updated_eps, readout

        return advance_three(moved, details, eps, pose, maps,
                             direct=lambda value, grads: d0.advance(value, t, sigma, teacher, grads),
                             reevaluate=reevaluate, gradients=gradients, losses=losses, teacher=teacher)

    return apply


def verify_run(output, label, seed, identity=None):
    tag = f'{label}_seed{seed}'
    run = read_json(output / 'runs' / tag / 'complete.json')
    if (run['recipe'] != RECIPES[label].protocol() or run['label'] != label or run['seed'] != seed
            or run['active_depth_steps'] != list(RGB.steps)
            or any(run.get(key) != value for key, value in (identity or {}).items())
            or digest(output / 'runs' / tag / 'final_composited.png') != run['final_sha256']):
        raise ValueError(f'Completed trajectory differs from this protocol: {tag}')
    for step in RGB.steps:
        obs = output / 'observations' / tag
        inputs = read_json(obs / f'step_{step - 1:03d}.json')
        maps = obs / 'kp25d_maps' / f'step_{step:03d}.npz'
        if (inputs['read_positions']['sampling'] != RECIPES[label].sampling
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
                if not torch.equal(moved[known].view(torch.uint8), z[known].view(torch.uint8)):
                    raise RuntimeError('Guidance changed unmasked latent bytes')
                details['read_positions']['maps_sha256'] = digest(observations / 'kp25d_maps' / f'step_{step:03d}.npz')
                depth_frame(before, 'kp25d').save(frames / f'depth_before_{i:03d}.png')
                depth_frame(after, 'kp25d').save(frames / f'depth_{i:03d}.png')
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


def generate(root, case, label, work):
    from model import load_head
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = RECIPES[label]
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    host = read_json(root / 'host.json')
    inputs = root / 'cases' / case
    archive = root / 'references/T4o_off' / output.name
    historical = read_json(archive / 'protocol.json')
    old = {seed: read_json(archive / f'runs/T4o_off_seed{seed}/complete.json') for seed in SEEDS}
    black, source, mask = load_teacher(root / 'teachers' / case, package / 'inputs')
    if (black['input_sha256'] != historical['input_sha256']
            or digest(package / 'inputs/mask.png') != digest(inputs / 'inputs/mask.png')):
        raise ValueError('Black teacher input differs from archived SDXL conditions')
    weights, hashes = verify_weights(root, recipe.head)
    pipe, scheduler = load_pipeline(host, work, historical)
    common, noise = frozen_inputs(inputs, historical)
    _, hooks, spec = load_head(weights['official'], pipe)
    teacher = None
    try:
        kp, _, _, _ = load_kp25d_v2_head(weights[recipe.head], pipe, shared_hooks=hooks, spatial_path=weights['official'])
        learned = load_s25bf(weights['S25bF'], 'S25bF', pipe, hooks, weights['official'],
                             read_json(root / 'depth_config.json'))
        heads = rgb_readout(learned, 'S25bF'), hooks, spec, kp
        identity = dict(head_sha256=hashes)
        if recipe.direct:
            teacher = load_direct_teacher(root, case, recipe.teacher)
            target = teacher.target('cuda')
            pose, points, hidden, relative = target.pose, target.points, target.hidden, target.relative_depth
            identity.update(fixed_target_sha256=target.pose_sha256, fixed_depth_sha256=target.depth_sha256('kp25d'),
                            teacher_source_sha256=teacher.record['source_sha256'],
                            **{key: teacher.record[key] for key in ('P_sha256', 'P_star_sha256', 'P_star_qtarget_sha256')})
        else:
            raster, points, hidden, fixed_sha, fixed = ef_target(root, case, recipe.teacher, black, historical)
            pose, relative = fixed_rgb_target(raster).cuda(), fixed['relative_depth']
            identity.update(fixed_target_sha256=digest(raster), fixed_depth_sha256=fixed_sha,
                            teacher_input_sha256=(black['input_sha256'] if recipe.teacher == 'oc'
                                                  else fixed['source_image_sha256']))
        service = package_client(package, work, host) if recipe.direct else nullcontext()
        with service as client:
            def setup(observations):
                return bind_step(recipe, pipe, common, heads, pose, points, hidden, relative,
                                 source, mask, observations, identity, teacher=teacher, client=client)

            records = [run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed], source, mask,
                                      old[seed], identity, setup) for seed in SEEDS]
    finally:
        hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records)))


if __name__ == '__main__':
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('label', choices=RECIPES)
    args = parser.parse_args()
    root = args.root.resolve()
    work = output_folder(root, args.case) / 'workers' / args.label
    work.mkdir(parents=True, exist_ok=True)
    try:
        with (work / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            generate(root, args.case, args.label, work)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
