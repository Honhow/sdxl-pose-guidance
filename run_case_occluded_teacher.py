"""Generate S25bF RGB and full-dose RGB/depth trajectories with a black-input teacher."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from run_case_kp25d_oracle import CASES, MATCHED, SEEDS, frozen_inputs, load_pipeline
from run_case_seq_depth import TeacherProcess, build_controller, update_step
from common import digest, read_json, write_json
from model import fixed_rgb_target
from occluded_teacher import RECIPES, load_teacher, protocol
from readout_nocontext import checkpoint_path
from seq_depth import RGB, DepthLoss
from seq_depth_1to1 import rgb_readout


class PreviewProcess(TeacherProcess):
    def __enter__(self):
        python = Path(self.host['paths']['conda_envs']) / 'hybrik/bin/python'
        with self.preview.with_suffix('.log').open('a', encoding='utf-8') as log:
            self.log_offset = log.tell()
            self.process = subprocess.Popen(
                [str(python), '-u', '-B', str(self.root / 'occluded_depth_worker.py'),
                 str(self.root), self.case, str(self.preview)], cwd=self.root, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=log, text=True, encoding='utf-8')

        def read_responses():
            try:
                for line in self.process.stdout:
                    self.responses.put(line)
            finally:
                self.responses.put(None)

        threading.Thread(target=read_responses, daemon=True).start()
        try:
            self.fixed = self.receive()
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self


def output_folder(root, case):
    return root / 'outputs/stage1' / case.replace('/', '_')


def step_update(label, origin, timestep, sigma, step, controller, evaluate, teacher, loss, previous,
                preview_path=None):
    return update_step(origin, timestep, sigma, step, RECIPES[label], controller, evaluate,
                       teacher, loss, previous, preview_path)


def run_trajectory(output, label, seed, pipe, scheduler_config, heads, common, noise, source, mask,
                   teacher, target_rgb, old, head_hash):
    import numpy as np
    from PIL import Image
    import torch
    from diffusers import EulerDiscreteScheduler
    from model import spatial_loss
    from native_runtime import render
    from run_case import tensor_sha

    active_depth = RECIPES[label]['depth_multipliers']
    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    record_path = dest / 'complete.json'
    identity = dict(recipe=protocol(label), head_sha256=head_hash,
                    fixed_target_sha256=teacher.fixed['raster_sha256'],
                    teacher_npz_sha256=teacher.fixed['npz_sha256'],
                    initial_sha256=old['initial_sha256'], noise_sha256=old['noise_sha256'])
    if record_path.is_file():
        record = read_json(record_path)
        if (any(record.get(key) != value for key, value in identity.items())
                or digest(dest / 'final_composited.png') != record['final_sha256']):
            raise ValueError(f'Completed trajectory differs from this protocol: {tag}')
        return record
    for folder in (dest, frames, observations):
        folder.mkdir(parents=True, exist_ok=True)

    scheduler = EulerDiscreteScheduler.from_config(scheduler_config)
    scheduler.set_timesteps(100, device='cuda')
    pipe.scheduler = scheduler
    if [int(round(float(t))) for t in scheduler.timesteps] != list(range(991, 0, -10)):
        raise ValueError('Euler timestep grid changed')
    z = noise.clone() * scheduler.init_noise_sigma
    if tensor_sha(z) != old['initial_sha256'] or tensor_sha(noise) != old['noise_sha256']:
        raise ValueError('Trajectory initialization differs from T4o_off')
    controller, evaluate = build_controller(pipe, common, heads, target_rgb, source, mask, observations)
    loss = None
    if active_depth:
        loss = DepthLoss(np.asarray(teacher.fixed['points']), np.asarray(teacher.fixed['hidden']), z.device)
    known = ~common['mask'][:1].bool().expand_as(z)
    manifest, trace = [], []
    previous = None
    start = time.perf_counter()
    print('START', output.name, tag, flush=True)
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for i, t in enumerate(scheduler.timesteps):
            step = i + 1
            scheduler.scale_model_input(z, t)
            sigma = scheduler.sigmas[scheduler.step_index].to(z)
            moved, details, (eps, rgb), previous = step_update(
                label, z, t, sigma, step, controller, evaluate, teacher, loss, previous,
                observations / f'depth_preview_{step:03d}.png')
            details['spatial_after'] = float(spatial_loss(rgb, target_rgb))
            if step in RGB.steps and not torch.equal(moved[known].view(torch.uint8), z[known].view(torch.uint8)):
                raise RuntimeError('Guidance changed known latent bytes')
            rgb8 = ((rgb[1].float() + .5).clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255).round()
            Image.fromarray(rgb8.astype(np.uint8)).save(frames / f'readout_{i:03d}.png')
            controller.hooks.clear()
            preview, _ = render(pipe, moved - sigma * eps)
            preview.save(frames / f'raw_{i:03d}.png')
            Image.composite(preview, source, mask).save(frames / f'composite_{i:03d}.png')
            z = scheduler.step(eps, t, moved).prev_sample
            row = dict(index=i, step=step, timestep=float(t), active=step in RGB.steps,
                       state='post-guidance, pre-Euler', **details)
            write_json(observations / f'step_{i:03d}.json', row)
            trace.append(row)
            manifest.append(dict(index=i, step=step, timestep=float(t), kind='decoded clean estimate'))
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
        i = row['index']
        row.update(raw_sha256=digest(frames / f'raw_{i:03d}.png'),
                   composite_sha256=digest(frames / f'composite_{i:03d}.png'))
    write_json(frames / 'manifest.json', manifest)
    record = dict(label=label, seed=seed, tag=tag, method='spatial', schedule=RGB.schedule, steps=100, **identity,
                  active_guidance_steps=[row['step'] for row in trace if row['active']],
                  active_depth_steps=[row['step'] for row in trace if row['depth_active']],
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start)
    write_json(record_path, record)
    torch.cuda.empty_cache()
    return record


def generate(root, case, output):
    import torch

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one GPU')
    host = read_json(root / 'host.json')
    inputs = root / 'cases' / case
    directory = root / 'teachers' / case
    fixed, source, mask = load_teacher(directory, inputs / 'inputs')
    archive = root / 'references/T4o_off' / case.replace('/', '_')
    historical = read_json(archive / 'protocol.json')
    old = {seed: read_json(archive / 'runs' / f'T4o_off_seed{seed}' / 'complete.json') for seed in SEEDS}
    old_heads = historical['head_sha256']
    official = Path(host['paths']['spatial_head'])
    kp = root / 'kp25d_v2_best.pt'
    s25bf = checkpoint_path(root, 'S25bF')
    hashes = dict(kp25d_v2=digest(kp), S25bF=digest(s25bf))
    if (digest(official) != old_heads['official'] or hashes['kp25d_v2'] != old_heads['kp25d_v2']
            or hashes['S25bF'] != read_json(root / 'S25bF/complete.json')['checkpoint_sha256']):
        raise ValueError('Readout checkpoint differs from its archive')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    package = output / 'package/inputs'
    package.mkdir(parents=True, exist_ok=True)
    for name in ('available_rgb.png', 'mask.png'):
        shutil.copyfile(inputs / 'inputs' / name, package / name)
    shutil.copyfile(directory / 'visible_pose_hybrik.json', package / 'visible_pose.json')
    # Admit the HybrIK worker before SDXL so the first GPU memory reading sees both models.
    with PreviewProcess(root, case, host) as teacher:
        if teacher.fixed != fixed:
            raise ValueError('The preview worker did not load the step-zero teacher')
        generate_trajectories(root, output, inputs, directory, source, mask, host, historical,
                              old, hashes, official, kp, s25bf, teacher)


def generate_trajectories(root, output, inputs, directory, source, mask, host, historical,
                          old, hashes, official, kp, s25bf, teacher):
    import torch
    from model import load_head
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf

    pipe, scheduler = load_pipeline(host, output, historical)
    common, noise = frozen_inputs(inputs, historical)
    official_head, hooks, spec = load_head(official, pipe)
    del official_head
    try:
        kp_head, _, _, _ = load_kp25d_v2_head(kp, pipe, shared_hooks=hooks, spatial_path=official)
        learned = load_s25bf(s25bf, 'S25bF', pipe, hooks, official, read_json(root / 'depth_config.json'))
        heads = rgb_readout(learned, 'S25bF'), hooks, spec, kp_head
        target = fixed_rgb_target(directory / 'seed100/target_input.png').cuda()
        write_json(output / 'protocol.json', dict(
            {key: historical[key] for key in (*MATCHED, 'model', 'prompt', 'missing_rgb')},
            methods=[[label, 'spatial', RGB.schedule] for label in RECIPES],
            recipes={label: protocol(label) for label in RECIPES}, teacher=teacher.fixed,
            teacher_from_original=False, source_skeleton_used=False, head_sha256=hashes, scheduler=scheduler))
        records = []
        for label in RECIPES:
            for seed in SEEDS:
                records.append(run_trajectory(output, label, seed, pipe, scheduler, heads, common, noise[seed],
                                              source, mask, teacher, target, old[seed], hashes))
        write_json(output / 'memory_usage.json', dict(allocated_bytes=torch.cuda.max_memory_allocated(),
                                                     reserved_bytes=torch.cuda.max_memory_reserved()))
        write_json(output / 'complete.json', dict(records=records, trajectories=len(records)))
    finally:
        hooks.close()


if __name__ == '__main__':
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    args = parser.parse_args()
    root = args.root.resolve()
    output = output_folder(root, args.case)
    output.mkdir(parents=True, exist_ok=True)
    try:
        with (output / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not (output / 'complete.json').is_file():
                generate(root, args.case, output)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
