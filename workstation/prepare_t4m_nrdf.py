"""Freeze shared B0 targets and per-seed targets that also use the masked input."""

import argparse
from pathlib import Path
import shutil
import time
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw

from prepare_teacher_targets import GEOMETRY_KEYS, SEEDS, b0_median_pose, load_case, openpose, render_pose
from prepare_t4_targets import PROJECT, read, sha, write
from geometry import LANDMARKS
from run_case import T4M_GROUP_SETS, T4M_INPUT_GROUPS, T4M_NRDF_GROUPS, T4M_TARGET_GROUPS, TEACHER_TARGET_GROUPS
from t4_geometry import EDGES, normalized, stitch

RECIPES = {
    'T4mn1': ('nrdf_then_2d_circular_median', 'openposetarget'),
    'T4mn2': ('3d_geodesic_midpoint_then_nrdf', 'q0'),
    'T4mi': ('raw_2d_circular_median', 'openpose0'),
    'T4min1': ('nrdf_then_2d_circular_median', 'openposetarget'),
    'T4min2': ('3d_geodesic_midpoint_then_nrdf', 'q0'),
}


def geodesic_midpoint(left, right):
    """Shortest-arc halfway rotation of each pair of wxyz quaternions."""
    a, b = (np.asarray(value, dtype=np.float64) for value in (left, right))
    norm_a, norm_b = (np.linalg.norm(value, axis=-1, keepdims=True) for value in (a, b))
    if not np.isfinite([a, b]).all() or np.any(norm_a <= 1e-8) or np.any(norm_b <= 1e-8):
        raise ValueError('Expected finite nonzero HybrIK quaternions')
    a, b = a / norm_a, b / norm_b
    # Canonicalize each quaternion, including exact half-turns, to make ties deterministic.
    a, b = (value * np.sign(np.take_along_axis(value, np.argmax(np.abs(value), axis=-1,
             keepdims=True), axis=-1)) for value in (a, b))
    aligned = np.where(np.sum(a * b, axis=-1, keepdims=True) < 0, -b, b)
    midpoint = a + aligned
    return midpoint / np.linalg.norm(midpoint, axis=-1, keepdims=True)


def load_nrdf_case(root, name, *, seed=None):
    final_seeds = SEEDS if seed is None else (seed,)
    case = load_case(root, name, final_seeds=final_seeds)
    archive = root / 'teacher_readings' / name
    corrected, quaternions = [], []
    for final_seed in final_seeds:
        folder = archive / f'seed{final_seed}'
        record = read(folder / 'target_b0_final.json')
        if record['teacher']['teacher_requested'] is not True:
            raise ValueError(f'Expected an NRDF B0-final archive: {name}/{final_seed}')
        with np.load(folder / 'teacher_b0_final.npz', allow_pickle=False) as arrays:
            projection = openpose(arrays['openposetarget'])
            if not np.array_equal(projection, record['teacher_points_px']):
                raise ValueError(f'NRDF B0-final projection disagrees with metadata: {name}/{final_seed}')
            q0 = arrays['q0']
            if q0.shape != (21, 4) or not np.array_equal(q0, arrays['q24'][1:22]):
                raise ValueError(f'Invalid original B0-final rotations: {name}/{final_seed}')
            corrected.append(projection)
            quaternions.append(q0)
    # The masked chain records a bone when its child joint falls in the hole.
    # Convert exactly those children to the corresponding local SMPL rotations.
    smpl_by_openpose = {op: smpl for smpl, op in LANDMARKS}
    indices = sorted({smpl_by_openpose[child] for _, child in case['bones']})
    geometry = {key: np.array(case['geometry'][key], dtype=np.float32) for key in GEOMETRY_KEYS}
    if seed is not None:
        targets = root / 'targets' / name
        relative = f'seed{seed}/teacher_input.npz'
        input_path = targets / relative
        input_hash = sha(input_path)
        metadata = read(input_path.with_name('target_input.json'))
        if (input_hash != read(targets / 'prepare_complete.json')['sha256'][relative] or
                metadata['seed'] != seed or metadata['source'] != 'input' or
                metadata['source_sha256'] != case['provenance']['input_image_sha256'] or
                metadata['teacher']['source_skeleton_used'] or not metadata['teacher']['teacher_requested']):
            raise ValueError(f'Unexpected T4a input teacher: {name}/{seed}')
        with np.load(input_path, allow_pickle=False) as arrays:
            projection = openpose(arrays['openposetarget'])
            if (not np.array_equal(projection, metadata['teacher_points_px']) or
                    not np.array_equal(arrays['q0'], geometry['q24'][1:22]) or
                    not np.array_equal(arrays['openpose0'], case['raw'])):
                raise ValueError(f'T4a and raw input readings disagree: {name}/{seed}')
            corrected.insert(0, projection)
            quaternions.insert(0, geometry['q24'][1:22])
        case['provenance']['t4a_input_reading_sha256'] = input_hash
    geometry['q24'][indices] = geodesic_midpoint(*(q[np.array(indices) - 1] for q in quaternions))
    case.update(corrected=corrected, combined=geometry, smpl_joint_indices=indices)
    return case


