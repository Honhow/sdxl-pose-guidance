"""BD and Y1 spatial guidance followed by masked raw-P Direct, with same-forward observations."""

from contextlib import contextmanager, nullcontext
import random
from dataclasses import dataclass
import argparse
import os
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
import torch

import run_case_combine_swap as swap
from run_case_combine_swap import (CASES, SEEDS, RGB, MAP_STEPS, band_metrics, save_maps, guidance,
    load_inputs, weights, output_folder, load_pipeline, frozen_inputs, load_head, load_body_head,
    load_s25bf, rgb_readout, y1)
from common import digest, read_json, write_json
from engine import frozen_rotation_joints
from geometry import LINKS
from kp25d_oracle import bone_angles, draw_smpl
from kp25dF_direct import D0Controller, DirectTeacher, archive_arrays, direct_protocol
from official_depth_order import array_hash
from run_case_official_depth_order import package_client


class Recipe(swap.Recipe):
    direct = True

    @property
    def body_maps(self):
        return bool(self.weight)

    def protocol(self):
        base = super().protocol()
        direct = direct_protocol(f'F1pkFD_{self.teacher}')['direct']
        direct.update(target='P', rotation_indices='frozen_rotation_joints(P.uvtarget, mask)')
        return dict(base, direct=direct, substeps=base['substeps'] + ['direct'])


RECIPES = {f'BD_S1_w{w}_D_{kind}': Recipe('BD', 'S1', float(w), kind)
           for w in (1, 2) for kind in ('or', 'oc')}
ADD = {'ws1': ('BD_sim_w0', 'Y1_seq_w0', 'Y1_sim_w0'),
       'ws2': ('BD_seq_w0', 'Y1_S1_w1', 'Y1_S1_w2')}
ADD3 = ('Y1_S4_w05', 'Y1_S4_w1', 'Y1_S4_w2')
ADD4 = ('BD_S3_w025',)
for groups in (*ADD.values(), ADD3, ADD4):
    for group in groups:
        for kind in ('or', 'oc'):
            base = swap.RECIPES[f'{group}_{kind}']
            RECIPES[f'{group}_D_{kind}'] = Recipe(base.family, base.structure, base.weight, kind)
swap.euler.RECIPES.update(RECIPES)


@dataclass(frozen=True)
class PriorRecipe(Recipe):
    relative_strength: float
    per_step: bool = False

    def protocol(self):
        spec = super().protocol()
        spec['direct']['nrdf_relative_strength'] = self.relative_strength
        if self.per_step:
            spec['direct']['nrdf_weight_mode'] = 'per_step'
        return spec


PRIOR = {f'BD_S3_w025_Dn{suffix}_oc': PriorRecipe('BD', 'S3', .25, 'oc', strength)
         for suffix, strength in [('01', .1), ('03', .3)]}
PROBE = 'BD_S3_w025_calibration_oc'
CALIBRATION = PriorRecipe('BD', 'S3', .25, 'oc', 0.)
PER_STEP = {f'BD_S3_w025_Dp{percent:03d}_oc': PriorRecipe('BD', 'S3', .25, 'oc', percent / 100, True)
            for percent in (10, 25, 50, 100)}
swap.euler.RECIPES.update({**PRIOR, **PER_STEP, PROBE: CALIBRATION})


class ProbeComplete(Exception):
    pass


def shard_recipes(shard):
    if shard == dict(machine='ws2', split=False, trajectories=16, variant='nrdf_direct_p'):
        return PER_STEP
    if shard == dict(machine='ws2', split=False, trajectories=8, variant='nrdf_direct'):
        return PRIOR
    if shard == dict(machine='ws2', split=False, trajectories=8, variant='add4'):
        return {k: v for k, v in RECIPES.items() if k.split('_D_')[0] in ADD4}
    if shard == dict(machine='ws2', split=False, trajectories=16):
        return {k: v for k, v in RECIPES.items() if k.startswith('BD_S1_')}
    if shard == dict(machine='ws2', split=False, trajectories=24, variant='add3'):
        return {k: v for k, v in RECIPES.items() if k.split('_D_')[0] in ADD3}
    groups = ADD[shard['machine']]
    selected = {k: v for k, v in RECIPES.items() if k.split('_D_')[0] in groups}
    if not shard['split'] or len(selected) * len(CASES) * len(SEEDS) != shard['trajectories']:
        raise ValueError('Invalid add1 shard')
    return selected


