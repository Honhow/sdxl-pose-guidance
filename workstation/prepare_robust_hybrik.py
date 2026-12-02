"""Freeze robust step-zero teachers and estimate consensus on reused final images."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import time
import uuid

import numpy as np
from PIL import Image, ImageDraw

from prepare_t4_targets import (
    PROJECT, baseline_case, preparation_source, read, sha, validate_baseline, validate_prepared, write,
)
from analyze_dose import load_source
from plan import VISIBLE_SLACK_PX
from select_gpu import load_host_config
from t4_geometry import EDGES, ROBUST_TEACHER_SOURCES, direction_errors, normalized, pixels, stitch, visible_points


def validate_reference(root, name):
    reference = root / 'reference_t4a' / name.replace('/', '_')
    baseline = baseline_case(root, name)
    prior = read(baseline / 'protocol.json')
    protocol = read(reference / 'protocol.json')
    for key in ('case', 'input_sha256', 'conditioning_sha256', 'seeds', 'steps', 'cfg', 'strength', 'model'):
        if protocol[key] != prior[key]:
            raise ValueError('Same-host T4a reference differs from B0: ' + key)
    study = protocol['t4_study']
    if study['teacher_source'] != 'input' or sha(reference / 'visible_pose_hybrik.json') != study['visible_pose_sha256']:
        raise ValueError('Expected T4a input target and its original crop')
    prepared = read(reference / 'prepare_complete.json')
    if prepared['source_host'] != 'ws1auto':
        raise ValueError('Expected ws1 T4 preparation')
    inventory = prepared['sha256']
    for seed in (100, 101):
        record = read(reference / 'runs' / f'T4a_fixed_every5_seed{seed}' / 'complete.json')
        b0 = read(baseline / 'runs' / f'B0_sdxl_baseline_seed{seed}' / 'complete.json')
        target = reference / f'seed{seed}' / 'target_input.png'
        if (record['method'], record['schedule'], record['active_guidance_steps']) != (
                'spatial', 'reciprocal', list(range(5, 51, 5))):
            raise ValueError('T4a Spatial recipe differs')
        if any(record[key] != b0[key] for key in ('initial_sha256', 'noise_sha256')):
            raise ValueError('T4a latent differs from B0')
        if sha(target) != study['fixed_target_sha256'][str(seed)] or sha(target) != record['fixed_target_sha256']:
            raise ValueError('T4a reference target changed')
        if sha(target.with_suffix('.json')) != inventory[f'seed{seed}/target_input.json']:
            raise ValueError('T4a reference target metadata changed')
        if sha(reference / 'runs' / record['tag'] / 'final_composited.png') != record['final_sha256']:
            raise ValueError('T4a final image changed')
    return reference


def overlay(path, name, image, mask, old_target, targets, source, visible, info):
    tint = Image.new('RGBA', image.size, (255, 40, 40, 0))
    tint.putalpha(Image.fromarray((mask * 55).astype(np.uint8)))
    shaded = Image.alpha_composite(image.convert('RGBA'), tint).convert('RGB')
    layers = (('T4a input', '#ffb000', old_target), ('F3', '#f285ec', targets['tta_start']),
              ('F4', '#ff8379', targets['consensus_anchor']), ('F34', '#30cfff', targets['robust']),
              ('Source pose', 'white', source), ('Consensus visible', '#30ff30', visible))
    top = 106
    board = Image.new('RGB', (1024, 1024 + top), '#171c23')
    board.paste(shaded, (0, top))
    draw = ImageDraw.Draw(board)
    draw.text((10, 8), f'{name} | red shading = occlusion', fill='white')
    for i, (label, color, points) in enumerate(layers):
        draw.text((10 + i * 169, 28), label if points is not None else label + ' unavailable', fill=color)
        if points is None:
            continue
        for a, b in EDGES:
            if points[a] is not None and points[b] is not None:
                draw.line([(points[j][0], points[j][1] + top) for j in (a, b)], fill=color, width=4)
        for point in points:
            if point is not None:
                x, y = point[0], point[1] + top
                draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=color)
    for i, detail in enumerate(info['transforms']):
        flip = ' + flip' if detail['flip_horizontal'] else ''
        chosen = '*' if i == info['selected_index'] else ''
        draw.text((10 + (i % 4) * 246, 50 + (i // 4) * 20),
                  f'{detail["rotation_ccw_deg"]} deg{flip}: {detail["visible_median_px"]:.1f} px {chosen}', fill='white')
    board.save(path)


def prepare_case(root, name, gpu, host):
    origin = preparation_source(root)
    reference = validate_reference(root, name)
    baseline = baseline_case(root, name)
    case = root / 'cases' / name
    final_dir = root / 'targets' / name
    if final_dir.exists():
        raise FileExistsError(final_dir)
    dest = final_dir.with_name(final_dir.name + '.preparing-' + uuid.uuid4().hex)
    package = dest / 'package'
    shutil.copytree(PROJECT / 'runtime', package, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(case / 'inputs', package / 'inputs')
    shutil.copyfile(case / 'reference.json', package / 'reference.json')
    visible_file = reference / 'visible_pose_hybrik.json'
    shutil.copyfile(visible_file, package / 'inputs/visible_pose.json')
    shutil.copyfile(visible_file, dest / visible_file.name)
    repo = Path(host['paths']['hybrik_repo'])
    envs = Path(host['paths']['conda_envs'])
    asset = dict(repo=str(repo), python=str(envs / 'hybrik/bin/python'),
                 config=str(repo / 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                 checkpoint=str(repo / 'pretrained_models/hybrik_hrnet.pth'),
                 nrdf_checkpoint=host['paths']['nrdf_checkpoint'])
    write(dest / 'discovery.json', dict(selected=asset))
    sys.path.insert(0, str(package))
    from service_client import Client
    from hybrik_service import render_pose

    image_path = case / 'inputs/available_rgb.png'
    mask_path = case / 'inputs/mask.png'
    image = Image.open(image_path).convert('RGB')
    rgb = np.asarray(image, np.float32) / 255
    mask = np.asarray(Image.open(mask_path).convert('L')) > 127
    if rgb.shape != (1024, 1024, 3) or np.any(rgb[mask]):
        raise ValueError('Expected black-masked 1024 input')
    source = load_source(root / 'source_pose', name)
    source_px = pixels(source) if source else None
    comparisons = read(reference / 'teacher_compare.json')
    by_seed = {row['seed']: row for row in comparisons['seeds']}
    client = Client(dest, asset, gpu)
    try:
        arrays, info, _ = client.call('robust_target', rgb.transpose(2, 0, 1), nrdf=True)
        visible = info['visible_points_px']
        variants = {}
        for variant in ROBUST_TEACHER_SOURCES:
            teacher = info['teachers'][variant]
            teacher_arrays = {key.split('/', 1)[1]: value for key, value in arrays.items()
                              if key.startswith(variant + '/')}
            teacher_arrays.update(consensus_openpose=arrays['consensus_openpose'],
                                  transformed_openpose=arrays['transformed_openpose'])
            target, assembly = stitch(teacher['visible_points_px'], teacher_arrays['openposetarget'])
            variants[variant] = (teacher, teacher_arrays, target, assembly)
        write(dest / 'consensus_hybrik.json', dict(points_px=arrays['consensus_openpose'].tolist(),
              visible_points_px=visible, transforms=info['transforms'], selected_index=info['selected_index'],
              dilation_px=8, input_sha256=sha(image_path), mask_sha256=sha(mask_path)))
        for seed in (100, 101):
            folder = dest / f'seed{seed}'
            folder.mkdir()
            for filename in ('target_input.png', 'target_input.json', 'teacher_input.npz'):
                old = folder / filename
                shutil.copyfile(reference / f'seed{seed}' / old.name, old)
            old_record = read(folder / 'target_input.json')
            bones = old_record['masked_bones']
            for variant, (teacher_info, teacher_arrays, target, assembly) in variants.items():
                angle = direction_errors(target, source_px, bones) if source_px else None
                png = folder / f'target_{variant}.png'
                teacher_path = folder / f'teacher_{variant}.npz'
                if seed == 100:
                    Image.fromarray(np.rint(render_pose(target) * 255).astype(np.uint8)).save(png)
                    np.savez_compressed(teacher_path, **teacher_arrays)
                else:
                    shutil.copyfile(dest / 'seed100' / png.name, png)
                    shutil.copyfile(dest / 'seed100' / teacher_path.name, teacher_path)
                write(png.with_suffix('.json'), dict(seed=seed, source=variant, source_image=str(image_path),
                      source_sha256=sha(image_path), points_px=target, points=normalized(target),
                      teacher_points_px=teacher_arrays['openposetarget'].tolist(), masked_bones=bones, assembly=assembly,
                      raster_sha256=sha(png), angle_to_source=angle, teacher=teacher_info))
                by_seed[seed]['teachers'].append(dict(source=variant, angle_to_source=angle))
            for prefix, base, label in (('b0', baseline, 'B0_sdxl_baseline'), ('t4a', reference, 'T4a_fixed_every5')):
                final = base / 'runs' / f'{label}_seed{seed}' / 'final_composited.png'
                with Image.open(final) as photo:
                    preview = np.asarray(photo.convert('RGB'), np.float32).transpose(2, 0, 1) / 255
                    readings, details, _ = client.call('robust_target', preview)
                final_npz = folder / f'{prefix}_final_consensus.npz'
                np.savez_compressed(final_npz, **readings)
                write(final_npz.with_suffix('.json'), dict(details, image_sha256=sha(final)))
    finally:
        client.close()
    old_target = read(dest / 'seed100/target_input.json')['points_px']
    overlay(dest / 'check_overlay.png', name, image, mask, old_target,
            {variant: entry[2] for variant, entry in variants.items()}, source_px, visible, info)
    write(dest / 'teacher_compare.json', comparisons)
    files = [dest / item for item in ('visible_pose_hybrik.json', 'consensus_hybrik.json',
                                     'check_overlay.png', 'teacher_compare.json')]
    files.extend(sorted(dest.glob('seed*/*')))
    t4a = read(reference / 'protocol.json')['t4_study']
    write(dest / 'prepare_complete.json', dict(case=name, baseline_source=str(baseline), t4a_source=str(reference),
          t4a_target_sha256=t4a['fixed_target_sha256'], **origin,
          sha256={p.relative_to(dest).as_posix(): sha(p) for p in files}))
    dest.rename(final_dir)
    validate_robust_prepared(root, name)
    print('PREPARED ROBUST', name, final_dir / 'check_overlay.png', flush=True)


def validate_robust_prepared(root, name):
    dest = validate_prepared(root, name, source_host='ws1auto')
    case = root / 'cases' / name
    reference = validate_reference(root, name)
    prepared = read(dest / 'prepare_complete.json')
    inventory = prepared['sha256']
    t4a = read(reference / 'protocol.json')['t4_study']['fixed_target_sha256']
    if prepared['t4a_target_sha256'] != t4a:
        raise ValueError('T4a step-zero hash manifest changed: ' + name)
    if not {'visible_pose_hybrik.json', 'consensus_hybrik.json', 'teacher_compare.json', 'check_overlay.png'} <= inventory.keys():
        raise ValueError('Missing consensus preparation hashes: ' + name)
    consensus = read(dest / 'consensus_hybrik.json')
    if (consensus['input_sha256'] != sha(case / 'inputs/available_rgb.png') or
            consensus['mask_sha256'] != sha(case / 'inputs/mask.png')):
        raise ValueError('Consensus input changed: ' + name)
    if sha(reference / 'visible_pose_hybrik.json') != inventory['visible_pose_hybrik.json']:
        raise ValueError('T4a observation crop/anchors changed: ' + name)
    with Image.open(case / 'inputs/mask.png') as image:
        mask = np.asarray(image.convert('L')) > 127
    for seed in (100, 101):
        prefix = f'seed{seed}/'
        filenames = ('b0_final_consensus.npz', 'b0_final_consensus.json',
                     't4a_final_consensus.npz', 't4a_final_consensus.json')
        if any(prefix + filename not in inventory for filename in filenames):
            raise ValueError('Incomplete final consensus hashes: ' + name)
        for variant in ('input', *ROBUST_TEACHER_SOURCES):
            raster, metadata, teacher = (f'target_{variant}.png', f'target_{variant}.json', f'teacher_{variant}.npz')
            record = read(dest / prefix / metadata)
            if (prefix + metadata not in inventory or record['seed'] != seed or record['source'] != variant or
                    record['source_sha256'] != consensus['input_sha256'] or
                    record['raster_sha256'] != inventory[prefix + raster]):
                raise ValueError(f'Prepared Spatial target mismatch: {name}, {variant}')
            with np.load(dest / prefix / teacher, allow_pickle=False) as archive:
                qtarget = archive['qtarget']
                if (prefix + teacher not in inventory or qtarget.shape != (21, 4) or
                        qtarget.dtype != np.float32 or not np.isfinite(qtarget).all()):
                    raise ValueError(f'Invalid prepared quaternions: {name}, {variant}')
                if variant == 'input':
                    if inventory[prefix + raster] != t4a[str(seed)] or any(
                            inventory[prefix + file] != sha(reference / prefix / file) for file in (metadata, teacher)):
                        raise ValueError('Prepared input teacher differs from T4a: ' + name)
                else:
                    start = 0 if variant == 'consensus_anchor' else consensus['selected_index']
                    anchors = (visible_points(archive['transformed_openpose'][start], mask) if variant == 'tta_start'
                               else consensus['visible_points_px'])
                    expected = (archive['initial_anchor_error_px'] + VISIBLE_SLACK_PX if variant == 'tta_start'
                                else np.full_like(archive['tolerance_px'], VISIBLE_SLACK_PX))
                    if (record['teacher']['initial_read_index'] != start or not len(archive['known_smpl_indices']) or
                            record['teacher']['visible_points_px'] != anchors or
                            not np.array_equal(archive['tolerance_px'], expected)):
                        raise ValueError(f'Invalid prepared teacher recipe: {name}, {variant}')
                    if any(inventory['seed100/' + file] != inventory['seed101/' + file] for file in (raster, teacher)):
                        raise ValueError('New step-zero target must be shared across seeds: ' + name)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--case')
    parser.add_argument('--gpu', type=int)
    args = parser.parse_args()
    root = args.root.resolve()
    cases = read(root / 'cases.json')['cases']
    origin = preparation_source(root)
    host = load_host_config(root, read(PROJECT / 'model_manifest.json')['model']['revision'])
    if origin['source_host'] != 'ws1auto' or host['environment'].get('POSEGUIDANCE_HOST_ALIAS') != 'ws1auto':
        raise ValueError('Robust HybrIK preparation requires ws1auto')
    os.environ.update(host['environment'])
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    if args.case:
        if args.case not in cases or args.gpu is None:
            parser.error('Worker preparation requires a declared case and GPU')
        prepare_case(root, args.case, args.gpu, host)
        return
    for case in cases:
        validate_baseline(root, case)
        validate_reference(root, case)
    for case in cases:
        if (root / 'targets' / case).exists():
            validate_robust_prepared(root, case)
            continue
        while True:
            mode = read(root / 'gpu_mode.json') if (root / 'gpu_mode.json').is_file() else {}
            allowed = [args.gpu] if args.gpu is not None else mode.get('gpus', [0, 1])
            rows = subprocess.check_output(['nvidia-smi', '--query-gpu=index,memory.free',
                                            '--format=csv,noheader,nounits'], text=True)
            free = [tuple(map(int, row.split(','))) for row in rows.splitlines() if row.strip()]
            candidates = [(i, m) for i, m in free if i in allowed and m >= host['memory_gib']['hybrik_start'] * 1024]
            if candidates:
                break
            print('Waiting for HybrIK preparation GPU', flush=True)
            time.sleep(30)
        gpu = max(candidates, key=lambda x: x[1])[0]
        subprocess.run([sys.executable, '-u', '-B', __file__, str(root),
                        '--case', case, '--gpu', str(gpu)], check=True, cwd=root)
    write(root / 'prepare_complete.json', dict(cases=cases, **origin, status='Robust targets fixed'))


if __name__ == '__main__':
    main()
