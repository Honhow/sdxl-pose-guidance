"""Run one kp25dF shard on the archived FP32 SDXL inputs."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
from types import SimpleNamespace

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from depth_direct import save_readouts
from depth_readout import grid_targets, limb_geometry
from geometry import PARENTS, qangles
from kp25dF_direct import (DIRECT_RECIPES, D0Controller, advance_three, direct_base, direct_head, direct_mode,
                            direct_protocol, joint_step, load_direct_teacher, observe_passes)
from kp25dF_guidance import DEPTH_RECIPES, RECIPES, protocol, shard_labels, verify_weights
from kp25d_oracle import bone_angles
from model import fixed_rgb_target, load_head, spatial_loss
from occluded_teacher import load_teacher
from official_depth_order import RECIPES as FULL_RECIPES, array_hash, update
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import Teacher, depth_frame, evaluator, oracle_target, output_folder, package_client
from run_case_seq_depth import TeacherProcess, build_controller, update_step
from seq_depth import RGB, DepthLoss
from seq_depth_1to1 import rgb_readout
from spatial_update import mask_rms


JOINT_ALLOCATOR_LIMIT = 29 * 1024**3


def load_joint_pipeline(host, work, historical):
    from select_gpu import InsufficientFreeMemory

    pipe, scheduler = load_pipeline(host, work, historical)
    path = work / 'memory_plan.json'
    plan = read_json(path)
    free, total = torch.cuda.mem_get_info()
    available = free + torch.cuda.memory_reserved()
    if available < JOINT_ALLOCATOR_LIMIT + plan['headroom_bytes']:
        raise InsufficientFreeMemory('Joint SDXL lost headroom for its 29 GiB allocator during startup')
    fraction = JOINT_ALLOCATOR_LIMIT / total
    torch.cuda.set_per_process_memory_fraction(fraction)
    write_json(path, dict(plan, pytorch_allocator_limit_bytes=JOINT_ALLOCATOR_LIMIT, fraction=fraction))
    return pipe, scheduler


class PackagePreview(TeacherProcess):
    def __init__(self, root, case, host, kind, package, work):
        super().__init__(root, case, host)
        self.kind, self.package = kind, package
        self.preview = work / 'depth_preview.npy'

    def __enter__(self):
        python = Path(self.host['paths']['conda_envs']) / 'hybrik/bin/python'
        with self.preview.with_suffix('.log').open('a', encoding='utf-8') as log:
            self.log_offset = log.tell()
            self.process = subprocess.Popen(
                [str(python), '-u', '-B', str(self.package / 'kp25dF_preview_worker.py'), str(self.root),
                 self.case, self.kind, str(self.preview)], cwd=self.package, stdin=subprocess.PIPE,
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


class PointTeacher(Teacher):
    def scene(self, path, *, moving=False):
        return None


def ef_target(root, case, kind, black, historical):
    if kind == 'oc':
        folder = root / 'teachers' / case / 'seed100'
        return (folder / 'target_input.png', np.asarray(black['points']), np.asarray(black['hidden']),
                black['npz_sha256'], black)
    folder = root / 'targets' / case
    oracle, raster, arrays = oracle_target(folder, root / 'cases' / case / 'inputs', historical)
    fixed_file = folder / 'seq_depth_teacher.json'
    fixed = read_json(fixed_file)
    children = np.flatnonzero(arrays['hidden'])
    if (fixed['oracle_sha256'] != oracle['target_sha256'] or fixed['source_image_sha256'] != oracle['source_sha256']
            or fixed['source_step'] != 0 or fixed['hidden_children'] != children.tolist()):
        raise ValueError('E/F step-zero depth teacher differs from the original archive')
    return raster, arrays['kp25d'], arrays['hidden'], digest(fixed_file), fixed


def ef_step(label, origin, timestep, sigma, step, controller, evaluate, teacher, loss, previous, identity):
    """Use E/F's original update and observe its gradient and two depth forwards."""
    maps = []
    raw_gradient = None

    def capture_gradient(gradient):
        nonlocal raw_gradient
        raw_gradient = gradient.detach()

    def observe(value, t, s, *, depth):
        result = evaluate(value, t, s, depth=depth)
        if depth:
            maps.append(result[2].detach())
            if value.requires_grad:
                value.register_hook(capture_gradient)
        return result

    base, kind = RECIPES[label]
    moved, details, (eps, pose), previous = update_step(
        origin, timestep, sigma, step, DEPTH_RECIPES[base].protocol(), controller, observe, teacher, loss, previous)
    if not details['depth_active']:
        return moved, details, eps, pose, None, previous
    depth_step = details['depth_target_step']
    depth_hash = identity['fixed_depth_sha256']
    if depth_step:
        depth_hash = array_hash(previous)
        details['qtarget_sha256'] = array_hash(np.asarray(details['moving_teacher']['qtarget']))
    masked = torch.where(controller.common['mask'][:1].bool(), raw_gradient.double(), 0.)
    details.update(spatial_after=details['rgb_after_depth'], pose_target_step=0, pose_target_source=kind,
                   pose_target_sha256=identity['fixed_target_sha256'], depth_target_sha256=depth_hash,
                   depth_target_source='preview' if depth_step else kind,
                   depth_projected=details['projected_fraction'] > 0,
                   depth_projected_gradient_mask_rms=details['depth_gradient_mask_rms'],
                   depth_gradient_mask_rms=float(mask_rms(masked, controller.common['mask'][:1])))
    return moved, details, eps, pose, maps, previous


