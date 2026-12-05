"""Generate the six skeleton-depth Spatial groups on the archived oracle protocol."""

import argparse
from pathlib import Path
import os
import shutil
import sys
import time

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT / 'runtime'))

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from depth_readout import depth_loss, fit_alignment
from kp25d_oracle import CASES, SEEDS
from model import fixed_rgb_target, forward, load_head, spatial_loss
from readout_pose2d import verify_checkpoint
from readout_skel25d import GRID, RECIPES, STEP_RULE, bone_errors, load_head as load_skel, sample_depth
from run_case_kp25d_oracle import MATCHED, frozen_inputs, load_pipeline
from spatial_update import combine_normalized_gradients, mask_rms, rms_candidate


class SpatialReadout:
    def __init__(self, pipe, common, models, hooks, recipe, target_rgb, teacher, scale, box):
        self.pipe, self.common, self.models, self.hooks = pipe, common, models, hooks
        self.recipe, self.target_rgb, self.teacher, self.scale, self.box = recipe, target_rgb, teacher, scale, box
        self.mask = common['mask'][:1]
        self.extra = {key: common[key] for key in ('text_embeds', 'time_ids')}
        self.rgb_head, self.rgb_spec = models[recipe.rgb or 'official']
        self.scene = recipe.depth == 'scene'
        device = target_rgb.device
        self.geometry = {key: torch.from_numpy(teacher[key]).to(device)
                         for key in ('body_depth', 'fit', 'limb_depth', 'support')} if self.scene else {}
        self.depth_target = torch.from_numpy(teacher['depth'])[None, None].to(device)
        xy = teacher['openpose18_px']
        self.hidden = ((xy >= box[:2]) & (xy < box[2:])).all(axis=-1)
        cols = (np.arange(GRID) + .5) * (1024 / GRID)
        self.pixel_mask = torch.from_numpy(((cols[None, :] >= box[0]) & (cols[None, :] < box[2]) &
                                           (cols[:, None] >= box[1]) & (cols[:, None] < box[3]))).to(device)
        self.hidden_ink = teacher['ink'] & self.hidden[teacher['owners'].clip(min=0)]

    def predict(self, latent, timestep):
        depth_parts = []

        def readout(features, embedding):
            rgb = self.rgb_head(features, embedding)
            if self.recipe.rgb == 'S25b':
                depth_parts.append(rgb[:, 3:])
                return rgb[:, :3]
            if self.recipe.depth == 'S25a':
                depth_parts.append(self.models['S25a'][0](features, embedding))
            return rgb

        try:
            args = (self.pipe, latent, timestep, self.common['mask'], self.common['masked_image_latent'],
                    self.common['context'], self.extra)
            if self.scene:
                return forward(*args, hooks=self.hooks, head=self.rgb_head, use_emb=self.rgb_spec['use_emb'],
                               depth=self.models['scene'])
            eps, rgb = forward(*args, hooks=self.hooks, head=readout, use_emb=self.rgb_spec['use_emb'])
            depth = torch.cat(depth_parts) if depth_parts else None
            if depth is not None and (depth.shape != (2, 1, GRID, GRID) or not torch.isfinite(depth).all()):
                raise RuntimeError('Invalid skeleton depth readout')
            return eps, rgb, depth
        finally:
            self.hooks.clear()

    def depth_objective(self, depth, aligned=None):
        if not self.scene:
            return spatial_loss(depth, self.depth_target), aligned, {}
        info = {}
        if aligned is None:
            aligned, info = fit_alignment(depth, self.geometry['body_depth'], self.geometry['fit'],
                                          self.geometry['limb_depth'])
        return depth_loss(depth, aligned, self.geometry['support']), aligned, info

    def update(self, origin, t, step):
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
            latent = origin.detach().clone().requires_grad_(True)
            _, rgb, depth = self.predict(latent, t)
            pose = spatial_loss(rgb, self.target_rgb) if self.recipe.rgb else None
            dep, aligned, details = self.depth_objective(depth) if self.recipe.depth else (None, None, {})
            if pose is not None and dep is not None:
                pose_grad, = torch.autograd.grad(pose, latent, retain_graph=True)
                depth_grad, = torch.autograd.grad(dep, latent)
                gradient, diagnostics = combine_normalized_gradients(pose_grad, depth_grad, self.mask, 1.)
                details.update(diagnostics)
            else:
                gradient, = torch.autograd.grad(pose if pose is not None else dep, latent)
        rate = STEP_RULE.step_size(step)
        moved, rms = rms_candidate(origin, gradient, self.mask, rate)
        details.update(spatial_step_size=rate, optimizer_steps=1, gradient_mask_rms=float(rms),
                       rgb_before=float(pose.detach()) if pose is not None else None,
                       depth_before=float(dep.detach()) if dep is not None else None,
                       spatial_actual_update_rms=float(mask_rms(moved - origin, self.mask)))
        return moved, aligned, details

    def observe(self, origin, t, aligned):
        eps, rgb, depth = self.predict(origin, t)
        details = dict(rgb_after=float(spatial_loss(rgb, self.target_rgb)),
                       hidden_rgb_mse=float((rgb[1, :, self.pixel_mask] - self.target_rgb[0, :, self.pixel_mask]).square().mean()))
        if depth is not None:
            objective, _, info = self.depth_objective(depth, aligned)
            details.update(depth_after=float(objective), **info)
            if not self.scene:
                predicted = depth[1, 0].cpu().numpy()
                target = self.teacher
                read_depth = sample_depth(predicted, target['openpose18_px'], target['ink']) / self.scale
                valid = self.hidden & np.isfinite(read_depth)
                errors = np.abs(read_depth[valid] - target['openpose_z'][valid])
                pixel_errors = np.abs(predicted[self.hidden_ink] - target['depth'][self.hidden_ink]) / self.scale
                angles, eligible = bone_errors(target['openpose18_px'], read_depth, target['openpose_z'], self.box)
                details.update(hidden_mean_depth_error_canvas=float(errors.mean()) if errors.size else None,
                               hidden_foreground_l1_canvas=float(pixel_errors.mean()) if pixel_errors.size else None,
                               hidden_readout_bone_deg=float(angles.mean()) if angles.size else None,
                               hidden_readout_bones=int(angles.size), eligible_readout_bones=eligible,
                               hidden_depth_joints=int(valid.sum()),
                               joints_depth_canvas=[float(value) if np.isfinite(value) else None for value in read_depth])
        rgb8 = ((rgb[1] + .5).clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255).round().astype(np.uint8)
        depth8 = None if depth is None else np.rint((depth[1].mean(0).cpu().numpy().clip(-1, 1) + 1.) * 127.5).astype(np.uint8)
        display = depth8 if self.recipe.rgb is None else rgb8
        return eps, Image.fromarray(display), None if depth8 is None else Image.fromarray(depth8), details


