"""Run one case and recipe for sequential RGB, body depth and body mask guidance."""

import argparse
from contextlib import nullcontext
from dataclasses import dataclass
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT / 'runtime'))

import torch

from body_depth import MAP_STEPS, band_losses, band_metrics, load_body_head
from common import digest, read_json, write_json
from depth_direct import gradient_diagnostics
from kp25dF_direct import D0Controller, direct_protocol
from model import load_head
from occluded_teacher import load_teacher
from readout_nocontext import load_head as load_s25bf
from run_case_body_depth import RECIPES as BD_RECIPES, fixed_targets, save_maps, weights
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline
from run_case_official_depth_order import output_folder, package_client
from run_case_seq_depth import build_controller
from seq_depth import RGB
from seq_depth_1to1 import rgb_readout
from spatial_update import mask_rms, rms_candidate


SUBSTEPS = ('rgb', 'depth', 'mask')


@dataclass(frozen=True)
class Recipe:
    teacher: str
    direct: bool

    def protocol(self):
        base = BD_RECIPES[f'BDd_{self.teacher}'].protocol()
        return dict(base, body_mask=True, normalization='independent masked RMS',
                    substeps=[*SUBSTEPS, 'direct'] if self.direct else list(SUBSTEPS),
                    support='R after RGB, shared by depth and mask',
                    direct=direct_protocol(f'F1pkFD_{self.teacher}')['direct'] if self.direct else None)


RECIPES = {f'{name}_{kind}': Recipe(kind, direct)
           for kind in ('or', 'oc') for name, direct in (('BDsq', False), ('BDsqD', True))}


def targets(root, case, recipe, black, historical, mask, device):
    rgb, teacher, bands, identity = fixed_targets(
        root, case, BD_RECIPES[f'BDd_{recipe.teacher}'], black, historical, mask, device)
    if recipe.teacher == 'oc' and identity['fixed_target_sha256'] != black['raster_sha256']:
        raise ValueError('Sequential RGB target must come from the black input')
    if recipe.direct:
        identity.update({key: teacher.record[key] for key in ('P_star_sha256', 'P_star_qtarget_sha256')})
    return rgb, teacher, bands, identity


def band_objective(maps, support, goal, index):
    return band_losses(maps, support, goal)[index]


def sequential_update(origin, mask, lr, evaluate, locate):
    def pass_and_update(start, *, depth, objective):
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=start.is_cuda):
            value = start.detach().clone().requires_grad_(True)
            result = evaluate(value, depth=depth)
            loss = objective(result)
            gradient, = torch.autograd.grad(loss, value)
        candidate, rms = rms_candidate(start, gradient, mask, lr)
        observed = dict(loss_before=float(loss.detach()), gradient_mask_rms=float(rms),
                        update_mask_rms=float(mask_rms(candidate - start, mask)))
        return candidate, gradient, observed, tuple(item.detach() if item is not None else None for item in result)

    rgb_moved, rgb_grad, rgb, _ = pass_and_update(origin, depth=False, objective=lambda result: result[1])
    with torch.no_grad():
        before = evaluate(origin, depth=True)[2]

    def depth_objective(result):
        nonlocal support, goal, band
        support, goal, band = locate(result[3].detach())
        return band_objective(result[2], support, goal, 0)

    support = goal = band = None
    depth_moved, depth_grad, depth, (_, rgb_after, rgb_maps, _) = pass_and_update(
        rgb_moved, depth=True, objective=depth_objective)
    moved, mask_grad, body_mask, (_, _, depth_maps, _) = pass_and_update(
        depth_moved, depth=True, objective=lambda result: band_objective(result[2], support, goal, 1))
    with torch.no_grad():
        eps, _, mask_maps, pose = evaluate(moved, depth=True)
        rgb['loss_after'] = float(rgb_after)
        depth['loss_after'] = float(band_objective(depth_maps, support, goal, 0))
        body_mask['loss_after'] = float(band_objective(mask_maps, support, goal, 1))

    gradients = (rgb_grad, depth_grad, mask_grad)
    _, stats = gradient_diagnostics(gradients, mask)
    cosines = dict(rgb_depth=stats['depth_pose_gradient_cosine'],
                   rgb_mask=stats['direct_pose_gradient_cosine'],
                   depth_mask=stats['direct_depth_gradient_cosine'])
    states = dict(before=before, after_rgb=rgb_maps, after_depth=depth_maps, after_mask=mask_maps)
    details = dict(depth_active=True, mask_active=True, substep_size=lr,
                   substeps=dict(zip(SUBSTEPS, (rgb, depth, body_mask))), gradient_cosines=cosines)
    details['body_band'] = dict(band, **{key: band_metrics(maps, support, goal) for key, maps in states.items()})
    return moved, details, eps, pose, gradients, (before, mask_maps, support, goal)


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

        moved, details, eps, pose, gradients, maps = sequential_update(
            origin, latent_mask, RGB.step_size(step), forward, bands.support)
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
    from bd_sequential_trajectory import run_trajectory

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