def k_step(label, origin, mask, step, evaluate, fixed, preview):
    base, kind = RECIPES[label]
    return update(origin, mask, step, FULL_RECIPES[f'{base}_{kind}'], evaluate, fixed, preview)


def run_trajectory(output, label, seed, pipe, scheduler_config, common, noise, source, mask, old, target, step_fn):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    from run_case import tensor_sha

    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    stamp = dest / 'complete.json'
    is_direct = label in DIRECT_RECIPES
    recipe = direct_protocol(label) if is_direct else protocol(label)
    identity = dict(target, recipe=recipe, initial_sha256=old['initial_sha256'], noise_sha256=old['noise_sha256'])
    if stamp.is_file():
        record = read_json(stamp)
        if (any(record.get(key) != value for key, value in identity.items())
                or digest(dest / 'final_composited.png') != record['final_sha256']):
            raise ValueError(f'Completed trajectory differs from this protocol: {tag}')
        return record
    partial = [folder for folder in (dest, frames, observations) if folder.exists()]
    if partial:
        retry = output / 'retry_history' / f'{tag}-{time.time_ns()}'
        retry.mkdir(parents=True)
        for folder in partial:
            shutil.move(str(folder), retry / folder.parent.name)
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
    known = ~common['mask'][:1].bool().expand_as(z)
    manifest = []
    start = time.perf_counter()
    print('START', output.name, tag, flush=True)
    if is_direct:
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
                save_readouts(observations, step, pose, before)
                depth_kind = direct_head(label) if is_direct else 'kp25d'
                depth_frame(before, depth_kind).save(frames / f'depth_before_{i:03d}.png')
                depth_frame(after, depth_kind).save(frames / f'depth_{i:03d}.png')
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
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start)
    if is_direct:
        record.update(active_direct_steps=list(RGB.steps), cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                      cuda_peak_reserved_bytes=torch.cuda.max_memory_reserved())
    write_json(stamp, record)
    torch.cuda.empty_cache()
    return record


