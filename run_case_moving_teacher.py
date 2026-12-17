"""Generate one occluded moving-teacher recipe for both frozen seeds."""

import argparse
import os
from pathlib import Path

import torch

# Also make runtime imports available when invoking this entry point directly.
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline

from common import digest, read_json, write_json
from kp25dF_direct import load_direct_teacher
from kp25dF_guidance import verify_weights as verify_point_weights
from moving_teacher import RECIPES
from moving_teacher_steps import bind_step
from moving_teacher_trajectory import run_trajectory
from official_readpos import RECIPES as READPOS
from run_case_official_depth_order import output_folder, package_client
from run_case_official_readpos import fixed_target, load_inputs, verify_weights as verify_scene_weights
from t4_geometry import pixels


def history(root, case):
    folder = root / 'frozen' / case.replace('/', '_')
    historical = read_json(folder / 'protocol.json')
    if historical['hidden_RGB_used'] or historical['computation'] != 'FP32 IEEE':
        raise ValueError('Expected black-masked FP32 conditions')
    return historical, {seed: read_json(folder / f'seed{seed}.json') for seed in SEEDS}


def input_pins(root, case, historical):
    inputs = root / 'cases' / case / 'inputs'
    archived = root / 'teachers' / case
    manifest = read_json(archived / 'prepare_complete.json')
    return {'inputs/available_rgb.png': historical['input_sha256'], 'inputs/mask.png': digest(inputs / 'mask.png'),
            'inputs/visible_pose.json': manifest['sha256']['visible_pose_hybrik.json'],
            'reference.json': digest(inputs.parent / 'reference.json')}


def verify_inputs(package, pins):
    for relative, expected in pins.items():
        if digest(package / relative) != expected:
            raise ValueError(f'Changed black-input case artifact {relative}')


def initial_target(root, case, recipe, black, mask, historical, device):
    if recipe.scene:
        fixed, teacher, bands, identity = fixed_target(root, case, READPOS[recipe.base], black, mask, historical, device)
        weight_keys = ('official', 'scene')
    else:
        teacher = load_direct_teacher(root, case, 'oc')
        fixed, bands = teacher.target(device), None
        identity = {key: teacher.record[key] for key in ('P_sha256', 'P_star_sha256', 'P_star_qtarget_sha256')}
        identity.update(teacher_source_sha256=teacher.record['source_sha256'], fixed_target_sha256=fixed.pose_sha256,
                        fixed_depth_sha256=fixed.depth_sha256('kp25d'))
        weight_keys = ('official', 'S25bF', 'kp25dF')
    if identity['teacher_source_sha256'] != black['input_sha256']:
        raise ValueError('Step-zero teacher does not come from available_rgb.png')
    weights = read_json(root / 'weight_sha256.json')
    identity['head_sha256'] = {key: weights[key] for key in weight_keys}
    return fixed, teacher, bands, identity


def generate(root, case, label, work):
    from model import load_head
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf
    from seq_depth_1to1 import rgb_readout

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    recipe = RECIPES[label]
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    host = read_json(root / 'host.json')
    output = output_folder(root, case)
    package = output / 'package'
    historical, old = history(root, case)
    pins = input_pins(root, case, historical)
    if pins != read_json(package / 'moving_inputs.json'):
        raise ValueError('Case package disagrees with black-input pins')
    verify_inputs(package, pins)
    black, source, mask = load_inputs(root, case, package / 'inputs', historical)
    target, teacher, bands, identity = initial_target(root, case, recipe, black, mask, historical, 'cuda')
    weights, hashes = (verify_scene_weights(root, ('official', 'scene')) if recipe.scene
                       else verify_point_weights(root, 'kp25dF'))
    if hashes != identity['head_sha256']:
        raise ValueError('Readout checkpoint identity changed')
    anchors = pixels(read_json(package / 'inputs/visible_pose.json')['points'])
    bones = read_json(root / 'teachers' / case / 'seed100/target_input.json')['masked_bones']
    free = black['moving_free_rotations']
    identity['teacher_free_rotations'] = free
    identity['case_input_hashes'] = pins
    with package_client(package, work, host) as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(root / 'cases' / case, historical)
        official, hooks, spec = load_head(weights['official'], pipe)
        scene = learned = kp = None
        try:
            if recipe.scene:
                scene = load_head(weights['scene'], pipe, shared_hooks=hooks, depth=True)
            else:
                kp, _, _, _ = load_kp25d_v2_head(weights['kp25dF'], pipe, shared_hooks=hooks,
                                                 spatial_path=weights['official'])
                loaded = load_s25bf(weights['S25bF'], 'S25bF', pipe, hooks, weights['official'],
                                    read_json(root / 'depth_config.json'))
                learned = rgb_readout(loaded, 'S25bF')
            heads = official, hooks, spec, scene, learned, kp

            def setup(observations):
                return bind_step(recipe, pipe, common, heads, target, source, mask, observations, identity,
                                 teacher=teacher, client=client, bands=bands, anchors=anchors, bones=bones, free=free)

            records = [run_trajectory(output, label, seed, pipe, scheduler, common, noise[seed], source, mask,
                                      old[seed], identity, setup) for seed in SEEDS]
        finally:
            if scene is not None and scene[1] is not hooks:
                scene[1].close()
            hooks.close()
    write_json(work / 'complete.json', dict(records=records, trajectories=len(records)))


if __name__ == '__main__':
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
