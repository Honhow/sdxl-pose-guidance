"""Generate the five oracle Spatial groups using the archived T4a SDXL inputs."""

import argparse
from pathlib import Path
import shutil
import sys
import time

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT / 'runtime'))

from common import digest, read_json, write_json
from kp25d_oracle import CASES, GRID, KP_SOURCE, RECIPES, SEEDS

MATCHED = ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength',
           'computation', 'latent_noise_FP16_rounded', 'hidden_RGB_used')
CONDITIONING = ('context', 'text_embeds', 'time_ids', 'mask', 'masked_image_latent')
ALLOCATOR_LIMIT = 25_000_000_000


def cpu_head_preflight(checkpoint):
    import torch
    from readout_kp25d_v2 import KP25DV2Head

    saved = torch.load(checkpoint, map_location='cpu', weights_only=True)
    cfg = saved['config']
    if any(cfg[key] != value for key, value in dict(
            xy_weight=1., depth_weight=1., hidden_weight=2., heatmap_weight=.1, sigma=2.).items()):
        raise ValueError('Checkpoint loss settings differ from kp25d v2 training')
    head = KP25DV2Head(cfg, 'cpu').eval().requires_grad_(False)
    head.load_state_dict(saved['head'], strict=True)
    print('kp25d v2 checkpoint loaded on CPU', digest(checkpoint), flush=True)


def load_pipeline(host, output, reference):
    import torch
    from diffusers import AutoPipelineForInpainting
    from low_memory import cuda_sampling_class
    from select_gpu import allocation_plan
    from sequential_cfg import install

    free, total = torch.cuda.mem_get_info()
    budget = allocation_plan(free, total, shared=False)
    limit = min(budget['pytorch_allocator_limit_bytes'], ALLOCATOR_LIMIT)
    torch.cuda.set_per_process_memory_fraction(limit / total)
    torch.cuda.reset_peak_memory_stats()
    write_json(output / 'memory_plan.json', dict(budget, pytorch_allocator_limit_bytes=limit,
                                                 fraction=limit / total))
    for flags in (torch.backends, torch.backends.cuda.matmul, torch.backends.cudnn, torch.backends.cudnn.conv):
        flags.fp32_precision = 'ieee'
    manifest = read_json(PROJECT / 'model_manifest.json')
    model = manifest['model']
    if any(model[key] != reference['model'][key] for key in ('repo', 'revision', 'files')):
        raise ValueError('SDXL manifest differs from the T4a archive')
    snapshot = Path(host['paths']['sdxl_snapshot'])
    if snapshot.name != model['revision']:
        raise ValueError('Unexpected SDXL snapshot directory')
    for name, metadata in model['files'].items():
        if digest(snapshot / name) != metadata['sha256']:
            raise ValueError(f'SDXL weight changed: {name}')
    pipe = AutoPipelineForInpainting.from_pretrained(
        str(snapshot), torch_dtype=torch.float16, variant='fp16', use_safetensors=True,
        local_files_only=True, add_watermarker=False)
    pipe.unet.to('cuda', dtype=torch.float32)
    pipe.vae.to('cuda', dtype=torch.float32)
    for encoder in (pipe.text_encoder, pipe.text_encoder_2):
        encoder.to('cpu', dtype=torch.float32)
    pipe.__class__ = cuda_sampling_class(type(pipe))
    pipe.set_progress_bar_config(disable=True)
    for module in (pipe.unet, pipe.vae, pipe.text_encoder, pipe.text_encoder_2):
        module.eval().requires_grad_(False)
    pipe.unet.enable_gradient_checkpointing()
    pipe.vae.enable_gradient_checkpointing()
    install(pipe)
    return pipe, manifest['scheduler']


def frozen_inputs(folder, protocol):
    import numpy as np
    import torch
    from run_case import tensor_sha

    with np.load(folder / 'frozen_conditioning.npz', allow_pickle=False) as archive:
        common = {key: torch.from_numpy(archive[key].copy()).to('cuda', torch.float32) for key in CONDITIONING}
    if {key: tensor_sha(value) for key, value in common.items()} != protocol['conditioning_sha256']:
        raise ValueError('Frozen tensors differ from T4a')
    with np.load(folder / 'inputs/noise_fields.npz', allow_pickle=False) as archive:
        noise = {seed: torch.from_numpy(archive[str(seed)].copy()).to('cuda', torch.float32).half().float()
                 for seed in SEEDS}
    return common, noise