def generate(root, case, kind, shard, work, depth_head):
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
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
    weights, hashes = verify_weights(root, depth_head)
    pipe, scheduler = load_pipeline(host, work, historical)
    common, noise = frozen_inputs(inputs, historical)
    official, hooks, spec = load_head(weights['official'], pipe)
    try:
        kp, _, _, _ = load_kp25d_v2_head(weights[depth_head], pipe, shared_hooks=hooks, spatial_path=weights['official'])
        learned = load_s25bf(weights['S25bF'], 'S25bF', pipe, hooks, weights['official'],
                             read_json(root / 'depth_config.json'))
        heads = {'official': official, 'S25bF': rgb_readout(learned, 'S25bF')}
        records = []
        labels = shard_labels(kind, shard)
        ef = [label for label in labels if RECIPES[label][0] in DEPTH_RECIPES]
        raster, points, hidden, fixed_sha, fixed = ef_target(root, case, kind, black, historical)
        pose = fixed_rgb_target(raster).cuda()
        loss = DepthLoss(points, hidden, pose.device)
        identity = dict(head_sha256=hashes, fixed_target_sha256=digest(raster), fixed_depth_sha256=fixed_sha,
                        teacher_input_sha256=(black['input_sha256'] if kind == 'oc' else fixed['source_image_sha256']))
        with PackagePreview(root, case, host, kind, package, work) as teacher:
            if teacher.fixed != fixed:
                raise ValueError('Packaged preview changed the archived step-zero teacher')
            for label in ef:
                rgb = heads[DEPTH_RECIPES[RECIPES[label][0]].rgb_head]

                def step_fn(observations):
                    controller, evaluate = build_controller(pipe, common, (rgb, hooks, spec, kp), pose,
                                                            source, mask, observations)
                    previous = None

                    def apply(z, t, sigma, step):
                        nonlocal previous
                        moved, details, eps, readout, depth, previous = ef_step(
                            label, z, t, sigma, step, controller, evaluate, teacher, loss, previous, identity)
                        hooks.clear()
                        if details.get('depth_target_step'):
                            xyz = np.asarray(details['moving_teacher']['joints3d_m'])
                            details['target_hidden_bone_angle_deg'] = bone_angles(
                                xyz, np.asarray(fixed['joints3d_m']), hidden)['hybrik_hidden_to_oracle_deg']
                        return moved, details, eps, readout, depth

                    return apply

                for seed in SEEDS:
                    records.append(run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed],
                                                  source, mask, old[seed], identity, step_fn))
        with package_client(package, work, host) as client:
            teacher = PointTeacher(client, root, case, kind, black, source, mask,
                                   read_json(package / 'inputs/visible_pose.json'), historical)
            target = teacher.fixed
            identity.update(fixed_target_sha256=target.pose_sha256, fixed_geometry_sha256=teacher.geometry_sha256,
                            fixed_depth_sha256=target.depth_sha256('kp25d'))
            evaluate = evaluator(pipe, common, (official, hooks, spec, None, heads['S25bF'], kp), 'kp25d')
            for label in (label for label in labels if label not in ef):
                base, _ = RECIPES[label]
                recipe = FULL_RECIPES[f'{base}_{kind}']

                def step_fn(_):
                    def apply(z, t, sigma, step):
                        moved, details, eps, readout, depth = k_step(
                            label, z, common['mask'][:1], step,
                            lambda value, *, depth: evaluate(value, t, depth=depth), target,
                            lambda value, eps, index: teacher.preview(recipe, pipe, value, eps, sigma, index))
                        if depth is None:
                            return moved, details, eps, readout, None
                        before, after, current = depth
                        rotations = np.unique(PARENTS[target.hidden] - 1)
                        rotations = rotations[(rotations >= 0) & (rotations < 21)]
                        details['target_hidden_bone_angle_deg'] = (bone_angles(
                            current.joints3d, target.joints3d, target.hidden)['hybrik_hidden_to_oracle_deg']
                            if current.source_step else 0.)
                        details['target_hidden_rotation_angle_deg'] = (float(qangles(
                            current.qtarget[rotations], target.qtarget[rotations]).mean())
                            if current.source_step and rotations.size else 0.)
                        return moved, details, eps, readout, (before, after)

                    return apply

                for seed in SEEDS:
                    records.append(run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed],
                                                  source, mask, old[seed], identity, step_fn))
    finally:
        hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records), head_sha256=hashes,
               allocated_bytes=torch.cuda.max_memory_allocated(), reserved_bytes=torch.cuda.max_memory_reserved()))


