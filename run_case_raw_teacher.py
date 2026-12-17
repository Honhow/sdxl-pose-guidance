"""Generate one raw black-input recipe for both frozen seeds."""

import argparse
from contextlib import nullcontext
from tempfile import TemporaryDirectory
import os
from pathlib import Path

import torch

# Also make runtime imports available when invoking this entry point directly.
from run_case_kp25d_oracle import CASES, SEEDS, frozen_inputs, load_pipeline

from common import digest, read_json, write_json
from kp25dF_direct import load_direct_teacher
from kp25dF_guidance import verify_weights as verify_point_weights
import numpy as np
from kp25dF_direct import archive_arrays, direct_protocol
from moving_teacher import RECIPES as MOVING, Recipe
from run_case_moving_teacher import initial_target as archived_target
from run_case_kp25dF_guidance import direct_step_fn
from run_case_official_readpos import bind_step as scene_step
from run_case_seq_depth import build_controller
from seq_depth import RGB
from moving_teacher_steps import bind_step
from official_readpos import RECIPES as READPOS
from run_case_official_depth_order import output_folder, package_client
from run_case_official_readpos import load_inputs, verify_weights as verify_scene_weights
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


PAIRS = {name + '_raw': name + '_oc' for name in ('T4a','F1pkFD','Y1pRD','Y1pRD_m1b')}
RECIPES = {'T4a_raw': Recipe('T4a_oc','fixed','none'),
           'F1pkFD_raw': Recipe('F1pkFD_oc','fixed','a'),
           'Y1pRD_raw': Recipe('Y1pRD_oc','fixed','a'),
           'Y1pRD_m1b_raw': MOVING['Y1pRD_m1b_oc']}


def protocol(label):
    recipe = RECIPES[label]
    parent = (recipe.protocol() if recipe.rule == 'm1' else
              READPOS[recipe.base].protocol() if recipe.scene else
              direct_protocol(recipe.base) if recipe.direct == 'a' else
              dict(head='official', steps=list(RGB.steps), schedule=RGB.schedule))
    return dict(parent=PAIRS[label], parent_recipe=parent, teacher='raw', initial_nrdf=False,
                initial_targets='P = P_star = raw', moving=recipe.rule == 'm1')


def prepare(root, case):
    from teacher_consensus import SPORTS, save_candidate, LANDMARKS
    from moving_teacher import joints_for

    oc = load_direct_teacher(root, case, 'oc')
    star = archive_arrays(oc.folder / 'P_star.npz')
    inputs = root / 'cases' / case / 'inputs'
    if (digest(inputs / 'available_rgb.png'), digest(inputs / 'mask.png'), oc.record['P_star_sha256']) != SPORTS[case]:
        raise ValueError('Different teacher_consensus input or HybrIK reading')
    raw = oc.P
    for key, src in [('q24','q24'), ('qtarget','q0'), ('uvtarget','uv0'), ('openpose18_px','openpose0')]:
        np.testing.assert_array_equal(raw[key], star[src])
    xyz = joints_for(star, star['q0'])
    np.testing.assert_array_equal(xyz, raw['joints3d_m'])
    anchors = [None] * 18
    for joint, point in zip(star['known_smpl_indices'], star['known_anchors_px']):
        anchors[dict(LANDMARKS)[int(joint)]] = point.tolist()
    pose = dict(star, xyz=xyz, uv=star['uv0'], op=star['openpose0'])
    folder = oc.folder.parent / 'raw'
    if folder.exists():
        return raw_teacher(root, case, oc)
    (root / 'tmp').mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root / 'tmp') as tmp:
        destination = folder
        folder = Path(tmp) / 'direct_teachers' / case / 'raw'
        save_candidate(Path(tmp), dict(id=case, rgb_sha256=SPORTS[case][0]), 'raw', pose, raw['hidden'], anchors)
        # Preserve the exact archived P file used for Y1 scene rendering.
        (folder / 'P.npz').write_bytes((oc.folder / 'P.npz').read_bytes())
        from PIL import Image
        np.testing.assert_array_equal(np.asarray(Image.open(folder / 'P.png')), np.asarray(Image.open(oc.folder / 'P.png')))
        (folder / 'P.png').write_bytes((oc.folder / 'P.png').read_bytes())
        meta = read_json(folder / 'complete.json')
        meta['P_rgb_sha256'] = oc.record['P_rgb_sha256']
        meta.update(P_sha256=oc.record['P_sha256'], reading_sha256=SPORTS[case][2])
        write_json(folder / 'complete.json', meta)
        folder.rename(destination)
    return raw_teacher(root, case, oc)