class KPReadout:
    def __init__(self, pipe, common, head, hooks, config, points, hidden, save):
        import torch

        self.pipe, self.common, self.head, self.hooks = pipe, common, head, hooks
        self.config, self.points, self.hidden = config, points, hidden
        self.extra = {key: common[key] for key in ('text_embeds', 'time_ids')}
        self.conditional = {key: value[1:2] for key, value in self.extra.items()}
        self.label = torch.as_tensor(points, device='cuda')[None]
        self.hidden_tensor = torch.as_tensor(hidden, device='cuda')[None]
        self.save = save

    def update(self, recipe, step, origin, timestep):
        import torch
        from readout_kp25d_v2 import inpaint_features, kp25d_v2_loss
        from spatial_update import masked_adamw_step, rms_candidate, mask_rms

        mask = self.common['mask'][:1]
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
            value = origin.detach().clone().requires_grad_(True)
            features = inpaint_features(self.pipe, self.hooks, value, timestep, self.common['mask'][1:2],
                                        self.common['masked_image_latent'][1:2], self.common['context'][1:2],
                                        self.conditional)
            loss = kp25d_v2_loss(self.head(*features), self.label, self.hidden_tensor, self.config)
            gradient, = torch.autograd.grad(loss, value)
        lr = recipe.step_size(step)
        if recipe.schedule == 'official_adamw':
            moved, rms = masked_adamw_step(value, origin, gradient, mask, lr)
        else:
            moved, rms = rms_candidate(origin, gradient, mask, lr)
        return moved, dict(spatial_before=float(loss.detach()), spatial_step_size=lr, optimizer_steps=1,
                           gradient_mask_rms=float(rms), spatial_actual_update_rms=float(mask_rms(moved-origin, mask)))

    def observe(self, origin, timestep, step):
        import numpy as np
        from PIL import Image, ImageDraw
        from kp25d_oracle import FIGURE_STEPS, SIZE, draw_smpl
        from model import forward
        from readout_kp25d_v2 import captured_features, decode_maps, kp25d_v2_loss

        captured = []

        def capture():
            captured.append(self.head(*captured_features(self.pipe, self.hooks, timestep)))

        common = self.common
        eps, _ = forward(self.pipe, origin, timestep, common['mask'], common['masked_image_latent'],
                         common['context'], self.extra, hooks=self.hooks, feature_sink=capture)
        maps, = captured
        self.hooks.clear()
        decoded, log_probability = decode_maps(maps)
        predicted = decoded[0].cpu().numpy()
        difference = predicted - self.points
        regions = self.hidden
        xy_error = np.linalg.norm(difference[:, :2], axis=-1) * SIZE
        depth_error = np.abs(difference[:, 2])
        diagnostics = dict(joints_canvas_fraction=predicted.tolist(), hidden_joint_indices=np.flatnonzero(regions).tolist(),
                           hidden_xy_error_px=xy_error[regions].tolist(),
                           hidden_depth_error_canvas=depth_error[regions].tolist(),
                           hidden_mean_xy_error_px=float(xy_error[regions].mean()),
                           hidden_mean_depth_error_canvas=float(depth_error[regions].mean()),
                           spatial_after=float(kp25d_v2_loss(maps, self.label, self.hidden_tensor, self.config)))
        if step in FIGURE_STEPS:
            logp = log_probability[0]
            peak_normalized = (logp - logp.amax(dim=(-2, -1), keepdim=True)).exp()
            np.savez_compressed(self.save / f'heatmaps_{step:03d}.npz', probability=peak_normalized.cpu().numpy())
        display = Image.new('RGB', (SIZE, SIZE))
        draw_smpl(ImageDraw.Draw(display), predicted[:, :2] * SIZE, regions)
        return eps, display.resize((GRID, GRID), Image.Resampling.LANCZOS), diagnostics


