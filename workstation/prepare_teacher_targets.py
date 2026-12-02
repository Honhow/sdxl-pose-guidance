"""Freeze raw HybrIK, two-seed B0, HuMR and DPoser-X Spatial targets."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw

from prepare_t4_targets import PROJECT, baseline_case, read, sha, write
from analyze_teacher_benchmark import circular_median, direction
from hybrik_service import render_pose
from run_pose_hypotheses import (BODY24, DEFAULT_HOME, HYPOTHESIS_COUNTS, configure_inference_environment,
                                 inference_seed, masked_body_rows, open_hypothesis_model)
from t4_geometry import EDGES, normalized, pixels, stitch

sys.path.insert(0, str(PROJECT))
from run_case import SEEDS, TEACHER_TARGET_GROUPS

GEOMETRY_KEYS = ('q24', 'rest', 'root', 'focal', 'principal', 'beta')
RAW_RECORDS = ('seed100/target_input.json', 'seed100/teacher_input.npz', *(
    f'seed{seed}/{file}' for seed in SEEDS for file in ('target_b0_final.json', 'teacher_b0_final.npz')))


def openpose(points):
    points = np.asarray(points, dtype=float)
    if points.shape != (18, 2) or not np.isfinite(points).all():
        raise ValueError('Expected a finite OpenPose18 projection')
    return points


def b0_median_pose(raw, finals, bones):
    """Set hidden directions on the input pose tree, retaining its projected lengths."""
    result = raw.copy()
    for edge in EDGES:
        parent, child = edge
        vector = raw[child] - raw[parent]
        if edge in bones:
            med = circular_median([direction(points, edge) for points in finals])
            length = np.linalg.norm(vector)
            if med is None or length <= 1e-8:
                raise ValueError(f'Degenerate direction in hidden bone {edge}')
            vector = med * length
        result[child] = result[parent] + vector
    return result


def dposer_body_rows(bones):
    """Retain the benchmark arm mask and include the clavicle if the shoulder is hidden."""
    for side, shoulder, elbow, wrist, clavicle in (('left', 5, 6, 7, 13), ('right', 2, 3, 4, 14)):
        arm = {(1, shoulder), (shoulder, elbow), (elbow, wrist)}
        if bones and set(bones) <= arm:
            kind = 'half' if set(bones) == {(elbow, wrist)} else 'full'
            rows = masked_body_rows(dict(side=side, limb='arm'), kind)
            return sorted([*rows, BODY24.index(clavicle)] if (1, shoulder) in bones else rows)
    raise ValueError(f'Expected one masked arm chain for DPoser-X: {bones}')


def load_case(root, name, *, final_seeds=SEEDS):
    targets = root / 'targets' / name
    archived = read(targets / 'prepare_complete.json')
    for relative in ('visible_pose_hybrik.json', *(f'seed{seed}/target_input.json' for seed in SEEDS)):
        if sha(targets / relative) != archived['sha256'][relative]:
            raise ValueError('T4a anchor or masked chain changed: ' + name)
    raw_dir = root / 'teacher_readings' / name
    inventory = read(raw_dir / 'inventory.json')
    if set(inventory) != set(RAW_RECORDS):
        raise ValueError('Archived HybrIK reading inventory changed: ' + name)
    records = {path for path in RAW_RECORDS if path.endswith('_input.json') or path.endswith('_input.npz')}
    records.update(f'seed{seed}/{file}' for seed in final_seeds
                   for file in ('target_b0_final.json', 'teacher_b0_final.npz'))
    inventory = {path: digest for path, digest in inventory.items() if path in records}
    if any(sha(raw_dir / p) != digest for p, digest in inventory.items()):
        raise ValueError('Archived HybrIK reading changed: ' + name)
    case = root / 'cases' / name / 'inputs'
    image_path, mask_path = case / 'available_rgb.png', case / 'mask.png'
    with Image.open(image_path) as source, Image.open(mask_path) as occlusion:
        image = source.convert('RGB')
        mask = np.asarray(occlusion.convert('L')) > 127
    if image.size != (1024, 1024) or mask.shape != (1024, 1024) or not mask.any() or np.any(np.asarray(image)[mask]):
        raise ValueError('Expected a black-masked 1024px input: ' + name)

    def reading(seed, label, picture):
        folder = raw_dir / f'seed{seed}'
        record = read(folder / f'target_{label}.json')
        if (record['source'] != label or record['seed'] != seed or record['source_sha256'] != sha(picture)
                or record['teacher']['source_skeleton_used']):
            raise ValueError(f'Raw HybrIK provenance mismatch: {name}/{label}/{seed}')
        with np.load(folder / f'teacher_{label}.npz', allow_pickle=False) as arrays:
            points = openpose(arrays['openpose0'])
            geometry = {key: arrays[key].tolist() for key in GEOMETRY_KEYS} if label == 'input' else None
        return points, geometry

    raw, geometry = reading(SEEDS[0], 'input', image_path)
    baseline = baseline_case(root, name)
    final_images = [baseline / 'runs' / f'B0_sdxl_baseline_seed{seed}' / 'final_composited.png' for seed in final_seeds]
    finals = [reading(seed, 'b0_final', picture)[0] for seed, picture in zip(final_seeds, final_images)]
    anchors = pixels(read(targets / 'visible_pose_hybrik.json')['points'])
    chains = [read(targets / f'seed{seed}/target_input.json')['masked_bones'] for seed in SEEDS]
    bones = [tuple(edge) for edge in chains[0]]
    if any((edge not in EDGES or anchors[edge[1]] is not None) for edge in bones) or not bones:
        raise ValueError('T4a masked bones and visible anchors disagree: ' + name)
    if chains[0] != chains[1]:
        raise ValueError('The T4a seeds use different masked bones: ' + name)
    provenance = dict(input_image_sha256=sha(image_path), mask_sha256=sha(mask_path),
                      b0_final_image_sha256={str(seed): sha(path) for seed, path in zip(final_seeds, final_images)},
                      raw_archive_sha256=inventory, t4a_input_sha256=archived['t4a_target_sha256'])
    return dict(image=image, mask=mask, raw=raw, geometry=geometry, finals=finals, anchors=anchors,
                bones=bones, provenance=provenance)


def hypothesis_path(root, name, method):
    return root / 'teacher_hypotheses' / name / f'{method}.json'


def hypothesis_identity(name, case, method):
    return dict(method=method, count=HYPOTHESIS_COUNTS[method], seed=inference_seed(method, name),
                input_image_sha256=case['provenance']['input_image_sha256'],
                input_reading_sha256=case['provenance']['raw_archive_sha256']['seed100/teacher_input.npz'],
                masked_bones=[list(edge) for edge in case['bones']], nrdf=False)


def read_hypothesis(path, expected):
    record = read(path)
    if (any(record[key] != value for key, value in expected.items()) or
            not 0 <= record['mode_index'] < expected['count'] or
            (expected['method'] == 'humr' and (record['mode_index'] != 0 or
                                              record['bbox_xyxy'] != [0, 0, 1024, 1024])) or
            (expected['method'] == 'dposer' and record['unobserved_smplx_body_rows'] !=
             dposer_body_rows([tuple(edge) for edge in expected['masked_bones']]))):
        raise ValueError('Hypothesis mode provenance mismatch: ' + str(path))
    openpose(record['points_px'])
    return record


def infer_mode(model, case, method, seed):
    import torch

    torch.manual_seed(seed)
    options = {'body_rows': dposer_body_rows(case['bones'])} if method == 'dposer' else {}
    points, mode, _, _, info = model.infer(case['image'], {'input_geometry': case['geometry']},
                                          None, 'full', **options)
    if points.shape != (HYPOTHESIS_COUNTS[method], 18, 2) or not np.isfinite(points).all():
        raise ValueError(f'Unexpected {method} hypothesis projections')
    return dict(info, mode_index=int(mode), points_px=openpose(points[mode]).tolist(),
                asset_sha256=model.provenance, torch_version=str(torch.__version__))


def run_method(root, cases, base, method):
    configure_inference_environment(base)
    model = None
    for name in cases:
        case = load_case(root, name)
        path = hypothesis_path(root, name, method)
        identity = hypothesis_identity(name, case, method)
        if not path.is_file():
            if model is None:
                model = open_hypothesis_model(base, method)
            inferred = infer_mode(model, case, method, identity['seed'])
            temporary = path.with_suffix('.tmp-' + uuid4().hex)
            write(temporary, dict(inferred, **identity))
            read_hypothesis(temporary, identity)
            temporary.rename(path)
        else:
            read_hypothesis(path, identity)
        print('FIXED HYPOTHESIS', method, name, flush=True)


def freeze_case(folder, name, case, modes):
    sources = dict(hybrik_raw=case['raw'], b0_median=b0_median_pose(case['raw'], case['finals'], case['bones']),
                   humr_mode=modes['humr']['points_px'], dposer_medoid=modes['dposer']['points_px'])
    inventory = {}
    for source, points in sources.items():
        target, assembly = stitch(case['anchors'], points)
        raster = Image.fromarray(np.rint(render_pose(target) * 255).astype(np.uint8))
        for seed in SEEDS:
            png = folder / f'seed{seed}' / f'target_{source}.png'
            png.parent.mkdir(parents=True, exist_ok=True)
            raster.save(png)
            metadata = png.with_suffix('.json')
            write(metadata, dict(seed=seed, source=source, source_step=0, nrdf=False, points_px=target,
                                 points=normalized(target), teacher_points_px=openpose(points).tolist(),
                                 masked_bones=case['bones'], assembly=assembly, raster_sha256=sha(png),
                                 provenance=case['provenance'],
                                 hypothesis={'humr_mode': modes['humr'], 'dposer_medoid': modes['dposer']}.get(source)))
            for path in (png, metadata):
                inventory[path.relative_to(folder).as_posix()] = sha(path)
    write(folder / 'complete.json', dict(case=name, provenance=case['provenance'], sha256=inventory))


def validate_teacher_targets(folder, name):
    folder = folder / 'teacher_targets'
    record = read(folder / 'complete.json')
    expected = {f'seed{seed}/target_{source}.{kind}' for seed in SEEDS
                for source in TEACHER_TARGET_GROUPS.values() for kind in ('png', 'json')}
    inventory = record['sha256']
    if (record['case'] != name or set(inventory) != expected or
            any(sha(folder / path) != inventory[path] for path in expected)):
        raise ValueError('Prepared fixed teacher targets changed: ' + name)
    for source in TEACHER_TARGET_GROUPS.values():
        raster = None
        for seed in SEEDS:
            png = folder / f'seed{seed}' / f'target_{source}.png'
            metadata = read(png.with_suffix('.json'))
            digest = inventory[png.relative_to(folder).as_posix()]
            if (metadata['seed'] != seed or metadata['source'] != source or metadata['source_step'] != 0 or
                    metadata['nrdf'] is not False or metadata['raster_sha256'] != digest or
                    metadata['provenance'] != record['provenance'] or
                    (raster is not None and digest != raster)):
                raise ValueError('Unexpected fixed target recipe: ' + str(png))
            raster = digest
    return folder


def render_check(root, names):
    from analyze_dose import load_source

    size, header = 256, 28
    board = Image.new('RGB', (7 * size, len(names) * (size + header)), '#171c23')
    for index, name in enumerate(names):
        case = load_case(root, name)
        archived = root / 'targets' / name
        targets = validate_teacher_targets(archived, name)
        t4a = read(archived / 'seed100/target_input.json')['points_px']
        truth = load_source(root / 'source_pose', name)
        panels = [(name.split('/')[0] + ' input', None), *(
            (label, read(targets / f'seed100/target_{source}.json')['points_px'])
            for label, source in TEACHER_TARGET_GROUPS.items()), ('T4a', t4a),
            ('Source pose' if truth else 'Source pose unavailable', pixels(truth) if truth else None)]
        photo = case['image'].resize((size, size)).convert('RGB')
        ys, xs = np.where(case['mask'])
        for col, (label, points) in enumerate(panels):
            panel = photo.copy()
            draw = ImageDraw.Draw(panel)
            scale = size / 1024
            draw.rectangle(tuple(v * scale for v in (xs.min(), ys.min(), xs.max(), ys.max())), outline='#ff5252', width=2)
            if points:
                for a, b in EDGES:
                    if points[a] is not None and points[b] is not None:
                        draw.line([tuple(v * scale for v in points[j]) for j in (a, b)], fill='#56edff', width=2)
            x, y = col * size, index * (size + header)
            board.paste(panel, (x, y + header))
            ImageDraw.Draw(board).text((x + 8, y + 8), label, fill='white')
    board.save(root / 'teacher_targets_check.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--method', choices=HYPOTHESIS_COUNTS)
    parser.add_argument('--hypotheses-home', type=Path, default=DEFAULT_HOME)
    args = parser.parse_args()
    root, base = args.root.resolve(), args.hypotheses_home.resolve()
    manifest = read(root / 'cases.json')
    names = manifest['cases']
    if manifest['robust_hybrik_groups'] != list(TEACHER_TARGET_GROUPS):
        raise ValueError('Expected the teacher-target experiment manifest')
    if args.method:
        run_method(root, names, base, args.method)
        return

    from run_teacher_benchmark import eligible_gpus, host_setup

    host = host_setup(root)
    if host['environment'].get('POSEGUIDANCE_HOST_ALIAS') != 'ws2auto':
        raise ValueError('Teacher target preparation requires ws2auto')
    for method in HYPOTHESIS_COUNTS:
        if all(hypothesis_path(root, name, method).is_file() for name in names):
            continue
        python = base / 'envs' / method / 'bin/python'
        if not python.is_file():
            raise FileNotFoundError(python)
        minimum = max(host['memory_gib']['hybrik_start'], 8 if method == 'humr' else 5)
        while not (gpus := eligible_gpus(root, minimum)):
            print('WAITING FOR HYPOTHESIS GPU', method, flush=True)
            time.sleep(30)
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpus[0]), PYTHONNOUSERSITE='1')
        subprocess.run([str(python), '-u', '-B', str(Path(__file__).resolve()), str(root),
                        '--method', method, '--hypotheses-home', str(base)], env=env, check=True)

    for name in names:
        targets = root / 'targets' / name
        if not (targets / 'teacher_targets').exists():
            case = load_case(root, name)
            modes = {method: read_hypothesis(hypothesis_path(root, name, method), hypothesis_identity(name, case, method))
                     for method in HYPOTHESIS_COUNTS}
            temporary = targets / ('.teacher_targets-' + uuid4().hex)
            freeze_case(temporary, name, case, modes)
            temporary.rename(targets / 'teacher_targets')
        validate_teacher_targets(targets, name)
    render_check(root, names)
    print('TEACHER TARGETS READY', root / 'teacher_targets_check.png', flush=True)


if __name__ == '__main__':
    main()