def direct_step_fn(label, pipe, common, heads, target, teacher, source, mask, client, identity, *, enabled=True):
    """Bind a fixed-target joint update or a legacy RGB/depth update followed by D0."""
    head, mode = direct_head(label), direct_mode(label)
    is_scene = head == 'official'
    _, kind = DIRECT_RECIPES[label]
    official, hooks, spec, scene, learned, kp = heads
    evaluate_scene = evaluator(pipe, common, heads, 'official') if is_scene else None
    available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].to(target.pose) / 255
    pixelmask = torch.from_numpy(np.array(mask) > 127)[None, None].to(target.pose)

    def setup(observations):
        if enabled:
            d0 = D0Controller(pipe, official if is_scene else learned, hooks, spec, common, available, pixelmask,
                              target.pose, client, 'direct_nrdf', observations)
            d0.set_input_teacher(teacher.folder / 'P_star.npz', teacher.record,
                                 rotation_indices=direct_protocol(label)['direct']['rotation_indices'])
        if mode == 'joint':
            if not enabled:
                raise ValueError('Joint guidance requires its Direct gradient')
            evaluate_joint = evaluator(pipe, common, heads, head)

            def apply_joint(origin, t, sigma, step):
                return joint_step(origin, t, sigma, step, evaluate_joint, target, head, kind, teacher, identity, d0)

            return apply_joint
        if not is_scene:
            controller, evaluate = build_controller(pipe, common, (learned, hooks, spec, kp), target.pose,
                                                    source, mask, observations)
            loss = DepthLoss(target.points, target.hidden, target.pose.device)
            fixed = SimpleNamespace(fixed=dict(relative_depth=target.relative_depth))

        def apply(origin, t, sigma, step):
            gradients, losses = [], []
            if is_scene:
                evaluate_at = lambda value, *, depth: evaluate_scene(value, t, depth=depth)
                observed = observe_passes(evaluate_at, gradients, losses, lambda result: spatial_loss(result[1], target.pose))
                moved, details, eps, pose, depth = update(origin, common['mask'][:1], step,
                    FULL_RECIPES[direct_base(label)], observed, target, None)
                depth = depth[:2] if depth is not None else None

                def reevaluate(value):
                    return evaluate_at(value, depth=False)[:2]
            else:
                observed = observe_passes(evaluate, gradients, losses, lambda result: result[1])
                moved, details, eps, pose, depth, _ = ef_step(direct_base(label), origin, t, sigma, step, controller,
                                                            observed, fixed, loss, None, identity)

                def reevaluate(value):
                    eps, _, _, pose = evaluate(value, t, sigma, depth=False)
                    hooks.clear()
                    return eps, pose

            hooks.clear()

            def direct(value, gradients):
                return d0.advance(value, t, sigma, teacher, gradients)

            return advance_three(moved, details, eps, pose, depth, direct=direct if enabled else None,
                                 reevaluate=reevaluate, gradients=gradients, losses=losses, teacher=teacher)

        return apply

    return setup


