"""Generate one shard of the official-depth order batch with the frozen SDXL inputs."""

import argparse
from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import shutil
import time

import numpy as np
from PIL import Image
import torch

from run_case_kp25d_oracle import CASES, PROJECT, SEEDS, frozen_inputs, load_pipeline
from common import digest, read_json, write_json
from depth_direct import save_readouts
from depth_readout import grid_targets, limb_geometry
from engine import differentiable_rgb
from geometry import PARENTS, qangles
from hybrik_service import render_pose
from kp25d_oracle import bone_angles
from model import fixed_rgb_target, forward, load_head
from occluded_teacher import load_teacher
from official_depth_order import RECIPES, VARIANTS, Target, array_hash, update
from seq_depth import RGB, canvas_depth, relative_depth
from t4_geometry import pixels, stitch


def output_folder(root, case):
    return root / 'outputs/stage1' / case.replace('/', '_')


def shard_labels(teacher, shard):
    return tuple(f'{base}_{teacher}' for base in tuple(VARIANTS)[shard::2])


@contextmanager
def package_client(package, work, host):
    # Bind the legacy client to the case package even when runtime modules were
    # already imported by the launcher. The child imports its own packaged runtime.
    spec = importlib.util.spec_from_file_location('official_depth_order_client', package / 'service_client.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.PACKAGE = package
    paths = host['paths']
    repo = Path(paths['hybrik_repo'])
    asset = dict(python=str(Path(paths['conda_envs']) / 'hybrik/bin/python'), repo=str(repo),
                 checkpoint=str(repo / 'pretrained_models/hybrik_hrnet.pth'),
                 config=str(repo / 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                 nrdf_checkpoint=paths['nrdf_checkpoint'])
    write_json(work / 'discovery.json', dict(selected=asset))
    client = module.Client(work, asset, os.environ.get('CUDA_VISIBLE_DEVICES', '0'))
    try:
        yield client
    finally:
        client.close()


def oracle_target(directory, input_dir, historical):
    info = read_json(directory / 'teacher.json')
    archive = directory / 'joints.npz'
    raster = directory / 'oracle_pose.png'
    if (digest(archive) != info['target_sha256'] or digest(raster) != info['raster_sha256']
            or digest(input_dir / 'mask.png') != info['mask_sha256']
            or any(info[key] != historical['teacher'][key] for key in
                   ('source_sha256', 'target_sha256', 'raster_sha256', 'mask_sha256'))):
        raise ValueError(f'T4o_off teacher identity differs: {directory}')
    with np.load(archive, allow_pickle=False) as arrays:
        return info, raster, {name: arrays[name] for name in arrays.files}


class Teacher:
    def __init__(self, client, root, case, kind, black, source, mask, visible, historical):
        self.client, self.black = client, black
        self.available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].cuda().float() / 255
        self.mask = np.asarray(mask) > 127
        self.pixelmask = torch.as_tensor(self.mask, dtype=torch.float32, device='cuda')[None, None]
        self.anchors = pixels(visible['points'])
        self.moving_hidden = np.asarray(black['hidden'])
        oc = root / 'teachers' / case / 'seed100'
        _, self.limb = limb_geometry(read_json(oc / 'target_input.json')['masked_bones'])
        if kind == 'oc':
            raster = oc / 'target_input.png'
            geometry = oc / 'teacher_input.npz'
            points, hidden, xyz = (np.asarray(black[k]) for k in ('points', 'hidden', 'joints3d_m'))
        else:
            folder = root / 'targets' / case
            _, raster, archive = oracle_target(folder, root / 'cases' / case / 'inputs', historical)
            geometry = folder / 'render_geometry.npz'
            if read_json(geometry.with_suffix('.json')) != dict(
                    oracle_sha256=digest(folder / 'teacher.json'), joints_sha256=digest(folder / 'joints.npz'),
                    geometry_sha256=digest(geometry)):
                raise ValueError('Oracle render geometry has stale provenance')
            points, hidden, xyz = (archive[k] for k in ('kp25d', 'hidden', 'joints3d_m'))
        with np.load(geometry, allow_pickle=False) as arrays:
            qtarget = arrays['qtarget']
        self.fixed = Target(0, fixed_rgb_target(raster).cuda(), digest(raster), points, hidden,
                            relative_depth(points[:, 2], np.flatnonzero(hidden)), xyz, qtarget)
        self.geometry_sha256 = digest(geometry)
        self.fixed.scene = self.scene(geometry)

    def scene(self, path, *, moving=False):
        mesh, _, _ = self.client.call('depth_teacher', self.available, target=str(path), limb_joints=self.limb)
        arrays = grid_targets(mesh['inverse_depth'], mesh['limb'], self.mask, allow_empty_limb=moving)
        return {key: torch.from_numpy(arrays[key]).cuda()
                for key in ('body_depth', 'fit', 'limb_depth', 'support')}

    def preview(self, recipe, pipe, value, eps, sigma, step):
        image = differentiable_rgb(pipe, value - sigma * eps, self.available, self.pixelmask)
        full = recipe.target == 'both'
        options = dict(include_t4_points=full)
        if not full:
            options['free_rotations'] = self.black['moving_free_rotations']
        arrays, _, path = self.client.call('target', image, nrdf=True, use_fixed_shape=False,
                                          include_joints3d=True, render_target=False, **options)
        if not full:
            locked = sorted(set(range(21)) - set(options['free_rotations']))
            if not np.array_equal(arrays['q0'][locked], arrays['qtarget'][locked]):
                raise ValueError('E2-style preview changed a locked rotation')
        xyz = arrays['joints3d_teacher']
        xy = arrays['uvtarget'] / 1024
        depth = canvas_depth(xyz, arrays['focal'][0])
        hidden = self.moving_hidden.copy()
        if recipe.head == 'kp25d':
            in_frame = ((xy >= 0) & (xy < 1)).all(axis=1)
            hidden &= in_frame & in_frame[PARENTS]
        pose, pose_hash = self.fixed.pose, self.fixed.pose_sha256
        if full:
            stitched, _ = stitch(self.anchors, arrays['openposetarget'])
            raster = render_pose(stitched)
            pose = torch.from_numpy(raster.transpose(2, 0, 1)[None] - .5).to(value)
            pose_hash = array_hash(pose)
        scene = self.scene(path, moving=True) if recipe.head == 'official' else None
        return Target(step, pose, pose_hash, np.column_stack((xy, depth)), hidden,
                      relative_depth(depth, np.flatnonzero(hidden)), xyz, arrays['qtarget'], scene)


def evaluator(pipe, common, heads, mode):
    from readout_kp25d_v2 import captured_features

    official, pose_hooks, pose_spec, scene, learned, kp = heads
    head = official if mode == 'official' else learned
    extra = {key: common[key] for key in ('text_embeds', 'time_ids')}

    def evaluate(value, timestep, *, depth):
        captured = []

        def capture():
            captured.append(kp(*captured_features(pipe, pose_hooks, timestep)))

        depth_head = scene if depth and mode == 'official' else None
        output = forward(pipe, value, timestep, common['mask'], common['masked_image_latent'],
                         common['context'], extra, pose_hooks, head, use_emb=pose_spec['use_emb'],
                         depth=depth_head, feature_sink=capture if depth and mode == 'kp25d' else None)
        pose_hooks.clear()
        return output if depth_head is not None else (*output, captured[0] if captured else None)

    return evaluate


def depth_frame(maps, head):
    if head == 'official':
        values = (maps[1].mean(0) + 1.) / 2.
    else:
        indices = maps[0, :24].argmax(dim=0, keepdim=True)
        values = maps[0, 24:].gather(0, indices)[0] * 2. + .5
    return Image.fromarray((values.clamp(0, 1) * 255).round().byte().cpu().numpy())


def run_trajectory(output, label, seed, pipe, scheduler_config, heads, common, noise, source, mask,
                   teacher, old, hashes):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    from run_case import tensor_sha

    recipe = RECIPES[label]
    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / kind / tag for kind in ('runs', 'frames', 'observations'))
    stamp = dest / 'complete.json'
    fixed = teacher.fixed
    identity = dict(recipe=recipe.protocol(), head_sha256=hashes, fixed_target_sha256=fixed.pose_sha256,
                    fixed_geometry_sha256=teacher.geometry_sha256, fixed_depth_sha256=fixed.depth_sha256(recipe.head),
                    initial_sha256=old['initial_sha256'], noise_sha256=old['noise_sha256'])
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
    evaluate = evaluator(pipe, common, heads, recipe.head)
    latent_mask = common['mask'][:1]
    known = ~latent_mask.bool().expand_as(z)
    manifest = []
    start = time.perf_counter()
    print('START', output.name, tag, flush=True)
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for i, t in enumerate(scheduler.timesteps):
            step = i + 1
            scheduler.scale_model_input(z, t)
            sigma = scheduler.sigmas[scheduler.step_index].to(z)
            moved, details, eps, pose, depth = update(
                z, latent_mask, step, recipe, lambda value, *, depth: evaluate(value, t, depth=depth), fixed,
                lambda value, epsilon, index: teacher.preview(recipe, pipe, value, epsilon, sigma, index))
            if depth is not None:
                before, after, target = depth
                if not torch.equal(moved[known].view(torch.uint8), z[known].view(torch.uint8)):
                    raise RuntimeError('Guidance changed unmasked latent bytes')
                details['target_hidden_bone_angle_deg'] = (
                    bone_angles(target.joints3d, fixed.joints3d, fixed.hidden)['hybrik_hidden_to_oracle_deg']
                    if target.source_step else 0.)
                rotations = np.unique(PARENTS[fixed.hidden] - 1)
                rotations = rotations[(rotations >= 0) & (rotations < 21)]
                details['target_hidden_rotation_angle_deg'] = (
                    float(qangles(target.qtarget[rotations], fixed.qtarget[rotations]).mean())
                    if target.source_step and rotations.size else 0.)
                save_readouts(observations, step, pose, before)
                depth_frame(before, recipe.head).save(frames / f'depth_before_{i:03d}.png')
                depth_frame(after, recipe.head).save(frames / f'depth_{i:03d}.png')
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
    write_json(stamp, record)
    return record


