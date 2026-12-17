"""Compare spatial updates with the fixed BDdm and Y1pRm teachers."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT / 'runtime'))

import numpy as np
import torch

import run_case_y1_mask as y1
import run_case_body_depth as bd
import body_depth_trajectory as euler
from body_depth import MAP_STEPS, band_losses, band_metrics, load_body_head
from common import digest, read_json, write_json
from depth_readout import grid_targets
from official_depth_order import geometry_hash
from model import fixed_rgb_target, load_head, spatial_loss
from readout_nocontext import load_head as load_s25bf
from run_case_body_depth import save_maps
from run_case_kp25d_oracle import CASES, frozen_inputs, load_pipeline
from run_case_official_depth_order import output_folder
from run_case_official_readpos import load_inputs
from seq_depth import RGB, project_depth
from seq_depth_1to1 import rgb_readout
from spatial_update import mask_rms, rms_candidate


SEEDS = (100, 101)
WEIGHTS = {'025': .25, '05': .5, '1': 1., '2': 2.}
STAGES = {'S1': ['rgb', 'depth', 'mask'], 'S2': ['rgb+depth+mask'],
          'S3': ['rgb+sum'], 'S4': ['rgb', 'sum']}
S5_STAGES = {'S5': ['rgb+depth', 'mask']}
ZERO_STAGES = {'seq': ['rgb', 'depth'], 'sim': ['rgb+depth']}


def structure_for(s, w):
    if w:
        return s
    return 'seq' if s in ('S1', 'S4', 'seq') else 'sim'


@dataclass(frozen=True)
class Recipe:
    family: str
    structure: str
    weight: float
    teacher: str
    direct = False

    @property
    def base(self):
        if self.family == 'BD':
            return bd.RECIPES[f'BDdm_{self.teacher}']
        return y1.Recipe(self.teacher, True, False)

    def protocol(self):
        s = structure_for(self.structure, self.weight)
        seq = s in ('S1', 'S4', 'seq')
        summed = s in ('S3', 'S4')
        target = self.base.protocol()
        target['rgb_target'] = 'P'
        if self.family == 'Y1':
            target['rgb_depth'].update(update='sequential' if seq else 'simultaneous', project=not seq)
            target['target_pose']['mask'] = 'P' if self.weight else None
            if not self.weight:
                target.update(mask_head=None, mask_loss=None)
        else:
            target['body_mask'] = bool(self.weight)
        return dict(target, family=self.family, structure=s, mask_weight=self.weight,
                    substeps=list(({**STAGES, **S5_STAGES} if self.weight else ZERO_STAGES)[s]), project=not seq,
                    update='sequential' if seq else 'simultaneous',
                    normalization='RGB and depth + w * mask' if summed else 'independent masked RMS',
                    support='R after RGB' if seq else 'R before RGB')


RECIPES = {f'{family}_{s}_w{code}_{kind}': Recipe(family, s, w, kind)
           for family in ('BD', 'Y1') for s in STAGES for code, w in WEIGHTS.items()
           for kind in ('or', 'oc')}
for family, modes in [('BD', ('seq', 'sim')), ('Y1', ('sim', 'seq'))]:
    for mode in modes:
        for kind in ('or', 'oc'):
            RECIPES[f'{family}_{mode}_w0_{kind}'] = Recipe(family, mode, 0., kind)
S5_RECIPES = {f'{family}_S5_w{code}_{kind}': Recipe(family, 'S5', w, kind)
              for family in ('BD', 'Y1') for code, w in WEIGHTS.items() for kind in ('or', 'oc')}
euler.RECIPES = {**euler.RECIPES, **RECIPES, **S5_RECIPES}


def shard_recipes(shard):
    if shard == dict(machine='ws2', split=False, trajectories=24, variant='late_direct'):
        from run_case_anchored_t3 import LATE
        return LATE
    if shard == dict(machine='ws2', split=False, trajectories=16, variant='a5f'):
        from run_case_anchored_t3 import A5F
        return A5F
    if shard == dict(machine='ws2', split=False, trajectories=8, variant='t2_rebuild'):
        from run_case_anchored_t3 import T20
        return T20
    if shard == dict(machine='ws2', split=False, trajectories=8, variant='anchored_s20'):
        from run_case_anchored_t3 import S20
        return S20
    if shard == dict(machine='ws2', split=False, trajectories=40, variant='anchored_t3'):
        from run_case_anchored_t3 import RECIPES as selected
        return selected
    if shard.get('variant') == 'nrdf_teacher_bd':
        from run_case_nrdf_teacher_bd import RECIPES as selected
        if shard != dict(machine='ws2', split=False, trajectories=80, variant='nrdf_teacher_bd'):
            raise ValueError(shard)
        return selected
    if shard.get('structure') == 'S5':
        if shard['machine'] != 'ws2' or shard['split'] or shard['trajectories'] != len(S5_RECIPES) * len(CASES) * len(SEEDS):
            raise ValueError('Invalid S5 batch')
        return S5_RECIPES
    # Reverse the zero-weight order for Y1 to give each host one seq and one sim.
    groups = list(dict.fromkeys(label.rsplit('_', 1)[0] for label in RECIPES))
    offset = ('ws2', 'ws1').index(shard['machine'])
    assigned = set(groups[offset::2] if shard['split'] else groups)
    selected = {k: v for k, v in RECIPES.items() if k.rsplit('_', 1)[0] in assigned}
    if len(selected) * len(CASES) * len(SEEDS) != shard['trajectories']:
        raise ValueError('Invalid shard size')
    return selected


def targets(root, case, recipe, black, historical, mask, device):
    if getattr(recipe, 'fit', None):
        from run_case_nrdf_teacher_bd import fitted_targets
        return fitted_targets(root, case, recipe, black, historical, mask, device)
    # Both families use raw P for RGB and body geometry.
    kind = recipe.teacher
    folder = root / 'poses' / case / kind
    record = read_json(folder / 'complete.json')
    source = black['input_sha256'] if kind == 'oc' else historical['teacher']['source_sha256']
    if (record['case'] != case or record['teacher'] != kind or record['source_sha256'] != source
            or digest(folder / 'P.npz') != record['P_sha256']):
        raise ValueError(f'Changed pose geometry for {case} {kind}')
    with np.load(folder / 'P.npz', allow_pickle=False) as raw:
        xy, xyz = raw['openpose18_px'], raw['joints3d_m']
    bones = read_json(root / 'teachers' / case / 'seed100/target_input.json')['masked_bones']
    bands = bd.BoneBands(mask, bones, xy, xyz)
    identity = dict(teacher_input_sha256=source, black_input_sha256=black['input_sha256'],
                    P_sha256=record['P_sha256'])
    raster = folder / 'P.png'
    if digest(raster) != record['P_rgb_sha256']:
        raise ValueError(f'Changed pose raster for {case} {kind}')
    if recipe.family == 'BD':
        control = f'BDdm_{kind}'
    else:
        with np.load(folder / 'scene_target.npz', allow_pickle=False) as mesh:
            grid = grid_targets(mesh['inverse_depth'], mesh['limb'], np.asarray(mask) > 127)
        scene = {key: torch.as_tensor(grid[key], device=device)
                 for key in ('body_depth', 'fit', 'limb_depth', 'support')}
        identity['fixed_depth_sha256'] = geometry_hash(scene)
        shared = y1.SharedBands(scene, mask, bones, xy / 1024)
        shared.body = bands
        bands = shared
        control = f'Y1pRm_{kind}'
    identity['fixed_target_sha256'] = digest(raster)
    archive = root / 'references' / control / case.replace('/', '_')
    for seed in SEEDS:
        saved = read_json(archive / f'runs/{control}_seed{seed}/complete.json')
        archived = identity
        if control == 'BDdm_oc':
            archived = dict(identity, fixed_target_sha256=black['raster_sha256'])
        if any(saved.get(key) != value for key, value in archived.items()):
            raise ValueError(f'Changed {control} target for {case} seed {seed}')
    return fixed_rgb_target(raster).to(device), bands, identity


def weights(root, family):
    if family == 'T4a':
        paths, hashes = y1.weights(root)
        return {'official': paths['official']}, {'official': hashes['official']}
    return (bd if family == 'BD' else y1).weights(root)


def guidance(recipe, origin, mask, step, evaluate, target, bands, observations):
    lr = getattr(recipe, 'clock', RGB).step_size(step)
    if recipe.family == 'T4a':
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
            x = origin.detach().clone().requires_grad_(True)
            _, pose = evaluate(x)
            loss = spatial_loss(pose, target)
            grad, = torch.autograd.grad(loss, x)
        moved, scale = rms_candidate(origin, grad, mask, lr)
        with torch.no_grad():
            eps, pose = evaluate(moved)
            after = spatial_loss(pose, target)
        if not torch.isfinite(after):
            raise ValueError('Nonfinite T4a loss')
        stats = dict(loss_before=float(loss.detach()), loss_after=float(after),
                     gradient_mask_rms=float(scale), update_mask_rms=float(mask_rms(moved-origin, mask)))
        info = dict(depth_active=False, mask_active=False, structure='T4a', mask_weight=0.,
                    substeps=dict(rgb=stats), substep_size=lr, joint_update_mask_rms=stats['update_mask_rms'])
        return moved, info, eps, pose, [grad, torch.zeros_like(grad)], (None,) * 4
    w, s = recipe.weight, structure_for(recipe.structure, recipe.weight)
    seq = s in ('S1', 'S4', 'seq')
    summed = s in ('S3', 'S4')
    body_maps = getattr(recipe, 'body_maps', True)
    stats, info = {}, {}

    def record(name, start, end, loss, grad, scale):
        stats[name] = dict(loss_before=float(loss.detach()), gradient_mask_rms=rms(grad),
                           projected_gradient_mask_rms=float(scale), update_mask_rms=rms(end - start))

    def rms(g):
        return float(mask_rms(g.detach().double() * mask, mask))

    def advance(start, direction, weight=1.):
        scale = mask_rms(direction, mask)
        unit = (direction / torch.where(scale > 0, scale, 1.)).to(origin.dtype)
        return torch.where(mask.bool(), start - (lr * weight) * unit, origin), scale

    def read(start):
        x = start.detach().clone().requires_grad_(True)
        return x, evaluate(x)

    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=origin.is_cuda):
        x, (_, pose, scene, before) = read(origin)
        rgb_loss = spatial_loss(pose, target)
        rgb, = torch.autograd.grad(rgb_loss, x, retain_graph=not seq)
        first, scale = rms_candidate(origin, rgb, mask, lr)
        record('rgb', origin, first, rgb_loss, rgb, scale)
        maps = before
        if seq:
            x, (_, pose, scene, maps) = read(first)
            stats['rgb']['loss_after'] = float(spatial_loss(pose.detach(), target))

        if recipe.family == 'BD':
            support, goal, band = bands.support(pose.detach())

            def objective(scene, maps):
                if not body_maps:
                    return ((maps[0, 0].float() - goal).abs() * support).sum() / support.sum().clamp_min(1)
                return band_losses(maps, support, goal)[0]
        else:
            depth_fn, info = bands.objective(scene.detach(), pose.detach(), 'R', observations, step)
            support, goal = bands.strip
            band = dict(band_pixels=int(support.sum()),
                        rgb_fallback_fraction=info['read_positions']['rgb_fallback_fraction'])

            def objective(scene, maps):
                return depth_fn(scene)

        def mask_loss(maps):
            return band_losses(maps, support, goal)[1]

        if body_maps:
            band['before'] = band_metrics(before.detach(), support, goal)
        if seq and body_maps:
            band['after_rgb'] = band_metrics(maps.detach(), support, goal)
        ld = objective(scene, maps)
        depth, = torch.autograd.grad(ld, x, retain_graph=bool(w) and s not in ('S1', 'S5'))
        if not w or s == 'S5':
            direction, projection = project_depth(depth, rgb, mask, not seq)
            second, scale = rms_candidate(first, depth, mask, lr) if seq else advance(first, direction)
            record('depth', first, second, ld, depth, scale)
        elif s == 'S1':
            projection = dict(projected_fraction=0.)
            second, scale = rms_candidate(first, depth, mask, lr)
            record('depth', first, second, ld, depth, scale)
        if s in ('S1', 'S5'):
            x, (_, _, scene, maps) = read(second)
            stats['depth']['loss_after'] = float(objective(scene, maps).detach())
            band['after_depth'] = band_metrics(maps.detach(), support, goal)
        if w:
            lm = mask_loss(maps)
            body, = torch.autograd.grad(lm, x, retain_graph=summed)
        if not w:
            moved = second
        elif summed:
            total = ld + w * lm
            combined, = torch.autograd.grad(total, x)
            direction, projection = project_depth(combined, rgb, mask, not seq)
            moved, scale = advance(first, direction)
            record('sum', first, moved, total, combined, scale)
            stats['depth'] = dict(loss_before=float(ld.detach()), gradient_mask_rms=rms(depth))
            stats['mask'] = dict(loss_before=float(lm.detach()), gradient_mask_rms=rms(body),
                                 weighted_gradient_mask_rms=rms(w * body))
            info['rgb_sum_cosine'] = projection['rgb_depth_cosine']
        elif s == 'S2':
            direction, projection = project_depth(depth, rgb, mask, True)
            second, scale = advance(first, direction)
            record('depth', first, second, ld, depth, scale)
            corrected, vs_rgb = project_depth(body, rgb, mask, True)
            corrected, vs_depth = project_depth(corrected, direction, mask, True)
            moved, scale = advance(second, corrected, w)
            record('mask', second, moved, lm, body, scale)
        else:
            moved, scale = rms_candidate(second, body, mask, lr * w)
            record('mask', second, moved, lm, body, scale)

    if not torch.isfinite(moved).all():
        raise ValueError('Nonfinite spatial update')
    with torch.no_grad():
        eps, pose, scene, spatial = evaluate(moved)
        if not seq:
            stats['rgb']['loss_after'] = float(spatial_loss(pose, target))
        if s not in ('S1', 'S5'):
            stats['depth']['loss_after'] = float(objective(scene, spatial))
        if w:
            stats['mask']['loss_after'] = float(mask_loss(spatial))
        if summed:
            stats['sum']['loss_after'] = stats['depth']['loss_after'] + w * stats['mask']['loss_after']
        if body_maps:
            band['after_mask' if s in ('S1', 'S5') else 'after_joint'] = band_metrics(spatial, support, goal)
        pairs = [('rgb_depth', rgb, depth)]
        if w:
            pairs.extend([('rgb_mask', rgb, body), ('depth_mask', depth, body)])
        for key, a, b in pairs:
            info[key + '_cosine'] = project_depth(b, a, mask, False)[1]['rgb_depth_cosine']
        fractions = (projection['projected_fraction'], vs_rgb['projected_fraction'] if s == 'S2' else 0.,
                     vs_depth['projected_fraction'] if s == 'S2' else 0.)
        info.update(depth_active=True, mask_active=bool(w), substeps=stats, substep_size=lr, body_band=band,
                    projected_fraction=fractions[0], rgb_sum_projected_fraction=fractions[0] if summed else 0.,
                    rgb_depth_projected_fraction=0. if summed else fractions[0], rgb_mask_projected_fraction=fractions[1],
                    depth_mask_projected_fraction=fractions[2], pcgrad_triggered=any(fractions),
                    joint_update_mask_rms=rms(moved - origin), structure=s, mask_weight=w)
    return moved, info, eps, pose, [rgb, combined if summed else depth], (before.detach() if body_maps else None, spatial, support, goal)


def bind_step(recipe, pipe, common, heads, target, bands, observations):
    hooks = heads[1]

    def apply(origin, timestep, sigma, step):
        active = step in getattr(recipe, 'steps_active', RGB.steps)

        raw = y1.evaluator(pipe, common, heads, timestep, active)

        def evaluate(value):
            result = raw(value)
            if active and recipe.family == 'BD':
                return result[0], result[1], None, result[2]
            return result

        if not active:
            eps, pose = evaluate(origin)
            return origin, dict(depth_active=False, mask_active=False), eps, pose

        moved, details, eps, pose, _, maps = guidance(
            recipe, origin, common['mask'][:1], step, evaluate, target, bands, observations)
        before, spatial, support, goal = maps
        if recipe.family == 'T4a':
            hooks.clear()
            return moved, details, eps, pose
        details['body_band']['after'] = band_metrics(spatial, support, goal)
        if step in MAP_STEPS:
            details['body_band']['files_sha256'] = save_maps(observations, step, before, spatial, spatial, support, goal)
        hooks.clear()
        return moved, details, eps, pose

    return apply


def generate(root, case, label, work):
    from body_depth_trajectory import run_trajectory

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = shard_recipes(read_json(root / 'shard.json'))[label]
    if recipe.direct or getattr(recipe, 'preview', False):
        import run_case_bd_s1_direct
        return run_case_bd_s1_direct.generate(root, case, label, work, recipe)
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    inputs = root / 'cases' / case
    host = read_json(root / 'host.json')
    archive = root / 'references/T4o_off' / output.name
    historical = read_json(archive / 'protocol.json')
    black, source, mask = load_inputs(root, case, package / 'inputs', historical)
    paths, hashes = weights(root, recipe.family)
    target, bands, identity = targets(root, case, recipe, black, historical, mask, 'cuda')
    pipe, scheduler = load_pipeline(host, work, historical)
    common, noise = frozen_inputs(inputs, historical)
    official, hooks, spec = load_head(paths['official'], pipe)
    try:
        if recipe.family == 'T4a':
            heads = official, hooks, spec, None, None
            identity['head_sha256'] = hashes
        else:
            bd, sha = load_body_head(root, pipe, hooks, paths['official'])
            identity['head_sha256'] = dict(hashes, BD=sha)
        if recipe.family == 'BD':
            learned = load_s25bf(paths['S25bF'], 'S25bF', pipe, hooks, paths['official'],
                                 read_json(root / 'depth_config.json'))
            heads = rgb_readout(learned, 'S25bF'), hooks, spec, None, bd
        elif recipe.family == 'Y1':
            scene = load_head(paths['scene'], pipe, shared_hooks=hooks, depth=True)
            heads = official, hooks, spec, scene, bd

        def setup(observations):
            return bind_step(recipe, pipe, common, heads, target, bands, observations)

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
    parser.add_argument('label', type=str)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.label not in shard_recipes(read_json(root / 'shard.json')):
        parser.error('Label is outside this shard')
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