def depth_only(head):
    # The trained BD decoder ends in a joint 1x1 depth/logit convolution.
    layer = head.output[-1]
    layer.weight = torch.nn.Parameter(layer.weight[:1].clone(), requires_grad=False)
    layer.bias = torch.nn.Parameter(layer.bias[:1].clone(), requires_grad=False)
    layer.out_channels = 1
    return head


def teacher_path(root, case, recipe):
    if getattr(recipe, 'fit', None):
        return root / 'teachers' / case / recipe.teacher / (recipe.fit + '.npz')
    return root / 'poses' / case / recipe.teacher / 'P.npz'


def targets(root, case, recipe, black, historical, mask, device):
    rgb, bands, identity = swap.targets(root, case, recipe, black, historical, mask, device)
    if getattr(recipe, 'fit', None):
        return rgb, bands, identity
    raw = archive_arrays(teacher_path(root, case, recipe))
    np.testing.assert_array_equal(raw['qtarget'], raw['q24'][1:22])
    rotations = frozen_rotation_joints(raw['uvtarget'], np.asarray(mask) > 127, fallback=False)
    if not rotations:
        raise ValueError('No masked rotations')
    identity.update(direct_qtarget_sha256=array_hash(raw['qtarget']), rotation_indices=rotations)
    return rgb, bands, identity


def pin_raw(controller, raw, identity):
    # Same raw_teacher convention: Direct consumes untouched q0 and uv0.
    path = controller.folder / 'direct_raw.npz'
    q0, uv0 = raw['q24'][1:22], raw['uvtarget']
    np.testing.assert_array_equal(raw['qtarget'], q0)
    if array_hash(q0) != identity['direct_qtarget_sha256']:
        raise ValueError('Changed raw Direct target')
    np.savez(path, qtarget=q0, uv0=uv0, known_smpl_indices=np.empty(0, np.int64),
             known_anchors_px=np.empty((0, 2), np.float32))
    # Legacy field names required by D0Controller.checked_target and advance.
    record = dict(P_star_sha256=digest(path), P_star_qtarget_sha256=array_hash(q0))
    controller.set_input_teacher(path, record, rotation_indices=identity['rotation_indices'])
    return DirectTeacher(controller.folder, record, raw)


class MaskedDirect(D0Controller):
    def direct_tracking_options(self):
        opts = dict(rotation_indices=self.input_rotation_indices, qtarget_sha256=self.input_qtarget_sha256)
        if hasattr(self, 'prior_weight'):
            opts['prior_weight'] = self.prior_weight
        return opts


@contextmanager
def preserve_rng(origin):
    py, numpy = random.getstate(), np.random.get_state()
    try:
        with torch.random.fork_rng(devices=[origin.device] if origin.is_cuda else []):
            yield
    finally:
        random.setstate(py)
        np.random.set_state(numpy)