def reading_paths(name, array, seed):
    if seed is None:
        return [f'seed{s}/teacher_b0_final.npz' for s in SEEDS]
    input_path = (f'targets/{name}/seed{seed}/teacher_input.npz' if array == 'openposetarget'
                  else f'teacher_readings/{name}/seed{SEEDS[0]}/teacher_input.npz')
    return [input_path, f'teacher_readings/{name}/seed{seed}/teacher_b0_final.npz']


def freeze_case(folder, name, cases, projections, labels):
    inventory = {}
    for label in labels:
        source = T4M_TARGET_GROUPS[label]
        order, array = RECIPES[label]
        for scope in SEEDS if label in T4M_INPUT_GROUPS else (None,):
            case = cases[scope]
            projection_info = None
            if array == 'q0':
                points, projection_info = projections[scope]
                readings = [openpose(points)]
            elif array == 'openposetarget':
                readings = case['corrected']
            else:
                readings = [case['raw'], *case['finals']]
            teacher = b0_median_pose(case['raw'], readings, case['bones'])
            target, assembly = stitch(case['anchors'], teacher)
            raster = Image.fromarray(np.rint(render_pose(target) * 255).astype(np.uint8))
            for seed in SEEDS if scope is None else (scope,):
                png = folder / f'seed{seed}' / f'target_{source}.png'
                png.parent.mkdir(parents=True, exist_ok=True)
                raster.save(png)
                metadata = png.with_suffix('.json')
                write(metadata, dict(seed=seed, source=source, source_step=0, nrdf=array != 'openpose0', order=order,
                                     points_px=target, points=normalized(target), teacher_points_px=teacher.tolist(),
                                     source_readings=reading_paths(name, array, scope), source_array=array,
                                     masked_bones=case['bones'], assembly=assembly, raster_sha256=sha(png),
                                     provenance=case['provenance'],
                                     smpl_joint_indices=case['smpl_joint_indices'] if array == 'q0' else None,
                                     projection=projection_info))
                for path in (png, metadata):
                    inventory[path.relative_to(folder).as_posix()] = sha(path)
    record = dict(case=name, provenance=cases[None]['provenance'], sha256=inventory)
    if any(label in T4M_INPUT_GROUPS for label in labels):
        record['seed_provenance'] = {str(seed): cases[seed]['provenance'] for seed in SEEDS}
    write(folder / 'complete.json', record)


def validate_nrdf_targets(targets, name, labels):
    labels = [label for label in labels if label in T4M_TARGET_GROUPS]
    folder = targets / 't4m_nrdf'
    record = read(folder / 'complete.json')
    inventory = record['sha256']
    expected = {f'seed{seed}/target_{T4M_TARGET_GROUPS[label]}.{kind}'
                for seed in SEEDS for label in labels for kind in ('png', 'json')}
    if (record['case'] != name or set(inventory) != expected or
            any(sha(folder / path) != inventory[path] for path in expected)):
        raise ValueError('Prepared NRDF targets changed: ' + name)
    for label in labels:
        source = T4M_TARGET_GROUPS[label]
        order, array = RECIPES[label]
        previous = None
        for seed in SEEDS:
            scope = seed if label in T4M_INPUT_GROUPS else None
            provenance = record['provenance'] if scope is None else record['seed_provenance'][str(scope)]
            png = folder / f'seed{seed}' / f'target_{source}.png'
            metadata = read(png.with_suffix('.json'))
            if (metadata.pop('seed') != seed or metadata['source'] != source or metadata['source_step'] != 0 or
                    metadata['nrdf'] is not (array != 'openpose0') or metadata['order'] != order or
                    metadata['source_array'] != array or metadata['source_readings'] != reading_paths(name, array, scope) or
                    metadata['provenance'] != provenance or metadata['raster_sha256'] != sha(png) or
                    (scope is None and previous is not None and metadata != previous) or
                    (scope is not None and set(provenance['b0_final_image_sha256']) != {str(scope)})):
                raise ValueError('Unexpected fixed NRDF target recipe: ' + str(png))
            previous = metadata
    return folder