def generate(root, case, teacher_kind, shard, work):
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf
    from seq_depth_1to1 import rgb_readout

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    host = read_json(root / 'host.json')
    inputs = root / 'cases' / case
    historical = read_json(root / 'references/T4o_off' / output.name / 'protocol.json')
    old_dir = root / 'references/T4o_off' / output.name / 'runs'
    old = {seed: read_json(old_dir / f'T4o_off_seed{seed}/complete.json') for seed in SEEDS}
    black, source, mask = load_teacher(root / 'teachers' / case, package / 'inputs')
    if black['input_sha256'] != historical['input_sha256'] or digest(package / 'inputs/mask.png') != digest(inputs / 'inputs/mask.png'):
        raise ValueError('Teacher input differs from archived SDXL conditions')
    weights = dict(official=Path(host['paths']['spatial_head']),
                   scene=root / 'readout_sdxl_spatial_depth.pt',
                   kp25d_v2=root / 'kp25d_v2_best.pt', S25bF=root / 'S25bF/best.pt')
    hashes = {key: digest(path) for key, path in weights.items()}
    if hashes != read_json(root / 'weight_sha256.json'):
        raise ValueError('Readout checkpoints differ from archived hashes')
    with package_client(package, work, host) as client:
        visible = read_json(package / 'inputs/visible_pose.json')
        teacher = Teacher(client, root, case, teacher_kind, black, source, mask, visible, historical)
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(inputs, historical)
        official, hooks, spec = load_head(weights['official'], pipe)
        scene = None
        try:
            scene = load_head(weights['scene'], pipe, shared_hooks=hooks, depth=True)
            kp, _, _, _ = load_kp25d_v2_head(weights['kp25d_v2'], pipe, shared_hooks=hooks, spatial_path=weights['official'])
            learned = load_s25bf(weights['S25bF'], 'S25bF', pipe, hooks, weights['official'],
                                 read_json(root / 'depth_config.json'))
            heads = official, hooks, spec, scene, rgb_readout(learned, 'S25bF'), kp
            records = [run_trajectory(output, label, seed, pipe, scheduler, heads, common, noise[seed],
                                      source, mask, teacher, old[seed], hashes)
                       for label in shard_labels(teacher_kind, shard) for seed in SEEDS]
            write_json(work / 'complete.json', dict(records=records, trajectories=len(records),
                       allocated_bytes=torch.cuda.max_memory_allocated(), reserved_bytes=torch.cuda.max_memory_reserved()))
        finally:
            if scene is not None and scene[1] is not hooks:
                scene[1].close()
            hooks.close()


if __name__ == '__main__':
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('teacher', choices=('or', 'oc'))
    parser.add_argument('shard', type=int, choices=(0, 1))
    args = parser.parse_args()
    root = args.root.resolve()
    worker = output_folder(root, args.case) / 'workers' / f'{args.teacher}{args.shard}'
    worker.mkdir(parents=True, exist_ok=True)
    try:
        with (worker / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not (worker / 'complete.json').is_file():
                generate(root, args.case, args.teacher, args.shard, worker)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