class PreviewLog:
    """The last candidate is the accepted one only when the line search succeeds."""
    def __init__(self, client, folder, raw, original, target_name="P"):
        self.target_name = target_name
        self.client, self.folder = client, folder
        self.raw, self.original = raw, original
        self.rows = []
        self.pending = {}

    def call(self, operation, image, **kwargs):
        result = self.client.call(operation, image, **kwargs)
        arrays = result[0]
        state = 'before' if kwargs['backward'] else 'after'
        self.pending[state] = (image.detach().cpu().clone(), {k: arrays[k] for k in ('q24', 'uv', 'xyz')})
        return result

    def finish(self, step, info):
        accepted = info['direct_accepted']
        row = dict(step=step, after=None, **{k: info[k] for k in
                   ('direct_before', 'direct_after', 'direct_accepted', 'direct_step_size', 'direct_backtracks')})
        if 'direct_lambda_t' in info:
            for key in ('lambda_t', 'q_rms', 'd_rms', 'q_d_cosine', 'q_before', 'q_after', 'd_before', 'd_after'):
                row['direct_' + key] = info['direct_' + key]
        hidden = self.original['hidden'].astype(bool)
        panels = []
        for state in (('before', 'after') if accepted else ('before',)):
            rgb, arrays = self.pending[state]
            values = {k: v.tolist() for k, v in arrays.items()}
            for name, ref in [(self.target_name, self.raw), ('original', self.original)]:
                angles = bone_angles(arrays['xyz'].astype(float), ref['joints3d_m'].astype(float), hidden)
                values[f'hidden_to_{name}_deg'] = angles['hybrik_hidden_to_oracle_deg']
            row[state] = values
            panel = Image.fromarray((rgb[0].permute(1, 2, 0).numpy() * 255).round().astype(np.uint8))
            draw = ImageDraw.Draw(panel)
            draw_smpl(draw, arrays['uv'], hidden)
            for parent, child in LINKS:
                start, end = self.raw['uvtarget'][[parent, child]]
                n = max(1, int(np.linalg.norm(end - start) / 15))
                for i in range(n):
                    line = [tuple(start + (end - start) * (t / n)) for t in (i, i + .55)]
                    draw.line(line, 'black', width=6)
                    draw.line(line, '#ffeb58', width=3)
            draw.rectangle((0, 0, 230, 26), fill='black')
            draw.text((8, 6), f'{step:02d} {state}' + ('' if accepted else ' / rejected'), fill='white')
            panels.append(panel)
        view = Image.new('RGB', (2048, 1024), '#232323')
        for index, panel in enumerate(panels):
            view.paste(panel, (1024 * index, 0))
        if not accepted:
            ImageDraw.Draw(view).text((1450, 500), 'No accepted step', fill='white')
        path = self.folder / f'hybrik_step_{step:03d}.jpg'
        view.save(path, quality=94)
        row['overlay_sha256'] = digest(path)
        self.rows.append(row)
        write_json(self.folder / 'hybrik_steps.json', self.rows)
        self.pending.clear()


