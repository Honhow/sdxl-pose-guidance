"""Shared file protocol for the independent COCO teacher benchmark."""

from pathlib import Path
import os
import re
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE / 'project' if (HERE / 'project').is_dir() else HERE.parent / 'project'
RUNTIME = PROJECT / 'runtime'
sys.path.insert(0, str(RUNTIME))
from common import digest, read_json, write_json

SIZE = 1024
SEEDS = (100, 101)
HYPOTHESIS_COUNTS = {'dposer': 10, 'humr': 25}
GROUP = 'B0_sdxl_baseline'
OCCLUSION = 'full'
LIMB_TYPES = ('arm', 'leg')
PER_LIMB = 20
CASE_COUNT = len(LIMB_TYPES)*PER_LIMB
GEOMETRY_VERSION = 3
PROTOCOL = dict(group=GROUP, method='baseline', steps=100, cfg=7.5, strength=1,
                scheduler='EulerDiscreteScheduler', precision='FP32 IEEE',
                noise_fp16_rounded=True, active_guidance_steps=[])


def runtime_dir(root):
    return root / 'runtime_inputs'


def preparation_dir(root):
    return root / 'inputs' / 'teacher-benchmark'


def prepared_path(root):
    return root / 'prepare_complete.json'


def input_dir(root, case_id):
    return runtime_dir(root) / case_id


def output_dir(root, case_id):
    return root / 'outputs' / case_id


def hypothesis_path(root, case_id, method):
    return output_dir(root, case_id) / f'{method}_hypotheses.json'


def hypothesis_failure_path(root, method):
    return root / f'failure_{method}.json'


def run_dir(root, case_id, seed):
    return output_dir(root, case_id) / 'runs' / f'{GROUP}_seed{seed}'


def load_cases(root, count=CASE_COUNT):
    manifest = read_json(runtime_dir(root) / 'cases.json')
    if set(manifest) != {'cases'}:
        raise ValueError('Unexpected runtime manifest fields')
    ids = set()
    for case in manifest['cases']:
        if set(case) != {'id', 'rgb_sha256', 'mask_sha256'}:
            raise ValueError('Unexpected runtime case fields')
        case_id = case['id']
        if not re.fullmatch(r'case_[0-9]{3}_full', case_id) or case_id in ids:
            raise ValueError(f'Invalid or duplicate full case ID: {case_id}')
        ids.add(case_id)
    if len(ids) != count:
        raise ValueError(f'Expected {count} unique full benchmark cases')
    return manifest['cases']


def preparation_record(root, cases):
    artifacts = (runtime_dir(root)/'cases.json', runtime_dir(root)/'mask_tasks.json',
                 preparation_dir(root)/'overview.png')
    return dict(geometry_version=GEOMETRY_VERSION, occlusion=OCCLUSION,
                case_ids=[case['id'] for case in cases],
                sha256={path.relative_to(root).as_posix(): digest(path) for path in artifacts})


def load_prepared_cases(root, count=CASE_COUNT):
    record = read_json(prepared_path(root))
    cases = load_cases(root, count)
    if record != preparation_record(root, cases):
        raise ValueError('Prepared full-mask inputs or overview differ from the previewed cohort')
    return cases


def load_images(root, case):
    import numpy as np
    from PIL import Image

    folder = input_dir(root, case['id'])
    paths = {path.name for path in folder.iterdir()}
    if paths != {'available_rgb.png', 'mask.png'}:
        raise ValueError(f'Unexpected files in generation/teacher input: {folder}: {paths}')
    images = []
    for name, mode, hash_key in (('available_rgb.png', 'RGB', 'rgb_sha256'),
                                 ('mask.png', 'L', 'mask_sha256')):
        path = folder / name
        if digest(path) != case[hash_key]:
            raise ValueError(f'Input hash mismatch: {path}')
        with Image.open(path) as image:
            if image.mode != mode or image.size != (SIZE, SIZE):
                raise ValueError(f'Invalid image mode or dimensions: {path}')
            images.append(image.copy())
    rgb, mask = images
    pixels = np.asarray(mask)
    y, x = np.where(pixels == 255)
    if (not x.size or np.any((pixels != 0) & (pixels != 255))
            or x.size != (x.max()-x.min()+1)*(y.max()-y.min()+1)
            or np.any(np.asarray(rgb)[pixels == 255])):
        raise ValueError(f'Expected one filled binary rectangle over black RGB: {folder}')
    return rgb, mask


def save_png(path, image, staging=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.parent if staging is None else staging
    staging.mkdir(parents=True, exist_ok=True)
    temp = staging / f'.{path.name}.{os.getpid()}.tmp'
    image.save(temp, format='PNG')
    temp.replace(path)


def checked_record(path, expected):
    if not path.is_file():
        return None
    record = read_json(path)
    if any(record.get(key) != value for key, value in expected.items()):
        raise ValueError(f'Saved record differs from the requested run: {path}')
    return record


def load_final(root, case, seed, identity):
    folder = run_dir(root, case['id'], seed)
    record = checked_record(folder / 'complete.json', dict(
        PROTOCOL, case=case, seed=seed, identity=identity))
    if record is None:
        return None
    noise = root / 'seed_noise.json'
    if noise.is_file() and record.get('noise') != read_json(noise)['fields'][str(seed)]:
        raise ValueError(f'Saved B0 seed noise differs: {folder}')
    final = folder / 'final_composited.png'
    if digest(final) != record['final_sha256']:
        raise ValueError(f'Saved B0 final changed: {final}')
    return final


def load_teacher(path, expected):
    import numpy as np

    record = checked_record(path, expected)
    if record is not None:
        for field in ('hybrik_px', 'nrdf_px', 't4_px'):
            if field == 't4_px' and record[field] is None and record.get('assembly_error'):
                continue
            points = np.asarray(record[field])
            if points.shape != (18, 2) or not np.isfinite(points).all():
                raise ValueError(f'Invalid {field}: {path}')
    return record


def load_hypotheses(path, expected, count):
    import numpy as np

    record = checked_record(path, expected)
    if record is not None:
        for key, shape in (('hypotheses_px', (count, 18, 2)), ('nrdf_mode_px', (18, 2))):
            points = np.asarray(record[key])
            if points.shape != shape or not np.isfinite(points).all():
                raise ValueError(f'Invalid {key}: {path}')
        if type(record['mode_index']) is not int or not 0 <= record['mode_index'] < count:
            raise ValueError(f'Invalid mode index: {path}')
    return record
