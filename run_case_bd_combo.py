"""Run one case and recipe for combined RGB and body depth guidance."""

import argparse
from contextlib import nullcontext
from dataclasses import dataclass
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT / 'runtime'))

import torch

from body_depth import MAP_STEPS, band_metrics, load_body_head
from common import digest, read_json, write_json
from run_case_bd_sequential import targets, band_objective
from kp25dF_direct import D0Controller, direct_protocol, observe_passes
from model import load_head
from occluded_teacher import load_teacher
from readout_nocontext import load_head as load_s25bf
from run_case_body_depth import RECIPES as BD_RECIPES, save_maps, weights
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import output_folder, package_client
from run_case_seq_depth import build_controller
from seq_depth import RGB, guided_update
from seq_depth_1to1 import rgb_readout
from spatial_update import mask_rms, rms_candidate


@dataclass(frozen=True)
class Recipe:
    teacher: str
    simultaneous: bool
    mask: bool
    direct: bool

    def protocol(self):
        base = BD_RECIPES[f'BDd_{self.teacher}'].protocol()
        steps = ['rgb+depth'] if self.simultaneous else ['rgb', 'depth']
        if self.mask:
            steps.append('mask')
        if self.direct:
            steps.append('direct')
        return dict(base, body_mask=self.mask, normalization='independent masked RMS',
                    update='simultaneous' if self.simultaneous else 'sequential',
                    project=self.simultaneous, substeps=steps,
                    support='R before joint update' if self.simultaneous else 'R after RGB',
                    direct=direct_protocol(f'F1pkFD_{self.teacher}')['direct'] if self.direct else None)


RECIPES = {f'{name}_{kind}': Recipe(kind, name != 'BDsD', name.startswith('BDpm'), name.endswith('D'))
           for kind in ('or', 'oc') for name in ('BDpmD', 'BDpm', 'BDpD', 'BDp', 'BDsD')}


def combo_update(recipe, origin, mask, lr, evaluate, locate):
    gradients, maps, stats = [], [], {}
    support = goal = band = None

    def capture(value, *, depth):
        nonlocal support, goal, band
        result = evaluate(value, depth=depth)
        if depth:
            maps.append(result[2].detach())
            if support is None:
                support, goal, band = locate(result[3].detach())
        return result

    def objective(value, eps):
        return lambda prediction: band_objective(prediction, support, goal, 0), {}

    def record(name, start, end, loss, after, rms):
        stats[name] = dict(loss_before=float(loss), loss_after=float(after),
                           gradient_mask_rms=float(rms), update_mask_rms=float(mask_rms(end - start, mask)))

    def single(start, depth, loss_fn):
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=start.is_cuda):
            value = start.detach().clone().requires_grad_(True)
            result = capture(value, depth=depth)
            loss = loss_fn(result)
            grad, = torch.autograd.grad(loss, value)
        gradients.append(grad)
        candidate, rms = rms_candidate(start, grad, mask, lr)
        return candidate, loss.detach(), rms, result[1].detach()

    if recipe.simultaneous:
        observed = observe_passes(capture, gradients, [], lambda result: result[1])
        moved, info, (eps, pose) = guided_update(origin, mask, lr, lr, recipe.protocol(), observed, objective)
        before, spatial = maps
        rgb_only, _ = rms_candidate(origin, gradients[0], mask, lr)
        record('rgb', origin, rgb_only, info['spatial_before'], info['rgb_after_depth'], info['gradient_mask_rms'])
        record('depth', rgb_only, moved, info['depth_before'], info['depth_after'], info['depth_gradient_mask_rms'])
        stats['depth']['raw_gradient_mask_rms'] = float(mask_rms(gradients[1] * mask, mask))
        info.update(pcgrad_triggered=info['projected_fraction'] > 0,
                    joint_update_mask_rms=float(mask_rms(moved - origin, mask)))
        states = dict(before=before, after_joint=spatial)
    else:
        # Match BDsqD exactly, including the FP32 division in rms_candidate.
        rgb_only, rgb_loss, rgb_rms, _ = single(origin, False, lambda result: result[1])
        with torch.no_grad():
            before = evaluate(origin, depth=True)[2]
        moved, loss, rms, rgb_after = single(
            rgb_only, True, lambda result: band_objective(result[2], support, goal, 0))
        with torch.no_grad():
            eps, _, spatial, pose = evaluate(moved, depth=True)
        record('rgb', origin, rgb_only, rgb_loss, rgb_after, rgb_rms)
        record('depth', rgb_only, moved, loss, band_objective(spatial, support, goal, 0), rms)
        info = {}
        states = dict(before=before, after_rgb=maps[0], after_depth=spatial)

    if recipe.mask:
        start = moved
        moved, loss, rms, _ = single(start, True, lambda result: band_objective(result[2], support, goal, 1))
        with torch.no_grad():
            eps, _, spatial, pose = evaluate(moved, depth=True)
        record('mask', start, moved, loss, band_objective(spatial, support, goal, 1), rms)
        states['after_mask'] = spatial

    info.update(depth_active=True, mask_active=recipe.mask, substep_size=lr, substeps=stats)
    info['body_band'] = dict(band, **{key: band_metrics(value, support, goal) for key, value in states.items()})
    return moved, info, eps, pose, gradients, (before, spatial, support, goal)