def bind_step(recipe, pipe, common, heads, target, bands, observations, source, mask, client,
              raw, original, identity, record=True):
    rgb, hooks, spec = heads[:3]
    available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].to(target) / 255
    pixelmask = torch.from_numpy(np.array(mask) > 127)[None, None].to(target)
    log = PreviewLog(client, observations, raw, original, getattr(recipe, 'fit', 'P')) if record else None
    if log and getattr(recipe, 'rebuild', False) and recipe.fit == 'hg':
        log.rows = read_json(observations / 'hybrik_steps.json')
        if [r['step'] for r in log.rows] != [5, 10, 15]:
            raise ValueError('Missing P Direct prefix')
    rebuilt = getattr(recipe, 'rebuild', False) and recipe.fit == 'hg'
    d0 = MaskedDirect(pipe, rgb, hooks, spec, common, available, pixelmask, target,
                      log or client, 'direct_nrdf', observations/'t20' if rebuilt else observations)
    if isinstance(recipe, PriorRecipe):
        if recipe.per_step:
            # Zero requests both raw terms and RGB VJPs without a precomputed weight.
            d0.prior_weight = 0.
            d0.prior_step_strength = recipe.relative_strength
        else:
            d0.prior_weight = identity['prior_weight']
    teacher = pin_raw(d0, raw, identity)
    if rebuilt:
        path = d0.folder/'direct_input_teacher.json'
        write_json(path, dict(read_json(path), source_step=20))

    def apply(origin, timestep, sigma, step):
        active = step in getattr(recipe, 'steps_active', RGB.steps)

        evaluate_raw = y1.evaluator(pipe, common, heads, timestep, active)

        def evaluate(value):
            result = evaluate_raw(value)
            if active and recipe.family == 'BD':
                return result[0], result[1], None, result[2]
            if active and not recipe.weight and recipe.family != 'T4a':
                return (*result, None)
            return result

        if not active:
            eps, pose = evaluate(origin)
            return origin, dict(depth_active=False, mask_active=False), eps, pose

        moved, details, eps, pose, gradients, maps = guidance(
            recipe, origin, common['mask'][:1], step, evaluate, target, bands, observations)
        before, spatial, support, goal = maps
        maps_origin = moved
        if not hasattr(recipe, 'direct_steps') or step in recipe.direct_steps:
            moved, direct = d0.advance(moved, timestep, sigma, teacher, gradients)
        else:
            # Observe the same post-readout x0 that would enter Direct.
            from engine import differentiable_rgb
            with torch.no_grad(), preserve_rng(moved):
                image = differentiable_rgb(pipe, moved - sigma * eps, available, pixelmask)
                arrays, _, _ = client.call('anchored_preview', image)
                for name, ref in [('teacher', raw), ('original', original)]:
                    angles = bone_angles(arrays['xyz'].astype(float), ref['joints3d_m'].astype(float),
                                         original['hidden'].astype(bool))
                    details['post_readout_to_' + name + '_deg'] = angles['hybrik_hidden_to_oracle_deg']
            direct = {}
        if recipe is CALIBRATION:
            del d0.prior_weight
            legacy, _ = d0.advance(maps_origin, timestep, sigma, teacher, gradients)
            d0.prior_weight = 0.
            # Repeating the HybrIK/VAE/UNet backward in one process is not bit-exact on GPU (first ws2 run failed the
            # byte check at step 5). Accept float-noise differences; a logic difference (other step size, other
            # direction) is of the order of the update itself and still stops the batch.
            exact = torch.equal(moved.view(torch.uint8), legacy.view(torch.uint8))
            update_norm = float((moved - maps_origin).float().norm())
            delta_norm = float((moved - legacy).float().norm())
            parity_rel = delta_norm / max(update_norm, 1e-12)
            if parity_rel > 1e-3:
                raise RuntimeError(f'Zero-weight Direct latent mismatch at step {step}: rel {parity_rel:.3g}')
            ratio = direct['direct_q_rms'] / direct['direct_d_rms']
            if not np.isfinite(ratio) or ratio <= 0:
                raise ValueError(f'Invalid calibration sample at {step}')
            write_json(observations / f'ratio_{step}.json', dict(step=step, ratio=ratio, parity=True,
                       parity_exact=exact, parity_rel=parity_rel, update_norm=update_norm, delta_norm=delta_norm))
            if step == 15:
                raise ProbeComplete
        details.update({k: v for k, v in direct.items() if k.startswith('direct_')})
        if log and direct:
            log.finish(step, details)
            if hasattr(recipe, 'direct_steps'):
                row = log.rows[-1]
                for state in ('before', 'after'):
                    values = row[state] or row['before']
                    for key, name in [('teacher', recipe.fit), ('original', 'original')]:
                        details[f'{state}_hidden_to_{key}_deg'] = values[f'hidden_to_{name}_deg']
        after = spatial
        if direct.get('direct_accepted'):
            if recipe.family == 'T4a':
                eps, pose = evaluate(moved)
            else:
                eps, pose, _, after = evaluate(moved)
        if recipe.body_maps:
            details['body_band']['after'] = band_metrics(after, support, goal)
        if recipe.body_maps and step in getattr(recipe, 'map_steps', MAP_STEPS):
            details['body_band']['files_sha256'] = save_maps(observations, step, before, spatial, after, support, goal)
        hooks.clear()
        return moved, details, eps, pose

    return apply