def project_with_service(root, name, cases, host, gpu):
    from plan import TEACHER_ETA, TEACHER_STEPS
    from run_teacher_benchmark import service

    # Give the service only masked RGB, its mask and the same visible anchors used for T4a.
    work = root / 'projection_work' / name / uuid4().hex
    package = work / 'package'
    inputs = package / 'inputs'
    shutil.copytree(PROJECT / 'runtime', package, ignore=shutil.ignore_patterns('__pycache__'))
    inputs.mkdir()
    source = root / 'cases' / name
    targets = root / 'targets' / name
    for filename in ('available_rgb.png', 'mask.png'):
        shutil.copyfile(source / 'inputs' / filename, inputs / filename)
    shutil.copyfile(source / 'reference.json', package / 'reference.json')
    shutil.copyfile(targets / 'visible_pose_hybrik.json', inputs / 'visible_pose.json')
    repo = Path(host['paths']['hybrik_repo'])
    assets = dict(repo=str(repo), python=str(Path(host['paths']['conda_envs']) / 'hybrik/bin/python'),
                  config=str(repo / 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                  checkpoint=str(repo / 'pretrained_models/hybrik_hrnet.pth'),
                  nrdf_checkpoint=host['paths']['nrdf_checkpoint'])
    write(work / 'discovery.json', dict(selected=assets))
    rgb = np.asarray(cases[None]['image'], dtype=np.float32).transpose(2, 0, 1) / 255
    nrdf_hash = read(source / 'reference.json')['nrdf_sha256']
    projections = {}
    with service(work, package, assets, gpu) as client:
        for seed, case in cases.items():
            filename = 'combined_input_camera.npz' if seed is None else f'combined_input_camera_seed{seed}.npz'
            geometry = work / filename
            np.savez_compressed(geometry, **case['combined'])
            arrays, info, result = client.call('project_archived_pose', rgb, nrdf=True, target=str(geometry))
            if not info['teacher_requested'] or info['source_skeleton_used']:
                raise ValueError('Unexpected projection inputs')
            np.testing.assert_array_equal(arrays['q0'], case['combined']['q24'][1:22])
            for key in ('rest', 'beta', 'root', 'focal', 'principal'):
                np.testing.assert_array_equal(arrays[key], case['combined'][key])
            info.pop('ipc_folder')
            projections[seed] = arrays['openposetarget'], dict(
                info, nrdf_sha256=nrdf_hash, max_iterations=TEACHER_STEPS, eta=TEACHER_ETA,
                camera='black-masked input HybrIK',
                combined_geometry_sha256=sha(geometry), response_sha256=sha(result))
    return projections


def render_check(root, names, labels):
    size, header = 256, 28
    input_labels = [label for label in labels if label in T4M_INPUT_GROUPS]
    columns = 4 + len(input_labels) * len(SEEDS)
    board = Image.new('RGB', (columns * size, len(names) * (size + header)), '#171c23')
    for index, name in enumerate(names):
        targets = root / 'targets' / name
        prepared = validate_nrdf_targets(targets, name, labels)
        panels = [
            ('T4m', root / 'reference_teacher_targets' / name / 'targets/seed100'
             / f'target_{TEACHER_TARGET_GROUPS["T4m"]}.json'),
            *((label, prepared / 'seed100' / f'target_{source}.json')
              for label, source in T4M_NRDF_GROUPS.items()),
            ('T4a', targets / 'seed100/target_input.json'),
            *((f'{label} seed{seed}', prepared / f'seed{seed}' / f'target_{T4M_INPUT_GROUPS[label]}.json')
              for label in input_labels for seed in SEEDS),
        ]
        inputs = root / 'cases' / name / 'inputs'
        with Image.open(inputs / 'available_rgb.png') as rgb, Image.open(inputs / 'mask.png') as mask:
            photo = rgb.convert('RGB').resize((size, size))
            box = mask.convert('L').getbbox()
        scale = size / 1024
        for column, (label, path) in enumerate(panels):
            panel = photo.copy()
            draw = ImageDraw.Draw(panel)
            draw.rectangle(tuple(v * scale for v in box), outline='#ff5252', width=2)
            points = read(path)['points_px']
            for a, b in EDGES:
                if points[a] is not None and points[b] is not None:
                    draw.line([tuple(v * scale for v in points[j]) for j in (a, b)], fill='#56edff', width=2)
            x, y = column * size, index * (size + header)
            board.paste(panel, (x, y + header))
            ImageDraw.Draw(board).text((x + 8, y + 8), f'{label}  {name.split("/")[0]}', fill='white')
    board.save(root / 't4m_nrdf_check.png')


def main():
    from run_teacher_benchmark import eligible_gpus, host_setup

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read(root / 'cases.json')
    labels = manifest['robust_hybrik_groups']
    if tuple(labels) not in T4M_GROUP_SETS:
        raise ValueError('Expected the T4m NRDF manifest')
    labels = [label for label in labels if label in T4M_TARGET_GROUPS]
    host = host_setup(root)
    if host['environment'].get('POSEGUIDANCE_HOST_ALIAS') != 'ws2auto':
        raise ValueError('T4m NRDF preparation requires ws2auto')
    for name in manifest['cases']:
        targets = root / 'targets' / name
        final = targets / 't4m_nrdf'
        if not final.exists():
            cases = {None: load_nrdf_case(root, name)}
            if any(label in T4M_INPUT_GROUPS for label in labels):
                cases.update({seed: load_nrdf_case(root, name, seed=seed) for seed in SEEDS})
            while not (gpus := eligible_gpus(root, host['memory_gib']['hybrik_start'])):
                print('WAITING FOR NRDF PROJECTION GPU', name, flush=True)
                time.sleep(30)
            projections = project_with_service(root, name, cases, host, gpus[0])
            temporary = targets / ('.t4m_nrdf-' + uuid4().hex)
            freeze_case(temporary, name, cases, projections, labels)
            temporary.rename(final)
        validate_nrdf_targets(targets, name, labels)
        print('FIXED NRDF TARGETS', name, flush=True)
    render_check(root, manifest['cases'], labels)


if __name__ == '__main__':
    main()