def trajectory(output, label, seed, pipe, scheduler_config, readout, noise, source, mask, fixed_target, old):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    from run_case import tensor_sha

    tag = f'{label}_seed{seed}'
    dest, frames, observations = (output / name / tag for name in ('runs', 'frames', 'observations'))
    record_path = dest / 'complete.json'
    if record_path.is_file():
        record = read_json(record_path)
        if (record['fixed_target_sha256'] != fixed_target
                or record['final_sha256'] != digest(dest / 'final_composited.png')
                or record['head_sha256'] != old['head_sha256']):
            raise ValueError(f'Completed trajectory provenance changed: {tag}')
        return record
    for folder in (dest, frames, observations):
        folder.mkdir(parents=True, exist_ok=True)
    scheduler = EulerDiscreteScheduler.from_config(scheduler_config)
    scheduler.set_timesteps(100, device='cuda')
    pipe.scheduler = scheduler
    if list(map(lambda t: int(round(t)), scheduler.timesteps.tolist())) != list(range(991, 0, -10)):
        raise ValueError('T4o Euler timetable differs')
    z = noise.clone() * scheduler.init_noise_sigma
    initial, noise_hash = tensor_sha(z), tensor_sha(noise)
    if (initial, noise_hash) != (old['initial_sha256'], old['noise_sha256']):
        raise ValueError(f'Initial noise differs from T4o_off: {tag}')
    trace, frames_manifest = [], []
    known_latent = ~readout.mask.bool().expand_as(z)
    known_rgb = np.asarray(mask) <= 127
    start = time.perf_counter()
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for i, t in enumerate(scheduler.timesteps):
            step = i + 1
            scheduler.scale_model_input(z, t)
            sigma = scheduler.sigmas[scheduler.step_index].to(z)
            active = step in STEP_RULE.steps
            moved, aligned, info = readout.update(z, t, step) if active else (z, None, {})
            if active and not torch.equal(z[known_latent].view(torch.uint8), moved[known_latent].view(torch.uint8)):
                raise RuntimeError('Spatial changed the known latent bytes')
            eps, rgb_readout, depth_readout, diagnostics = readout.observe(moved, t, aligned)
            preview, _ = render(pipe, moved - sigma * eps)
            preview.save(frames / f'raw_{i:03d}.png')
            Image.composite(preview, source, mask).save(frames / f'composite_{i:03d}.png')
            rgb_readout.save(frames / f'readout_{i:03d}.png')
            if depth_readout is not None:
                depth_readout.save(frames / f'depth_{i:03d}.png')
            z = scheduler.step(eps, t, moved).prev_sample
            info.update(diagnostics)
            row = dict(index=i, step=step, timestep=float(t), active=active, state='post-Spatial, pre-Euler', **info)
            write_json(observations / f'step_{i:03d}.json', row)
            trace.append(row)
            frames_manifest.append(dict(index=i, step=step, timestep=float(t), kind='decoded clean estimate'))
            if step == 1 or step % 5 == 0:
                print('STEP', tag, step, round(time.perf_counter() - start, 1), flush=True)
        raw, _ = render(pipe, z)
    composite = Image.composite(raw, source, mask)
    if not np.array_equal(np.asarray(composite)[known_rgb], np.asarray(source)[known_rgb]):
        raise RuntimeError('Known RGB pixels changed')
    for image, name in ((raw, 'raw'), (composite, 'composited')):
        image.save(dest / f'final_{name}.png')
    raw.save(frames / 'raw_099.png')
    composite.save(frames / 'composite_099.png')
    frames_manifest[-1]['kind'] = 'actual final output'
    for row in frames_manifest:
        i = row['index']
        row.update(raw_sha256=digest(frames / f'raw_{i:03d}.png'),
                   composite_sha256=digest(frames / f'composite_{i:03d}.png'))
    write_json(frames / 'manifest.json', frames_manifest)
    record = dict(label=label, seed=seed, tag=tag, method='spatial', schedule=STEP_RULE.schedule, steps=100,
                  initial_sha256=initial, noise_sha256=noise_hash, fixed_target_sha256=fixed_target,
                  head_sha256=old['head_sha256'], active_guidance_steps=[row['step'] for row in trace if row['active']],
                  sum_step_sizes=sum(row.get('spatial_step_size', 0.) for row in trace),
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start)
    write_json(record_path, record)
    torch.cuda.empty_cache()
    return record