def generate(root, case, label, work, recipe=None):
    from body_depth_trajectory import run_trajectory

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = recipe or ({**RECIPES, **PRIOR, **PER_STEP, PROBE: CALIBRATION}[label])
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
    if isinstance(recipe, PriorRecipe):
        if recipe.per_step:
            identity['prior_step_strength'] = recipe.relative_strength
        else:
            identity['prior_weight'] = (0. if recipe is CALIBRATION else
                                        recipe.relative_strength * read_json(root / 'lambda_calibration.json')['r'])
        # The prior needs a second VJP through VAE/UNet; 25 GB (old cap) OOMs at ~23.3 GiB. User limit is 30 GB.
        import run_case_kp25d_oracle
        run_case_kp25d_oracle.ALLOCATOR_LIMIT = 30_000_000_000
    skip_service = hasattr(recipe, 'clock') and not recipe.direct
    service = nullcontext() if skip_service else package_client(package, work, host)
    with service as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(inputs, historical)
        official, hooks, spec = load_head(paths['official'], pipe)
        try:
            bd = None
            if recipe.family == 'BD' or recipe.weight:
                bd, sha = load_body_head(root, pipe, hooks, paths['official'])
                hashes = dict(hashes, BD=sha)
            identity['head_sha256'] = hashes
            if recipe.family == 'BD':
                learned = load_s25bf(paths['S25bF'], 'S25bF', pipe, hooks, paths['official'],
                                     read_json(root / 'depth_config.json'))
                heads = rgb_readout(learned, 'S25bF'), hooks, spec, None, bd if recipe.weight else depth_only(bd)
            elif recipe.family == 'T4a':
                heads = official, hooks, spec, None, None
            else:
                scene = load_head(paths['scene'], pipe, shared_hooks=hooks, depth=True)
                heads = official, hooks, spec, scene, bd
            raw = archive_arrays(teacher_path(root, case, recipe))
            # Only used by PreviewLog for evaluation.
            original = archive_arrays(root / 'targets' / case / 'joints.npz' if getattr(recipe, 'fit', None) or hasattr(recipe, 'clock')
                                      else root / 'poses' / case / 'or/P.npz')

            if getattr(recipe, 'rebuild', False):
                with np.load(root/'teachers'/case/'seed100/teacher_input.npz') as star:
                    raw['anchors'] = list(zip(star['known_smpl_indices'].tolist(), star['known_anchors_px'].tolist()))

            def setup(observations):
                if getattr(recipe, 'baseline', False):
                    from run_case_s3_steps import baseline_step
                    return baseline_step(pipe, common, heads)
                if hasattr(recipe, 'clock') and not recipe.direct:
                    return swap.bind_step(recipe, pipe, common, heads, target, bands, observations)
                if getattr(recipe, 'preview', False):
                    from run_case_anchored_t3 import bind
                    return bind(recipe, pipe, common, heads, target, bands, observations, source, mask,
                                client, raw, original, identity)
                return bind_step(recipe, pipe, common, heads, target, bands, observations, source, mask,
                                 client, raw, original, identity)

            records = []
            for seed in SEEDS:
                try:
                    records.append(run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed],
                        source, mask, read_json(archive / f'runs/T4o_off_seed{seed}/complete.json'), identity, setup))
                except ProbeComplete:
                    if recipe is not CALIBRATION:
                        raise
        finally:
            hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records)))


def main(trials=None):
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('label', choices=trials or (*RECIPES, *PRIOR, *PER_STEP, PROBE))
    args = parser.parse_args()
    root = args.root.resolve()
    allowed = trials or shard_recipes(read_json(root / 'shard.json'))
    if args.label not in allowed and not (args.label == PROBE and allowed is PRIOR):
        parser.error('Label is outside this shard')
    work = output_folder(root, args.case) / 'workers' / args.label
    work.mkdir(parents=True, exist_ok=True)
    try:
        with (work / 'generation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            generate(root, args.case, args.label, work, allowed[args.label] if trials else None)
    except Exception as error:
        if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise


if __name__ == '__main__':
    main()