def run_trajectory(output, label, seed, pipe, scheduler_config, heads, common, noise, source, mask,
                   teacher, target_rgb, old):
    import numpy as np
    from PIL import Image
    import torch
    from diffusers import EulerDiscreteScheduler
    from engine import Controller
    from model import spatial_loss
    from native_runtime import render
    from run_case import tensor_sha
    from spatial_update import install

    recipe = RECIPES[label]
    tag = f'{label}_seed{seed}'
    dest = output / 'runs' / tag
    frames = output / 'frames' / tag
    observations = output / 'observations' / tag
    record_path = dest / 'complete.json'
    if record_path.is_file():
        record = read_json(record_path)
        if (record['fixed_target_sha256'] != teacher['target_sha256'] or
                digest(dest / 'final_composited.png') != record['final_sha256']):
            raise ValueError(f'Completed trajectory changed: {tag}')
        return record
    for folder in (dest, frames, observations):
        folder.mkdir(parents=True, exist_ok=True)

    class OfficialController(Controller):
        pass

    install(OfficialController)
    scheduler = EulerDiscreteScheduler.from_config(scheduler_config)
    scheduler.set_timesteps(100, device='cuda')
    pipe.scheduler = scheduler
    if list(map(lambda t: int(round(t)), scheduler.timesteps.tolist())) != list(range(991, 0, -10)):
        raise ValueError('T4a Euler timestep grid changed')
    z = noise.clone() * scheduler.init_noise_sigma
    initial, noise_hash = tensor_sha(z), tensor_sha(noise)
    if (initial, noise_hash) != (old['initial_sha256'], old['noise_sha256']):
        raise ValueError(f'Trajectory initialization differs from T4a: seed {seed}')
    kp = recipe.head == 'kp25d_v2'
    head, hooks, config = heads[recipe.head]
    if kp:
        controller = KPReadout(pipe, common, head, hooks, config, np.array(teacher['points'], np.float32),
                               np.array(teacher['hidden_joints'], bool), observations)
    else:
        controller = OfficialController(pipe, head, hooks, config, common, None, None, target_rgb,
                                        None, 'spatial', observations)
        controller.spatial_optimizer = 'official_adamw' if recipe.schedule == 'official_adamw' else 'rms'
        controller.spatial_step_size = .02
        controller.spatial_schedule = recipe.schedule
        controller.spatial_step_scale = recipe.scale

    manifest, trace = [], []
    start = time.perf_counter()
    inpaint = common['mask'][:1].bool().expand_as(z)
    available = np.asarray(source)
    pixels_hidden = np.asarray(mask) > 127
    print('START', output.name, tag, flush=True)
    with torch.no_grad(), torch.autocast('cuda', enabled=False):
        for i, t in enumerate(scheduler.timesteps):
            step = i + 1
            scheduler.scale_model_input(z, t)
            sigma = scheduler.sigmas[scheduler.step_index].to(z)
            moved, details = z, {}
            active = step in recipe.steps
            if active:
                if kp:
                    moved, details = controller.update(recipe, step, z, t)
                else:
                    moved, details = controller.spatial_step(z, t, sigma, target_rgb)
                if not torch.equal(moved[~inpaint].view(torch.uint8), z[~inpaint].view(torch.uint8)):
                    raise RuntimeError('Spatial changed known latent bytes')
            if kp:
                eps, readout, diagnostic = controller.observe(moved, t, step)
                details.update(diagnostic)
            else:
                eps, rgb, _ = controller.evaluate(moved, t, sigma)
                details['spatial_after'] = float(spatial_loss(rgb, target_rgb))
                rgb8 = ((rgb[1].float() + .5).clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255).round()
                readout = Image.fromarray(rgb8.astype(np.uint8))
                hooks.clear()
            preview, _ = render(pipe, moved - sigma * eps)
            preview.save(frames / f'raw_{i:03d}.png')
            Image.composite(preview, source, mask).save(frames / f'composite_{i:03d}.png')
            readout.save(frames / f'readout_{i:03d}.png')
            z = scheduler.step(eps, t, moved).prev_sample
            row = dict(index=i, step=step, timestep=float(t), active=active,
                       state='post-Spatial, pre-Euler', **details)
            write_json(observations / f'step_{i:03d}.json', row)
            trace.append(row)
            manifest.append(dict(index=i, step=step, timestep=float(t), kind='decoded clean estimate'))
            if step == 1 or step % 5 == 0:
                print('STEP', tag, step, round(time.perf_counter() - start, 1), flush=True)
        raw, _ = render(pipe, z)
    raw.save(dest / 'final_raw.png')
    composite = Image.composite(raw, source, mask)
    if not np.array_equal(np.asarray(composite)[~pixels_hidden], available[~pixels_hidden]):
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
    record = dict(label=label, seed=seed, tag=tag, method='spatial', schedule=recipe.schedule, steps=100,
                  initial_sha256=initial, noise_sha256=noise_hash, fixed_target_sha256=teacher['target_sha256'],
                  active_guidance_steps=[row['step'] for row in trace if row['active']],
                  sum_step_sizes=sum(row.get('spatial_step_size', 0.) for row in trace),
                  final_sha256=digest(dest / 'final_composited.png'), wall_seconds=time.perf_counter() - start)
    write_json(record_path, record)
    torch.cuda.empty_cache()
    return record


