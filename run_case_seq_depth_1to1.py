"""Generate full-dose RGB/depth guidance with the official or S25bF RGB head."""

import argparse
from pathlib import Path
import os
import time

from run_case_kp25d_oracle import MATCHED, cpu_head_preflight, frozen_inputs, load_pipeline
from common import digest, read_json, write_json
from kp25d_oracle import CASES, KP_SOURCE, SEEDS
from readout_nocontext import checkpoint_path
from run_case_seq_depth import TeacherProcess, build_controller, update_step
from seq_depth import DEPTH_CONVENTION, RGB, DepthLoss
from seq_depth_1to1 import RECIPES, batch_config, rgb_readout


def run_trajectory(output, label, seed, pipe, scheduler_config, heads, common, noise, source, mask,
                   teacher, oracle, target_rgb, old, head_hash):
    import numpy as np
    from PIL import Image
    import torch
    from diffusers import EulerDiscreteScheduler
    from model import spatial_loss
    from native_runtime import render
    from run_case import tensor_sha

    recipe = RECIPES[label].protocol()
    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    record_path = dest / 'complete.json'
    identity = dict(recipe=recipe, head_sha256=head_hash, fixed_target_sha256=oracle['target_sha256'],
                    fixed_depth_sha256=digest(teacher.root / 'targets' / teacher.case / 'seq_depth_teacher.json'),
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
        raise ValueError('T4o_off Euler timestep grid changed')
    z = noise.clone() * scheduler.init_noise_sigma
    if tensor_sha(z) != old['initial_sha256'] or tensor_sha(noise) != old['noise_sha256']:
        raise ValueError('Trajectory initialization differs from T4o_off')
    controller, evaluate = build_controller(pipe, common, heads, target_rgb, source, mask, observations)
    loss = DepthLoss(oracle['points'], oracle['hidden'], z.device)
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
            moved, details, (eps, rgb), previous = update_step(
                z, t, sigma, step, recipe, controller, evaluate, teacher, loss, previous,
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
    raw.save(dest / 'final_raw.png')
    composite = Image.composite(raw, source, mask)
    visible = np.asarray(mask) <= 127
    if not np.array_equal(np.asarray(composite)[visible], np.asarray(source)[visible]):
        raise RuntimeError('Known RGB pixels changed')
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
                  sum_step_sizes=sum(row.get('spatial_step_size', 0.) for row in trace),
                  sum_depth_step_sizes=sum(row.get('depth_step_size', 0.) for row in trace),
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start)
    write_json(record_path, record)
    torch.cuda.empty_cache()
    return record


def generate(root, case):
    import shutil
    import numpy as np
    from PIL import Image
    import torch
    from model import fixed_rgb_target, load_head
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one GPU')
    host = read_json(root / 'host.json')
    config = read_json(root / 'seq_depth_1to1_config.json')
    if config != batch_config():
        raise ValueError('Batch configuration differs from the preflight protocol')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    inputs = root / 'cases' / case
    flat = case.replace('/', '_')
    output = root / 'outputs/stage1' / flat
    archive = root / 'references/T4o_off' / flat
    historical = read_json(archive / 'protocol.json')
    targets = root / 'targets' / case
    oracle = read_json(targets / 'teacher.json')
    if (digest(targets / 'oracle_pose.png') != oracle['raster_sha256'] or
            digest(targets / 'joints.npz') != oracle['target_sha256'] or
            digest(inputs / 'inputs/mask.png') != oracle['mask_sha256'] or
            digest(inputs / 'inputs/available_rgb.png') != historical['input_sha256']):
        raise ValueError('Archived T4o_off case inputs or oracle changed')
    with np.load(targets / 'joints.npz', allow_pickle=False) as data:
        oracle.update(points=data['kp25d'], hidden=data['hidden'])
    for name in ('available_rgb.png', 'mask.png'):
        dst = output / 'package/inputs' / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inputs / 'inputs' / name, dst)
    shutil.copyfile(inputs / 'visible_pose.json', output / 'package/inputs/visible_pose.json')
    with Image.open(inputs / 'inputs/available_rgb.png') as image, Image.open(inputs / 'inputs/mask.png') as hole:
        source, mask = image.convert('RGB'), hole.convert('L')
    old = {seed: read_json(archive / 'runs' / f'T4o_off_seed{seed}' / 'complete.json') for seed in SEEDS}
    official = Path(host['paths']['spatial_head'])
    checkpoint = root / 'kp25d_v2_best.pt'
    head_hash = dict(official=digest(official), kp25d_v2=digest(checkpoint))
    if head_hash != historical['head_sha256']:
        raise ValueError('Readout checkpoint differs from the K25o/T4o_off archive')
    s25bf_path = checkpoint_path(root, 'S25bF')
    head_hash['S25bF'] = digest(s25bf_path)
    calibration = read_json(root / 'depth_config.json')
    with TeacherProcess(root, case, host) as teacher:
        pipe, scheduler = load_pipeline(host, output, historical)
        common, noise = frozen_inputs(inputs, historical)
        head, hooks, spec = load_head(official, pipe)
        try:
            kp_head, _, _, _ = load_kp25d_v2_head(checkpoint, pipe, shared_hooks=hooks, spatial_path=official)
            target_rgb = fixed_rgb_target(targets / 'oracle_pose.png').cuda()
            protocol = {key: historical[key] for key in (*MATCHED, 'model', 'prompt', 'missing_rgb')}
            protocol.update(methods=[[label, 'spatial', RGB.schedule] for label in RECIPES],
                            rgb_recipe=config['rgb'], recipes=config['recipes'],
                            projection_rgb_gradient_state=config['projection_rgb_gradient_state'],
                            teacher_from_original=True, teacher_source_step=0, source_skeleton_used=False,
                            teacher=read_json(targets / 'teacher.json'), depth_convention=DEPTH_CONVENTION,
                            fixed_depth_sha256=digest(targets / 'seq_depth_teacher.json'),
                            head_sha256=head_hash, kp25d_checkpoint_source=KP_SOURCE, scheduler=scheduler)
            write_json(output / 'protocol.json', protocol)
            models = {'official': head, 'S25bF': load_s25bf(s25bf_path, 'S25bF', pipe, hooks, official, calibration)}
            records = []
            for label, recipe in RECIPES.items():
                name = recipe.rgb_head
                heads = rgb_readout(models[name], name), hooks, spec, kp_head
                hashes = {key: head_hash[key] for key in (name, 'kp25d_v2')}
                for seed in SEEDS:
                    records.append(run_trajectory(output, label, seed, pipe, scheduler, heads, common, noise[seed],
                                                  source, mask, teacher, oracle, target_rgb, old[seed], hashes))
            write_json(output / 'memory_usage.json', dict(allocated_bytes=torch.cuda.max_memory_allocated(),
                                                         reserved_bytes=torch.cuda.max_memory_reserved()))
            write_json(output / 'complete.json', dict(records=records, trajectories=len(records)))
        finally:
            hooks.close()


