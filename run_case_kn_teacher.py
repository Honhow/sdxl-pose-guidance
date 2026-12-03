"""Collect an unguided SDXL prefix or generate the five fixed KN groups."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from run_case_kp25d_oracle import PROJECT, KPReadout, frozen_inputs, load_pipeline
from common import digest, read_json, write_json
from kn_guidance import RECIPES, hidden_loss, search
from kp25d_oracle import CASES, EVERY5, GRID, SEEDS, SIZE, draw_smpl


def package_case(root, case):
    output = root / 'outputs/stage1' / case.replace('/', '_')
    source = root / 'cases' / case
    package = output / 'package'
    inputs = package / 'inputs'
    inputs.mkdir(parents=True, exist_ok=True)
    for path in (PROJECT / 'runtime').glob('*.py'):
        shutil.copyfile(path, package / path.name)
    shutil.copyfile(source / 'reference.json', package / 'reference.json')
    for name in ('available_rgb.png', 'mask.png'):
        shutil.copyfile(source / 'inputs' / name, inputs / name)
    shutil.copyfile(source / 'visible_pose.json', inputs / 'visible_pose.json')
    host = read_json(root / 'host.json')
    repo = Path(host['paths']['hybrik_repo'])
    asset = dict(repo=str(repo), python=str(Path(host['paths']['conda_envs']) / 'hybrik/bin/python'),
                 config=str(repo / 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                 checkpoint=str(repo / 'pretrained_models/hybrik_hrnet.pth'),
                 nrdf_checkpoint=host['paths']['nrdf_checkpoint'])
    write_json(output / 'discovery.json', dict(selected=asset))
    return output


def setup(root, case, output):
    import numpy as np
    import torch
    from PIL import Image
    from model import load_head
    from readout_kp25d_v2 import load_kp25d_v2_head

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU to SDXL')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    host = read_json(root / 'host.json')
    inputs = root / 'cases' / case
    prior = root / 'references/D0t1_off' / output.name
    protocol = read_json(prior / 'protocol.json')
    package = output / 'package/inputs'
    with Image.open(package / 'available_rgb.png') as image, Image.open(package / 'mask.png') as hole:
        source, mask = image.convert('RGB'), hole.convert('L')
    hidden = np.asarray(mask) > 127
    if (source.size != (SIZE, SIZE) or mask.size != source.size or not hidden.any()
            or np.any(np.asarray(source)[hidden]) or digest(package / 'available_rgb.png') != protocol['input_sha256']):
        raise ValueError('Expected the archived black-masked D0 input')
    common, noise = frozen_inputs(inputs, protocol)
    pipe, config = load_pipeline(host, output, protocol)
    official = Path(host['paths']['spatial_head'])
    if digest(official) != read_json(inputs / 'reference.json')['spatial_sha256']:
        raise ValueError('Official head differs from D0')
    head, hooks, spec = load_head(official, pipe)
    kp, _, kp_config, _ = load_kp25d_v2_head(root / 'kp25d_v2_best.pt', pipe, shared_hooks=hooks, spatial_path=official)
    old = {seed: read_json(prior / 'runs' / f'D0t1_off_seed{seed}' / 'complete.json') for seed in SEEDS}
    return protocol, pipe, config, common, noise, source, mask, (head, hooks, spec, kp, kp_config), old


def initialize(pipe, config, noise, old):
    import torch
    from diffusers import EulerDiscreteScheduler
    from run_case import tensor_sha

    torch.manual_seed(100)
    torch.cuda.manual_seed_all(100)
    scheduler = EulerDiscreteScheduler.from_config(config)
    scheduler.set_timesteps(100, device='cuda')
    pipe.scheduler = scheduler
    if [int(round(float(t))) for t in scheduler.timesteps] != list(range(991, 0, -10)):
        raise ValueError('D0 Euler timestep grid changed')
    z = noise.clone() * scheduler.init_noise_sigma
    if (tensor_sha(z), tensor_sha(noise)) != (old['initial_sha256'], old['noise_sha256']):
        raise ValueError('KN trajectory initialization differs from archived D0/B0')
    return scheduler, z


def observe_kp(pipe, hooks, head, common, z, t):
    from model import forward
    from readout_kp25d_v2 import captured_features

    captured = []

    def capture():
        captured.append(head(*captured_features(pipe, hooks, t)))

    extra = {key: common[key] for key in ('text_embeds', 'time_ids')}
    eps, _ = forward(pipe, z, t, common['mask'], common['masked_image_latent'], common['context'],
                     extra, hooks=hooks, feature_sink=capture)
    hooks.clear()
    return eps, captured[0]


def collect(root, case, output, setup_data):
    import torch
    from kn_teacher import CHECK_STEPS, READ_STEPS, confidence
    from readout_kp25d_v2 import decode_maps

    protocol, pipe, config, common, noise, _, _, (_, hooks, _, kp, _), old = setup_data
    checkpoint = digest(root / 'kp25d_v2_best.pt')
    mask_hash = digest(output / 'package/inputs/mask.png')
    extra = {key: common[key] for key in ('text_embeds', 'time_ids')}
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for seed in SEEDS:
            path = root / 'targets' / case / f'seed{seed}/b0_readings.json'
            identity = dict(case=case, seed=seed, input_sha256=protocol['input_sha256'], mask_sha256=mask_hash,
                            conditioning_sha256=protocol['conditioning_sha256'], kp25d_sha256=checkpoint,
                            initial_sha256=old[seed]['initial_sha256'], noise_sha256=old[seed]['noise_sha256'],
                            native_epsilon_exact_checks=max(CHECK_STEPS))
            if path.is_file():
                if any(read_json(path)[key] != value for key, value in identity.items()):
                    raise ValueError('Cached B0 prefix differs from the KN inputs')
                continue
            scheduler, z = initialize(pipe, config, noise[seed], old[seed])
            readings = []
            wanted = set(READ_STEPS) | set(CHECK_STEPS)
            for step, t in enumerate(scheduler.timesteps[:max(CHECK_STEPS)], 1):
                scaled = scheduler.scale_model_input(torch.cat((z, z)), t)
                sample = torch.cat((scaled, common['mask'], common['masked_image_latent']), dim=1)
                u, c = pipe.unet(sample, t, encoder_hidden_states=common['context'],
                                 added_cond_kwargs=extra, return_dict=False)[0].chunk(2)
                native_eps = (u + 7.5 * (c - u)).float()
                hooks.clear()
                eps, maps = observe_kp(pipe, hooks, kp, common, z, t)
                torch.testing.assert_close(eps, native_eps, rtol=0, atol=0)
                if step in wanted:
                    points, log_prob = decode_maps(maps)
                    readings.append(dict(step=step, timestep=float(t), kp25d=points[0].cpu().tolist(),
                                         confidence=confidence(log_prob)[0].cpu().tolist()))
                z = scheduler.step(native_eps, t, z).prev_sample
            write_json(path, dict(identity, source='native CFG, pre-Euler latent', readings=readings))


class KNReadout(KPReadout):
    def maps(self, z, t):
        from readout_kp25d_v2 import inpaint_features

        common = self.common
        features = inpaint_features(self.pipe, self.hooks, z, t, common['mask'][1:2],
                                    common['masked_image_latent'][1:2], common['context'][1:2], self.conditional)
        return self.head(*features)

    def diagnostics(self, maps):
        import torch
        from readout_kp25d_v2 import decode_maps

        delta = (decode_maps(maps)[0] - self.label)[0, self.hidden_tensor[0]]
        xy = torch.linalg.vector_norm(delta[:, :2], dim=-1) * SIZE
        depth = delta[:, 2].abs()
        return dict(hidden_xy_px=float(xy.mean()), hidden_depth_canvas=float(depth.mean()),
                    hidden_joint_xy_px=xy.cpu().tolist(), hidden_joint_depth_canvas=depth.cpu().tolist())

    def measure(self, z, t):
        import torch

        with torch.no_grad():
            return self.diagnostics(self.maps(z, t))

    def direct(self, origin, t):
        import torch
        from resource_guard import check

        check()
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
            probe = origin.detach().clone().requires_grad_(True)
            maps = self.maps(probe, t)
            loss = hidden_loss(maps, self.label, self.hidden_tensor, self.config)
            gradient, = torch.autograd.grad(loss, probe)
        with torch.no_grad():
            before = self.diagnostics(maps.detach())
            after = before

            def objective(candidate):
                nonlocal after
                candidate_maps = self.maps(candidate, t)
                after = self.diagnostics(candidate_maps)
                return float(hidden_loss(candidate_maps, self.label, self.hidden_tensor, self.config))

            moved, info = search(origin, gradient, self.common['mask'][:1], float(loss.detach()), objective)
        info.update(errors_before=before, errors_after=after if info['accepted'] else before)
        return moved, info


def device_memory(client):
    pids = {os.getpid(), client.process.pid}
    result = subprocess.check_output(
        ['nvidia-smi', '-i', os.environ['CUDA_VISIBLE_DEVICES'],
         '--query-compute-apps=pid,used_gpu_memory', '--format=csv,noheader,nounits'],
        text=True, timeout=20)
    usage = {int(pid): int(mib) for line in result.splitlines() if ',' in line
             for pid, mib in (line.split(','),) if int(pid) in pids}
    if set(usage) != pids:
        raise RuntimeError('The leased GPU did not report both KN CUDA processes')
    total = sum(usage.values())
    if total * 1024**2 > 30_000_000_000:
        raise RuntimeError(f'KN crossed the 30 GB GPU cap: {total} MiB across SDXL and HybrIK')
    return total


def trajectory(root, case, output, setup_data, legacy_cls, client, label, seed):
    import numpy as np
    import torch
    from PIL import Image, ImageDraw
    from model import fixed_rgb_target
    from native_runtime import render
    from kp25d_oracle import Recipe as SpatialRecipe
    from readout_kp25d_v2 import decode_maps
    from t4_geometry import pixels

    protocol, pipe, config, common, noise, source, mask, (head, hooks, spec, kp, kp_config), old = setup_data
    recipe = RECIPES[label]
    target = root / 'targets' / case / f'seed{seed}'
    teacher = read_json(target / 'teacher.json')
    frozen = read_json(root / 'stage_teacher_complete.json')['teacher_sha256']
    if digest(target / 'teacher.json') != frozen[f'{case}/seed{seed}']:
        raise ValueError('Teacher differs from the completed teacher-check stage')
    archive, raster = target / 'joints.npz', target / 'kn_pose.png'
    if (digest(archive) != teacher['target_sha256'] or digest(raster) != teacher['raster_sha256']
            or digest(output / 'package/inputs/mask.png') != teacher['mask_sha256']
            or digest(output / 'package/inputs/available_rgb.png') != teacher['input_sha256']['available_rgb.png']):
        raise ValueError('The fixed KN teacher changed')
    with np.load(archive, allow_pickle=False) as arrays:
        points, hidden = arrays['kp25d'], arrays['hidden']
    if not (hidden & ((points[:, :2] >= 0) & (points[:, :2] < 1)).all(axis=-1)).any():
        raise ValueError('No on-canvas hidden kp25d target')
    tag = f'{label}_seed{seed}'
    run, frames, obs = (output / name / tag for name in ('runs', 'frames', 'observations'))
    record_path = run / 'complete.json'
    checkpoint = digest(root / 'kp25d_v2_best.pt')
    identity = dict(case=case, label=label, seed=seed, tag=tag, method=recipe.method, schedule='reciprocal',
                    steps=100, initial_sha256=old[seed]['initial_sha256'], noise_sha256=old[seed]['noise_sha256'],
                    fixed_target_sha256=teacher['target_sha256'], raster_sha256=teacher['raster_sha256'],
                    kp25d_sha256=checkpoint, active_guidance_steps=list(EVERY5))
    if record_path.is_file():
        record = read_json(record_path)
        if (any(record[key] != value for key, value in identity.items())
                or digest(run / 'final_composited.png') != record['final_sha256']):
            raise ValueError(f'Completed KN trajectory changed: {tag}')
        return record
    for path in (run, frames, obs):
        path.mkdir(parents=True, exist_ok=True)
    scheduler, z = initialize(pipe, config, noise[seed], old[seed])
    rgb = np.asarray(source)
    missing = np.asarray(mask) > 127
    available = torch.from_numpy(rgb.copy().transpose(2, 0, 1)).cuda().float()[None] / 255
    pixelmask = torch.from_numpy(missing).cuda()[None, None].float()
    target_rgb = fixed_rgb_target(raster).cuda()
    readout = KNReadout(pipe, common, kp, hooks, kp_config, points, hidden, obs)
    controller = legacy_cls(pipe, head, hooks, spec, common, available, pixelmask, target_rgb, client,
                            recipe.method, obs)
    controller.spatial_optimizer = 'rms'
    controller.spatial_step_size = 1.  # read by spatial_update; RMS uses the reciprocal schedule times the scale
    controller.spatial_schedule = 'reciprocal'
    controller.spatial_step_scale = recipe.scale
    controller.spatial_support = None
    controller.spatial_blur_sigma = 0.
    controller.visible_gate_slack_px = None
    use_d0 = recipe.direct == 'hybrik'
    if use_d0:
        anchors = read_json(output / 'package/inputs/visible_pose.json')['points']
        consensus = read_json(root / 'cases' / case / 'consensus_hybrik.json')['visible_points_px']
        controller.robust_visible_points = pixels(anchors), consensus
        controller.robust_direct_gate = False
        controller.record_hybrik_steps = True
        controller.probe_steps = set(EVERY5)
        controller.t4_study = True
        controller.fixed_spatial_target = True
        controller.expected_steps = 100
        controller.guidance_timesteps = {int(round(float(scheduler.timesteps[step-1]))) for step in EVERY5}
        controller.set_input_teacher(archive, dict(raw_before=teacher['raw_before'], raw_after=teacher['raw_after'],
                                                    accepted_teacher_steps=0, source_step=0),
                                     rotation_indices=list(range(21)))
        legacy_direct = controller.direct_step

        def direct_with_diagnostics(origin, t, sigma):
            before = readout.measure(origin, t)
            moved, info, geometry = legacy_direct(origin, t, sigma, keep=not direct_rows)
            info.update(errors_before=before, errors_after=readout.measure(moved, t) if info['accepted'] else before)
            return moved, info, geometry

        controller.direct_step = direct_with_diagnostics

    manifest, direct_rows, dose, memory = [], [], [], []
    start = time.perf_counter()
    latent_known = ~common['mask'][:1].bool().expand_as(z)
    print('START', case, tag, flush=True)
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for i, t in enumerate(scheduler.timesteps):
            step = i + 1
            scheduler.scale_model_input(z, t)
            sigma = scheduler.sigmas[scheduler.step_index].to(z)
            active = step in EVERY5
            info = {}
            if use_d0:
                # The actual historical D0 controller keeps its observation passes,
                # Spatial-before-Direct order, 21 rotations and native VJP.
                moved, eps = controller(i, t, z, None)
                display = obs / 'spatial_readout' / f'step_{i:03d}.png'
                shutil.copyfile(display, frames / f'readout_{i:03d}.png')
                if active:
                    info = read_json(obs / f'step_{i:03d}.json')
            else:
                moved = z
                if active and recipe.spatial == 'official':
                    moved, info = controller.spatial_step(z, t, sigma, target_rgb)
                if active and recipe.spatial == 'kp25d_v2':
                    moved, info = readout.update(SpatialRecipe('kp25d_v2', scale=recipe.scale), step, z, t)
                if active and recipe.direct:
                    moved, info['direct'] = readout.direct(moved, t)
                if recipe.spatial == 'kp25d_v2':
                    eps, maps = observe_kp(pipe, hooks, kp, common, moved, t)
                    points_px = decode_maps(maps)[0][0, :, :2].cpu().numpy() * SIZE
                    canvas = Image.new('RGB', (SIZE, SIZE))
                    draw_smpl(ImageDraw.Draw(canvas), points_px, hidden)
                    display = canvas.resize((GRID, GRID), Image.Resampling.LANCZOS)
                    info.update(readout.diagnostics(maps))
                else:
                    eps, rgb_readout, _ = controller.evaluate(moved, t, sigma)
                    pixels8 = ((rgb_readout[1] + .5).clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255).round()
                    display = Image.fromarray(pixels8.astype(np.uint8))
                    hooks.clear()
                display.save(frames / f'readout_{i:03d}.png')
                write_json(obs / f'step_{i:03d}.json', dict(step=step, active=active, **info))
            if active and recipe.spatial:
                dose.append(info['spatial_step_size'])
            if active and recipe.direct:
                direct_rows.append(dict(step=step, **info['direct']))
            if not torch.equal(z[latent_known].view(torch.uint8), moved[latent_known].view(torch.uint8)):
                raise RuntimeError('KN guidance modified known latent bytes')
            preview, _ = render(pipe, moved - sigma * eps)
            preview.save(frames / f'raw_{i:03d}.png')
            Image.composite(preview, source, mask).save(frames / f'composite_{i:03d}.png')
            manifest.append(dict(index=i, step=step, timestep=float(t), kind='decoded clean estimate'))
            z = scheduler.step(eps, t, moved).prev_sample
            if active or step == 100:
                memory.append(dict(step=step, total_mib=device_memory(client)))
            if step == 1 or step % 5 == 0:
                print('STEP', tag, step, round(time.perf_counter() - start, 1), flush=True)
        raw, _ = render(pipe, z)
    composite = Image.composite(raw, source, mask)
    if not np.array_equal(np.asarray(composite)[~missing], rgb[~missing]):
        raise RuntimeError('KN generation modified known RGB pixels')
    raw.save(run / 'final_raw.png')
    composite.save(run / 'final_composited.png')
    raw.save(frames / 'raw_099.png')
    composite.save(frames / 'composite_099.png')
    manifest[-1]['kind'] = 'actual final output'
    for row in manifest:
        i = row['index']
        row.update(raw_sha256=digest(frames / f'raw_{i:03d}.png'),
                   composite_sha256=digest(frames / f'composite_{i:03d}.png'))
    if use_d0:
        controller.finish()
    write_json(frames / 'manifest.json', manifest)
    if recipe.direct:
        if [row['step'] for row in direct_rows] != list(EVERY5):
            raise RuntimeError('Missing Direct diagnostics')
        write_json(obs / 'direct.json', direct_rows)
    record = dict(identity, sum_step_sizes=sum(dose), final_sha256=digest(run / 'final_composited.png'),
                  wall_seconds=time.perf_counter() - start, combined_gpu_memory=memory,
                  max_sampled_gpu_mib=max(row['total_mib'] for row in memory))
    write_json(record_path, record)
    torch.cuda.empty_cache()
    return record


def generate(root, case, output, setup_data):
    import torch
    import service_client
    from engine import Controller
    from spatial_update import install

    class LegacyController(Controller):
        pass

    install(LegacyController)
    protocol = setup_data[0]
    keys = ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength', 'computation',
            'latent_noise_FP16_rounded', 'model', 'prompt', 'missing_rgb', 'hidden_RGB_used')
    run_protocol = {key: protocol[key] for key in keys}
    run_protocol.update(source_skeleton_used=False, teacher_from_original=False, teacher_source_step=0,
                        order='Spatial then Direct where enabled',
                        gpu_memory=dict(cap_bytes=30_000_000_000, sampling='after guided steps and final Euler step'),
                        methods=[[label, rule.method, 'reciprocal'] for label, rule in RECIPES.items()],
                        recipes={label: rule.protocol() for label, rule in RECIPES.items()})
    write_json(output / 'protocol.json', run_protocol)
    service_client.PACKAGE = output / 'package'
    client = service_client.Client(output, read_json(output / 'discovery.json')['selected'],
                                   os.environ['CUDA_VISIBLE_DEVICES'])
    try:
        records = [trajectory(root, case, output, setup_data, LegacyController, client, label, seed)
                   for label in RECIPES for seed in SEEDS]
        write_json(output / 'memory_usage.json', dict(allocated_bytes=torch.cuda.max_memory_allocated(),
                                                     reserved_bytes=torch.cuda.max_memory_reserved()))
        write_json(output / 'complete.json', dict(records=records, trajectories=len(records)))
    finally:
        client.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('mode', choices=('read', 'generate'))
    args = parser.parse_args()
    folder = args.root.resolve()
    out = package_case(folder, args.case)
    if args.mode == 'generate' and (out / 'complete.json').is_file():
        raise SystemExit(0)
    try:
        data = setup(folder, args.case, out)
        try:
            (collect if args.mode == 'read' else generate)(folder, args.case, out, data)
        finally:
            data[-2][1].close()
    except Exception as error:
        from resource_guard import is_memory_error
        from select_gpu import InsufficientFreeMemory
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(75) from error
        raise