def generate(root, case):
    import os
    from PIL import Image
    import numpy as np
    import torch
    from model import fixed_rgb_target, load_head
    from readout_kp25d_v2 import load_kp25d_v2_head

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU')
    host = read_json(root / 'host.json')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    inputs = root / 'cases' / case
    flat = case.replace('/', '_')
    output = root / 'outputs/stage1' / flat
    if (output / 'complete.json').is_file():
        return
    archive = root / 'references/T4a_off' / flat
    historical = read_json(archive / 'protocol.json')
    package_inputs = output / 'package/inputs'
    package_inputs.mkdir(parents=True, exist_ok=True)
    for name in ('available_rgb.png', 'mask.png'):
        shutil.copyfile(inputs / 'inputs' / name, package_inputs / name)
    shutil.copyfile(archive / 'visible_pose.json', package_inputs / 'visible_pose.json')
    with Image.open(package_inputs / 'available_rgb.png') as image, Image.open(package_inputs / 'mask.png') as hole:
        source, mask = image.convert('RGB'), hole.convert('L')
    if (source.size != (1024, 1024) or mask.size != source.size or not np.any(np.asarray(mask) > 127)
            or np.any(np.asarray(source)[np.asarray(mask) > 127])
            or digest(package_inputs / 'available_rgb.png') != historical['input_sha256']):
        raise ValueError('Expected the archived black-masked T4a input')
    targets = root / 'targets' / case
    teacher = read_json(targets / 'teacher.json')
    if (digest(targets / 'oracle_pose.png') != teacher['raster_sha256'] or
            digest(targets / 'joints.npz') != teacher['target_sha256'] or
            digest(package_inputs / 'mask.png') != teacher['mask_sha256']):
        raise ValueError('Fixed teacher inventory changed')
    with np.load(targets / 'joints.npz', allow_pickle=False) as saved:
        teacher.update(points=saved['kp25d'].tolist(), hidden_joints=saved['hidden'].tolist())
    common, noise = frozen_inputs(inputs, historical)
    pipe, scheduler = load_pipeline(host, output, historical)
    official = Path(host['paths']['spatial_head'])
    checkpoint = root / 'kp25d_v2_best.pt'
    if digest(official) != read_json(inputs / 'reference.json')['spatial_sha256']:
        raise ValueError('Official head differs from the T4a head')
    official_head, hooks, spec = load_head(official, pipe)
    kp_head, kp_hooks, kp_config, _ = load_kp25d_v2_head(checkpoint, pipe, shared_hooks=hooks, spatial_path=official)
    heads = dict(official=(official_head, hooks, spec), kp25d_v2=(kp_head, kp_hooks, kp_config))
    target_rgb = fixed_rgb_target(targets / 'oracle_pose.png').cuda()
    protocol = {key: historical[key] for key in (*MATCHED, 'model', 'prompt', 'missing_rgb')}
    protocol.update(host_alias='ws2auto', methods=[[label, 'spatial', rule.schedule] for label, rule in RECIPES.items()],
                    source_skeleton_used=False, teacher_from_original=True, teacher_source_step=0, teacher=teacher,
                    head_sha256=dict(official=digest(official), kp25d_v2=digest(checkpoint)),
                    kp25d_checkpoint_source=KP_SOURCE, recipes={label: rule.protocol() for label, rule in RECIPES.items()},
                    scheduler=scheduler, recording='100 post-guidance, pre-Euler previews and readouts')
    write_json(output / 'protocol.json', protocol)
    old = {seed: read_json(archive / 'runs' / f'T4a_fixed_every5_seed{seed}' / 'complete.json') for seed in SEEDS}
    try:
        records = [run_trajectory(output, label, seed, pipe, scheduler, heads, common, noise[seed], source, mask,
                                  teacher, target_rgb, old[seed]) for label in RECIPES for seed in SEEDS]
        write_json(output / 'memory_usage.json', dict(allocated_bytes=torch.cuda.max_memory_allocated(),
                                                     reserved_bytes=torch.cuda.max_memory_reserved()))
        write_json(output / 'complete.json', dict(records=records, trajectories=len(records)))
    finally:
        hooks.close()
        if kp_hooks is not hooks:
            kp_hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--case', choices=CASES)
    parser.add_argument('--preflight', action='store_true')
    args = parser.parse_args()
    if args.preflight:
        cpu_head_preflight(args.root / 'kp25d_v2_best.pt')
    elif args.case:
        try:
            generate(args.root.resolve(), args.case)
        except Exception as error:
            from resource_guard import is_memory_error
            if is_memory_error(error):
                print(f'GPU memory retry: {error}', flush=True)
                raise SystemExit(75) from error
            raise
    else:
        parser.error('Supply --case or --preflight')