def generate_direct(root, case, kind, work, depth_head, pilot, *, joint=False):
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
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
        raise ValueError('Direct input differs from archived SDXL conditions')
    teachers = load_direct_teacher(root, case, kind)
    weights, hashes = verify_weights(root, depth_head)
    scene_path = root / 'readout_sdxl_spatial_depth.pt'
    scene_hash = read_json(root / 'weight_sha256.json')['scene']
    if digest(scene_path) != scene_hash:
        raise ValueError('Official scene readout SHA-256 differs from the Y1 archive')
    loader = load_joint_pipeline if joint else load_pipeline
    pipe, scheduler = loader(host, work, historical)
    common, noise = frozen_inputs(inputs, historical)
    official, hooks, spec = load_head(weights['official'], pipe)
    records = []
    try:
        with package_client(package, work, host) as client:
            labels = [label for label, (_, teacher_kind) in DIRECT_RECIPES.items()
                      if teacher_kind == kind and (direct_mode(label) == 'joint') == joint]
            if pilot:
                labels = labels[:1]
            for label in labels:
                target = teachers.target('cuda')
                is_scene = direct_head(label) == 'official'
                scene = learned = kp = None
                if is_scene:
                    scene = load_head(scene_path, pipe, shared_hooks=hooks, depth=True)
                    _, limb = limb_geometry(read_json(root / 'teachers' / case / 'seed100/target_input.json')['masked_bones'])
                    rgb = np.asarray(source, dtype=np.float32).transpose(2, 0, 1) / 255
                    render, _, _ = client.call('depth_teacher', rgb, target=str(teachers.folder / 'P.npz'), limb_joints=limb)
                    grid = grid_targets(render['inverse_depth'], render['limb'], np.asarray(mask) > 127)
                    target.scene = {key: torch.from_numpy(grid[key]).cuda()
                                    for key in ('body_depth', 'fit', 'limb_depth', 'support')}
                else:
                    kp, _, _, _ = load_kp25d_v2_head(weights[depth_head], pipe, shared_hooks=hooks,
                                                     spatial_path=weights['official'])
                    loaded = load_s25bf(weights['S25bF'], 'S25bF', pipe, hooks, weights['official'],
                                        read_json(root / 'depth_config.json'))
                    learned = rgb_readout(loaded, 'S25bF')
                selected = dict(official=hashes['official'], scene=scene_hash) if is_scene else {
                    key: hashes[key] for key in ('official', 'S25bF', depth_head)}
                identity = dict(head_sha256=selected, fixed_target_sha256=target.pose_sha256,
                                fixed_depth_sha256=target.depth_sha256('official' if is_scene else 'kp25d'),
                                teacher_source_sha256=teachers.record['source_sha256'],
                                P_sha256=teachers.record['P_sha256'], P_star_sha256=teachers.record['P_star_sha256'],
                                P_star_qtarget_sha256=teachers.record['P_star_qtarget_sha256'])
                step_fn = None
                try:
                    step_fn = direct_step_fn(label, pipe, common, (official, hooks, spec, scene, learned, kp),
                                             target, teachers, source, mask, client, identity)
                    for seed in SEEDS[:1] if pilot else SEEDS:
                        records.append(run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed],
                                                      source, mask, old[seed], identity, step_fn))
                finally:
                    if scene is not None and scene[1] is not hooks:
                        scene[1].close()
                    del step_fn, scene, learned, kp, target
                    hooks.clear()
                    torch.cuda.empty_cache()
    finally:
        hooks.close()
    name = 'pilot' if pilot else 'complete'
    write_json(work / f'{name}.json', dict(records=records, trajectories=len(records),
               cuda_peak_reserved_bytes=max(row['cuda_peak_reserved_bytes'] for row in records)))


if __name__ == '__main__':
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('teacher', choices=('or', 'oc'))
    parser.add_argument('shard', choices=('0', '1', 'direct', 'joint'))
    parser.add_argument('--depth-head', choices=('kp25dF', 'kp25d_v2'), default='kp25dF')
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    if args.pilot and (args.shard not in ('direct', 'joint') or (args.teacher, args.case) != ('or', CASES[0])):
        parser.error('Direct and joint pilots use the first case and original teacher')
    root = args.root.resolve()
    worker = output_folder(root, args.case) / 'workers' / f'{args.teacher}{args.shard}'
    worker.mkdir(parents=True, exist_ok=True)
    try:
        with (worker / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.shard in ('direct', 'joint'):
                generate_direct(root, args.case, args.teacher, worker, args.depth_head, args.pilot,
                                joint=args.shard == 'joint')
            else:
                generate(root, args.case, args.teacher, int(args.shard), worker, args.depth_head)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
