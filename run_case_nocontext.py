"""Generate nine fixed-oracle Spatial groups on the archived T4o_off inputs."""

import argparse
import os
from pathlib import Path
import shutil

from run_case_skel25d import SpatialReadout, trajectory

import numpy as np
from PIL import Image
import torch

from common import digest, read_json, write_json
from kp25d_oracle import CASES, SEEDS
from model import fixed_rgb_target, load_head
from readout_nocontext import HEADS, RECIPES, checkpoint_path, load_head as load_skel
from readout_pose2d import verify_checkpoint
from readout_skel25d import Recipe, STEP_RULE
from run_case_kp25d_oracle import MATCHED, frozen_inputs, load_pipeline


def observer_recipe(recipe):
    """Map new checkpoints to the unchanged S25a/S25b readout channel roles."""
    return Recipe(HEADS.get(recipe.rgb, recipe.rgb), HEADS.get(recipe.depth, recipe.depth))


def generate(root, case, *, p2fo_only=False):
    import fcntl

    output = root / 'outputs/stage1' / case.replace('/', '_')
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'generation.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not (output / 'complete.json').is_file() or not p2fo_only:
            generate_case(root, case, output, {'P2fo': RECIPES['P2fo']} if p2fo_only else RECIPES)


def generate_case(root, case, output, recipes):
    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU')
    host = read_json(root / 'host.json')
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    inputs = root / 'cases' / case
    flat = case.replace('/', '_')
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
    hidden = np.asarray(mask) > 127
    if (source.size != (1024, 1024) or mask.size != source.size or not hidden.any()
            or np.any(np.asarray(source)[hidden])
            or digest(package_inputs / 'available_rgb.png') != historical['input_sha256']
            or digest(package_inputs / 'mask.png') != teacher['mask_sha256']
            or digest(targets / 'oracle_pose.png') != teacher['raster_sha256']
            or digest(archive_depth) != depth_meta['sha256']
            or depth_meta['identity']['oracle_sha256'] != teacher['target_sha256']
            or depth_meta['identity']['calibration'] != calibration):
        raise ValueError('Fixed teacher or SDXL inputs changed')
    with np.load(archive_depth, allow_pickle=False) as pack:
        geometry = {key: pack[key] for key in ('depth', 'ink', 'owners', 'openpose18_px', 'openpose_z')}

    official = Path(host['paths']['spatial_head'])
    p2f = root / 'checkpoints/P2f.pt'
    used_heads = {name for recipe in recipes.values() for name in (recipe.rgb, recipe.depth) if name in HEADS}
    paths = dict(official=official, P2f=p2f, **{name: checkpoint_path(root, name) for name in sorted(used_heads)})
    hashes = {key: digest(path) for key, path in paths.items()}
    if (hashes['official'] != historical['head_sha256']['official']
            or hashes['P2f'] != read_json(root / 'checkpoint_sources.json')['P2f']['sha256']):
        raise ValueError('Official or P2f checkpoint hash changed')
    common, noise = frozen_inputs(inputs, historical)
    pipe, scheduler = load_pipeline(host, output, historical)
    official_head, hooks, spec = load_head(official, pipe)
    try:
        verify_checkpoint(p2f, official, pipe.unet, 'P2f')
        p2f_head, p2f_hooks, p2f_spec = load_head(p2f, pipe, shared_hooks=hooks)
        if p2f_hooks is not hooks:
            p2f_hooks.close()
            raise ValueError('P2f feature hooks differ from the official pose head')
        models = {'official': (official_head, spec), 'P2f': (p2f_head, p2f_spec)}
        for name in sorted(used_heads):
            models[name] = (load_skel(paths[name], name, pipe, hooks, official, calibration), spec)
        target_rgb = fixed_rgb_target(targets / 'oracle_pose.png').cuda()
        protocol = {key: historical[key] for key in (*MATCHED, 'model', 'prompt', 'missing_rgb')}
        protocol.update(host_alias='ws2auto', methods=[[label, 'spatial', STEP_RULE.schedule] for label in recipes],
                        source_skeleton_used=False, teacher_from_original=True, teacher_source_step=0, teacher=teacher,
                        scheduler=scheduler, recipes={label: recipe.protocol() for label, recipe in recipes.items()},
                        head_sha256=hashes, depth_teacher_sha256=depth_meta['sha256'])
        early = 'P2fo' if len(recipes) == 1 else None
        write_json(output / (f'protocol.{early}.json' if early else 'protocol.json'), protocol)
        reference = {seed: read_json(archive / 'runs' / f'T4o_off_seed{seed}' / 'complete.json') for seed in SEEDS}
        records = []
        for label, recipe in recipes.items():
            used = {name: hashes[name] for name in (recipe.rgb or 'official', recipe.depth) if name is not None}
            mapped = {HEADS.get(name, name): models[name] for name in used}
            observer = SpatialReadout(pipe, common, mapped, hooks, observer_recipe(recipe),
                                      target_rgb, geometry, calibration['scale'], teacher['mask_box'])
            target_hash = depth_meta['sha256'] if recipe.depth else teacher['target_sha256']
            for seed in SEEDS:
                old = dict(reference[seed], head_sha256=used)
                records.append(trajectory(output, label, seed, pipe, scheduler, observer, noise[seed], source, mask,
                                          target_hash, old))
        write_json(output / 'memory_usage.json', dict(allocated_bytes=torch.cuda.max_memory_allocated(),
                                                     reserved_bytes=torch.cuda.max_memory_reserved()))
        write_json(output / (f'complete.{early}.json' if early else 'complete.json'),
                   dict(records=records, trajectories=len(records)))
    finally:
        hooks.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('--p2fo-only', action='store_true', help='Run P2fo independently on a leased GPU.')
    args = parser.parse_args()
    try:
        generate(args.batch.resolve(), args.case, p2fo_only=args.p2fo_only)
    except Exception as error:
        from resource_guard import is_memory_error
        if is_memory_error(error):
            print(f'GPU memory retry: {error}', flush=True)
            raise SystemExit(75) from error
        raise