def bind_step(recipe, pipe, common, heads, target, bands, source, mask, observations, teacher, client):
    rgb, hooks, spec, _ = heads
    controller, evaluate = build_controller(pipe, common, heads, target, source, mask, observations)
    latent_mask = common['mask'][:1]
    d0 = None
    if recipe.direct:
        d0 = D0Controller(pipe, rgb, hooks, spec, common, controller.available, controller.pixelmask,
                          target, client, 'direct_nrdf', observations)
        d0.set_input_teacher(teacher.folder / 'P_star.npz', teacher.record,
                             rotation_indices=recipe.protocol()['direct']['rotation_indices'])

    def apply(origin, timestep, sigma, step):
        if step not in RGB.steps:
            eps, _, _, pose = evaluate(origin, timestep, sigma, depth=False)
            return origin, dict(depth_active=False, mask_active=False), eps, pose

        def forward(value, *, depth):
            return evaluate(value, timestep, sigma, depth=depth)

        moved, details, eps, pose, gradients, maps = combo_update(
            recipe, origin, latent_mask, RGB.step_size(step), forward, bands.support)
        before, spatial, support, goal = maps
        after = spatial
        if d0 is not None:
            moved, direct_info = d0.advance(moved, timestep, sigma, teacher, gradients[:2])
            details.update({key: value for key, value in direct_info.items() if key.startswith('direct_')})
            if direct_info['direct_accepted']:
                eps, _, after, pose = forward(moved, depth=True)
        details['body_band']['after'] = band_metrics(after, support, goal)
        if step in MAP_STEPS:
            details['body_band']['files_sha256'] = save_maps(observations, step, before, spatial, after, support, goal)
        hooks.clear()
        return moved, details, eps, pose

    return apply


def generate(root, case, label, work):
    from bd_combo_trajectory import run_trajectory

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = RECIPES[label]
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    inputs = root / 'cases' / case
    host = read_json(root / 'host.json')
    archive = root / 'references/T4o_off' / output.name
    historical = read_json(archive / 'protocol.json')
    black, source, mask = load_teacher(root / 'teachers' / case, package / 'inputs')
    if (black['input_sha256'] != historical['input_sha256']
            or digest(package / 'inputs/mask.png') != digest(inputs / 'inputs/mask.png')):
        raise ValueError('Black input or mask differs from the frozen conditions')
    paths, hashes = weights(root)
    target, teacher, bands, identity = targets(root, case, recipe, black, historical, mask, 'cuda')
    with (package_client(package, work, host) if recipe.direct else nullcontext()) as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(inputs, historical)
        _, hooks, spec = load_head(paths['official'], pipe)
        try:
            bd, sha = load_body_head(root, pipe, hooks, paths['official'])
            identity['head_sha256'] = dict(hashes, BD=sha)
            learned = load_s25bf(paths['S25bF'], 'S25bF', pipe, hooks, paths['official'],
                                 read_json(root / 'depth_config.json'))
            heads = rgb_readout(learned, 'S25bF'), hooks, spec, bd

            def setup(observations):
                return bind_step(recipe, pipe, common, heads, target, bands, source, mask, observations,
                                 teacher, client)

            records = [run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed], source, mask,
                                      read_json(archive / f'runs/T4o_off_seed{seed}/complete.json'), identity, setup)
                       for seed in SEEDS]
        finally:
            hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records)))


def main():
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


if __name__ == '__main__':
    main()