def generate(root, case):
    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU')
    host = read_json(root / 'host.json')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    inputs = root / 'cases' / case
    flat = case.replace('/', '_')
    output = root / 'outputs/stage1' / flat
    archive = root / 'references/T4o_off' / flat
    historical = read_json(archive / 'protocol.json')
    package_inputs = output / 'package/inputs'
    package_inputs.mkdir(parents=True, exist_ok=True)
    for name in ('available_rgb.png', 'mask.png'):
        shutil.copyfile(inputs / 'inputs' / name, package_inputs / name)
    shutil.copyfile(archive / 'visible_pose.json', package_inputs / 'visible_pose.json')
    with Image.open(package_inputs / 'available_rgb.png') as image, Image.open(package_inputs / 'mask.png') as hole:
        source, mask = image.convert('RGB'), hole.convert('L')
    targets = root / 'targets' / case
    teacher = read_json(targets / 'teacher.json')
    depth_meta = read_json(targets / 'depth_teacher.json')
    archive_depth = targets / 'depth_targets.npz'
    calibration = read_json(root / 'depth_config.json')
    if (source.size != (1024, 1024) or mask.size != source.size or not np.any(np.asarray(mask) > 127)
            or np.any(np.asarray(source)[np.asarray(mask) > 127])
            or digest(package_inputs / 'available_rgb.png') != historical['input_sha256']
            or digest(targets / 'oracle_pose.png') != teacher['raster_sha256']
            or digest(package_inputs / 'mask.png') != teacher['mask_sha256']
            or digest(archive_depth) != depth_meta['sha256']
            or depth_meta['identity']['oracle_sha256'] != teacher['target_sha256']
            or depth_meta['identity']['calibration'] != calibration):
        raise ValueError('Fixed teacher or SDXL inputs changed')
    with np.load(archive_depth, allow_pickle=False) as pack:
        geometry = {key: pack[key] for key in pack.files}
    common, noise = frozen_inputs(inputs, historical)
    pipe, scheduler = load_pipeline(host, output, historical)
    official = Path(host['paths']['spatial_head'])
    scene = Path(host['paths']['scene_depth_head'])
    p2b = root / 'checkpoints/P2b.pt'
    paths = dict(official=official, scene=scene, P2b=p2b, **{name: root / name / 'best.pt' for name in ('S25a', 'S25b')})
    hashes = {key: digest(path) for key, path in paths.items()}
    prior = read_json(root / 'checkpoint_sources.json')
    expected = dict(official=historical['head_sha256']['official'], scene=read_json(root / 'scene_reference.json')['sha256'],
                    P2b=prior['P2b']['sha256'], **{name: read_json(root / name / 'complete.json')['checkpoint_sha256']
                                                   for name in ('S25a', 'S25b')})
    if hashes != expected:
        raise ValueError('Readout checkpoint hashes changed')
    official_head, hooks, spec = load_head(official, pipe)
    scene_hooks = hooks
    try:
        scene_model = load_head(scene, pipe, shared_hooks=hooks, depth=True)
        scene_hooks = scene_model[1]
        if scene_model[2]['control_range'] != depth_meta['identity']['scene_reference']['control_range']:
            raise ValueError('Scene depth control range changed')
        verify_checkpoint(p2b, official, pipe.unet, 'P2b')
        p2b_head, p2b_hooks, p2b_spec = load_head(p2b, pipe, shared_hooks=hooks)
        if p2b_hooks is not hooks:
            p2b_hooks.close()
            raise ValueError('P2b feature hooks differ from the official pose head')
        models = {'official': (official_head, spec), 'scene': scene_model, 'P2b': (p2b_head, p2b_spec)}
        for name in ('S25a', 'S25b'):
            models[name] = (load_skel(paths[name], name, pipe, hooks, official, calibration), spec)
        target_rgb = fixed_rgb_target(targets / 'oracle_pose.png').cuda()
        protocol = {key: historical[key] for key in (*MATCHED, 'model', 'prompt', 'missing_rgb')}
        protocol.update(host_alias='ws2auto', methods=[[label, 'spatial', STEP_RULE.schedule] for label in RECIPES],
                        source_skeleton_used=False, teacher_from_original=True, teacher_source_step=0, teacher=teacher,
                        scheduler=scheduler, recipes={label: recipe.protocol() for label, recipe in RECIPES.items()},
                        head_sha256=hashes, depth_teacher_sha256=depth_meta['sha256'])
        write_json(output / 'protocol.json', protocol)
        reference = {seed: read_json(archive / 'runs' / f'T4o_off_seed{seed}' / 'complete.json') for seed in SEEDS}
        records = []
        for label, recipe in RECIPES.items():
            observer = SpatialReadout(pipe, common, models, hooks, recipe, target_rgb, geometry,
                                      calibration['scale'], teacher['mask_box'])
            target_hash = depth_meta['sha256'] if recipe.depth else teacher['target_sha256']
            used = {name: hashes[name] for name in (recipe.rgb or 'official', recipe.depth) if name is not None}
            for seed in SEEDS:
                old = dict(reference[seed], head_sha256=used)
                records.append(trajectory(output, label, seed, pipe, scheduler, observer, noise[seed], source, mask,
                                          target_hash, old))
        write_json(output / 'memory_usage.json', dict(allocated_bytes=torch.cuda.max_memory_allocated(),
                                                     reserved_bytes=torch.cuda.max_memory_reserved()))
        write_json(output / 'complete.json', dict(records=records, trajectories=len(records)))
    finally:
        hooks.close()
        if scene_hooks is not hooks:
            scene_hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('case', choices=CASES)
    args = parser.parse_args()
    try:
        generate(args.batch.resolve(), args.case)
    except Exception as error:
        from resource_guard import is_memory_error
        if is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(75) from error
        raise