def raw_teacher(root, case, oc):
    raw = load_direct_teacher(root, case, 'raw')
    for key in ('source_sha256','P_sha256','P_rgb_sha256'):
        if raw.record[key] != oc.record[key]:
            raise ValueError('Unexpected raw teacher ' + key)
    star = archive_arrays(raw.folder / 'P_star.npz')
    original = archive_arrays(oc.folder / 'P_star.npz')
    for key in ('q24','q0','rest','root','beta','principal','focal','uv0'):
        np.testing.assert_array_equal(star[key], original[key])
    np.testing.assert_array_equal(star['qtarget'], original['q0'])
    np.testing.assert_array_equal(star['uvtarget'], original['uv0'])
    return raw


def initial_target(root, case, recipe, black, mask, historical, device, *, restore=False):
    # Both Direct parents already use P (pre-projection) for RGB and depth.
    fixed, oc, bands, identity = archived_target(root, case, recipe, black, mask, historical, device)
    teacher = oc if restore else raw_teacher(root, case, oc)
    if not restore:
        if teacher.record['reading_sha256'] != oc.record['P_star_sha256']:
            raise ValueError('Different source of raw reading')
        identity.update(reading_sha256=oc.record['P_star_sha256'],
                        P_star_sha256=teacher.record['P_star_sha256'],
                        P_star_qtarget_sha256=teacher.record['P_star_qtarget_sha256'])
    if recipe.direct == 'none':
        identity.pop('fixed_depth_sha256')
        identity['head_sha256'] = dict(official=identity['head_sha256']['official'])
        if restore:
            from model import fixed_rgb_target
            raster = root / 'teachers' / case / 'seed100/target_input.png'
            fixed.pose = fixed_rgb_target(raster).to(device)
            fixed.pose_sha256 = identity['fixed_target_sha256'] = digest(raster)
    return fixed, teacher, bands, identity


def bind(recipe, pipe, common, heads, target, source, mask, observations, identity, *,
         teacher, client, bands, anchors, bones, free):
    if recipe.rule == 'm1':
        return bind_step(recipe, pipe, common, heads, target, source, mask, observations, identity,
                         teacher=teacher, client=client, bands=bands, anchors=anchors, bones=bones, free=free)
    if recipe.scene:
        return scene_step(READPOS[recipe.base], pipe, common, heads, target, source, mask, observations,
                          identity, teacher=teacher, client=client, bands=bands)
    if recipe.direct == 'a':
        return direct_step_fn(recipe.base, pipe, common, heads, target, teacher, source, mask,
                              client, identity)(observations)
    official, hooks, spec = heads[:3]
    controller, _ = build_controller(pipe, common, (official, hooks, spec, None), target.pose,
                                     source, mask, observations)

    def apply(origin, t, sigma, step):
        moved, details = origin, {}
        if step in RGB.steps:
            moved, details = controller.spatial_step(origin, t, sigma, target.pose)
        eps, pose, _ = controller.evaluate(moved, t, sigma)
        hooks.clear()
        return moved, details, eps, pose, None

    return apply


def generate(root, case, label, work):
    from raw_teacher_trajectory import run_trajectory
    from model import load_head
    from readout_kp25d_v2 import load_kp25d_v2_head
    from readout_nocontext import load_head as load_s25bf
    from seq_depth_1to1 import rgb_readout

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one admitted GPU')
    import sys

    def guard(event, args):
        if event == 'open' and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).absolute()
            if path.is_relative_to(root) and set(path.relative_to(root).parts) & {'evaluation','targets','or'}:
                raise PermissionError(path)

    sys.addaudithook(guard)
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
    if recipe.direct == 'none':
        hashes = dict(official=hashes['official'])
    if hashes != identity['head_sha256']:
        raise ValueError('Readout checkpoint identity changed')
    anchors = pixels(read_json(package / 'inputs/visible_pose.json')['points'])
    bones = read_json(root / 'teachers' / case / 'seed100/target_input.json')['masked_bones']
    free = black['moving_free_rotations']
    identity['teacher_free_rotations'] = free
    identity['case_input_hashes'] = pins
    service = package_client(package, work, host) if recipe.direct != 'none' else nullcontext()
    with service as client:
        pipe, scheduler = load_pipeline(host, work, historical)
        common, noise = frozen_inputs(root / 'cases' / case, historical)
        official, hooks, spec = load_head(weights['official'], pipe)
        scene = learned = kp = None
        try:
            if recipe.scene:
                scene = load_head(weights['scene'], pipe, shared_hooks=hooks, depth=True)
            elif recipe.direct != "none":
                kp, _, _, _ = load_kp25d_v2_head(weights['kp25dF'], pipe, shared_hooks=hooks,
                                                 spatial_path=weights['official'])
                loaded = load_s25bf(weights['S25bF'], 'S25bF', pipe, hooks, weights['official'],
                                    read_json(root / 'depth_config.json'))
                learned = rgb_readout(loaded, 'S25bF')
            heads = official, hooks, spec, scene, learned, kp

            def setup(observations):
                return bind(recipe, pipe, common, heads, target, source, mask, observations, identity,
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