def preflight_heads(root):
    import torch
    from readout_nocontext import FORMAT, training_input
    from readout_pose2d import make_head

    cpu_head_preflight(root / 'kp25d_v2_best.pt')
    path = checkpoint_path(root, 'S25bF')
    saved = torch.load(path, map_location='cpu', weights_only=True)
    config = saved['config']
    if (saved['format'] != FORMAT or saved['variant'] != 'S25bF'
            or saved['training_input'] != training_input('S25bF')
            or saved['depth'] != read_json(root / 'depth_config.json')
            or config['aggregation_kwargs']['output_head_channels'] != 4):
        raise ValueError('S25bF checkpoint metadata differs from the no-context archive')
    head = make_head(config, 'cpu')
    head.load_state_dict(saved['aggregation_network'], strict=True)
    print('S25bF checkpoint loaded on CPU', digest(path), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--case', choices=CASES)
    parser.add_argument('--preflight', action='store_true')
    args = parser.parse_args()
    if args.preflight:
        preflight_heads(args.root)
    elif args.case:
        import fcntl
        from resource_guard import is_memory_error
        from select_gpu import InsufficientFreeMemory
        root = args.root.resolve()
        output = root / 'outputs/stage1' / args.case.replace('/', '_')
        output.mkdir(parents=True, exist_ok=True)
        try:
            with (output / 'generation.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                if not (output / 'complete.json').is_file():
                    generate(root, args.case)
        except Exception as error:
            if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
                print(f'GPU memory retry: {error}', flush=True)
                raise SystemExit(75) from error
            raise
    else:
        parser.error('Supply --case or --preflight')
