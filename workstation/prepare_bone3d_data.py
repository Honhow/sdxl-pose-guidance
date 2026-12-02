"""Prepare EFT splits, check source projections, and record clean-image HybrIK references."""

import argparse
from collections import Counter
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parent / 'project'
if not PROJECT.is_dir():
    PROJECT = Path(__file__).resolve().parents[1] / 'project'
sys.path.insert(0, str(PROJECT / 'runtime'))
from common import digest, read_json, write_json
from geometry import PARENTS
from bone3d_eft import (annotation_file, coco_image_id, eft_pose, image_name, load_fits,
                        lspet_annotations, lspet_points, mpii_annotations, mpii_points,
                        projection_report, smpl_rest_basis, source_projection_errors)

SIZE = 1024
SEED = 20261127
CASES = ('ann_430225/lower_right_region', 'ann_477320/arm', 'ann_422536/arm', 'ann_450790/leg')
# SMPL indices, ordered from proximal to distal.
LIMBS = ((16, 18, 20), (17, 19, 21), (1, 4, 7), (2, 5, 8))
FULL_BLACK_PROB = .30
LARGE_BOX_PROB = .30
BOX_BINS = (0., .10, .20, .30, .40, 1.01)
EFT_TRAIN_FILES = {
    'MPII_ver01.json': ('mpii', 14667),  # actual file count (README table says 14,361)
    'LSPet_train_ver10.json': ('lspet', 2946),
    'LSPet_test_ver10.json': ('lspet', 2433),
}
EFT_COCO_FILE = 'COCO2014-Val-ver10.json'
COCO_TEST_COUNT = 2000
SWAP_COUNT = 500


def test_annotations(annotations):
    ids = {int(case.split('/')[0][4:]) for case in CASES}
    selected = {ann['id']: ann for ann in annotations if ann['id'] in ids}
    if set(selected) != ids or len({ann['image_id'] for ann in selected.values()}) != len(ids):
        raise ValueError('Unable to resolve four distinct held-out COCO image IDs')
    if selected[430225]['image_id'] != 181906:
        raise ValueError('Tennis COCO image ID mismatch')
    return {case: selected[int(case.split('/')[0][4:])] for case in CASES}


def sample_key(row):
    return row['dataset'], row['image_id']


def check_split(train, val, test=()):
    if not train or not val:
        raise ValueError('Empty EFT training or validation split')
    train_images = {sample_key(row) for row in train}
    val_images = {sample_key(row) for row in val}
    rows = [*train, *val, *test]
    if (train_images & val_images or any(row['dataset'] not in ('mpii', 'lspet') for row in [*train, *val])
            or any(row['dataset'] != 'coco' for row in test)
            or len({row['sample_id'] for row in rows}) != len(rows)):
        raise ValueError('Overlapping image groups, duplicate fit IDs or invalid EFT split source')


def split_eft(rows, rng, count=1000):
    groups = {}
    for row in rows:
        groups.setdefault(sample_key(row), []).append(row)
    keys = sorted(groups)
    val, train = [], []
    for position in rng.permutation(len(keys)):
        group = groups[keys[position]]
        (val if len(val) < count else train).extend(group)
    check_split(train, val)
    return train, val


def source_path(coco, info):
    name = info['file_name']
    for folder in ('train2017', 'images/train2017', 'val2017', 'images/val2017'):
        path = coco / folder / name
        if path.is_file():
            return path
    raise FileNotFoundError(f'COCO 2017 train/val image missing: {name}')


def xyxy(bbox):
    x, y, width, height = bbox
    return np.array([x, y, x + width, y + height], dtype=float)


def crop_transform(box):
    span = 1.8 * max(box[2:] - box[:2])
    scale = SIZE / span
    return [scale, scale], (SIZE / 2 - (box[:2] + box[2:]) * (scale / 2)).tolist()


def warp(image, scale, offset):
    sx, sy = scale
    ox, oy = offset
    return image.transform((SIZE, SIZE), Image.Transform.AFFINE,
                           (1 / sx, 0, -ox / sx, 0, 1 / sy, -oy / sy),
                           resample=Image.Resampling.BICUBIC, fillcolor=(0, 0, 0))


def rectangle_options(uv):
    points = np.asarray(uv)
    single = [points[list(chain)] for chain in LIMBS]
    return {1: [p for p in single if box_extent(p)],
            2: [p for i, first in enumerate(single) for second in single[i + 1:]
                if box_extent(p := np.concatenate((first, second)))]}


def box_extent(points):
    return bool((points >= 8).all() and (points < SIZE - 8).all() and np.ptp(points, axis=0).max() < 583)


def hidden_bones(points, box):
    points = np.asarray(points)
    box = np.asarray(box)
    inside = ((points >= box[:2]) & (points < box[2:])).all(axis=-1)
    return inside[..., 1:] & inside[..., PARENTS[1:]]


def sample_box(uv, rng, *, rectangular=False):
    if not rectangular and rng.random() < FULL_BLACK_PROB:
        return (0, 0, SIZE, SIZE), 'all_black'
    options = rectangle_options(uv)
    if not options[1]:
        raise ValueError('A rectangular sample needs at least one feasible full limb')
    large = rng.random() < LARGE_BOX_PROB
    quarter = [points for points in options[1] if np.ptp(points, axis=0).max() < 495]
    if large and options[2]:
        candidates = options[2]
        mode = 'two_limbs'
    elif large and quarter:
        candidates = quarter
        mode = 'quarter'
    else:
        candidates = options[1]
        mode = 'one_limb'
    points = candidates[rng.integers(len(candidates))]
    pad = rng.integers(8, 33)
    lower = np.maximum(0, np.floor(points.min(axis=0)).astype(int) - pad)
    upper = np.minimum(SIZE, np.floor(points.max(axis=0)).astype(int) + pad + 1)
    minimum = 512 if large else 250
    if mode == 'quarter' and max(upper - lower) > 512:
        pad = 8
        lower = np.maximum(0, np.floor(points.min(axis=0)).astype(int) - pad)
        upper = np.minimum(SIZE, np.floor(points.max(axis=0)).astype(int) + pad + 1)
    low = max(minimum, min(600, int(max(upper - lower))))
    if max(upper - lower) > 600:
        lower = np.floor(points.min(axis=0)).astype(int) - 8
        upper = np.floor(points.max(axis=0)).astype(int) + 9
        low = max(minimum, int(max(upper - lower)))
    side = 512 if mode == 'quarter' else int(rng.integers(low, 601))
    start = [int(rng.integers(max(0, b - side), min(a, SIZE - side) + 1)) for a, b in zip(lower, upper)]
    return (*start, start[0] + side, start[1] + side), mode


def feasible_black_probability(rows):
    fraction = sum(row['rectangle_feasible'] for row in rows) / len(rows)
    if fraction < 1 - FULL_BLACK_PROB:
        raise ValueError('Too few EFT fits support rectangles for the requested 70/30 input mix')
    return 1 - (1 - FULL_BLACK_PROB) / fraction


def mixed_box(row, rng, black_probability):
    if rng.random() < black_probability or not row['rectangle_feasible']:
        return (0, 0, SIZE, SIZE), 'all_black'
    return sample_box(row['label']['uv'], rng, rectangular=True)


def box_area(box):
    return ((box[2] - box[0]) * (box[3] - box[1])) / SIZE ** 2


def area_bin(area):
    index = int(np.searchsorted(BOX_BINS, area, side='right')) - 1
    return '100%' if area == 1 else f'{BOX_BINS[index]:.0%}-{min(1., BOX_BINS[index + 1]):.0%}'


def label_on_canvas(label, scale, offset):
    result = dict(label)
    result['uv'] = (np.asarray(label['uv']) * scale + offset).tolist()
    result['focal'] = (np.asarray(label['focal']) * scale).tolist()
    result['principal'] = (np.asarray(label['principal']) * scale + offset).tolist()
    return result


def directions(joints):
    differences = joints[1:] - joints[PARENTS[1:]]
    lengths = np.linalg.norm(differences, axis=-1)
    if not np.isfinite(differences).all() or np.any(lengths < 1e-6):
        raise ValueError('Invalid SMPL bone directions')
    return differences / lengths[:, None], lengths


class CleanHybrIK:
    def __init__(self, host, reference):
        import torch
        from heatmap_shift import install
        from hybrik_native import block_network, make_model, precision

        repo = Path(host['paths']['hybrik_repo'])
        hashes = reference['hybrik_asset_sha256']
        for path, expected in hashes.items():
            relative = Path(path.split('/HybrIK/', 1)[1])
            if digest(repo / relative) != expected:
                raise ValueError(f'HybrIK asset hash mismatch: {relative}')
        asset = dict(config=str(repo / 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                     checkpoint=str(repo / 'pretrained_models/hybrik_hrnet.pth'))
        block_network()
        sys.path.insert(0, str(repo))
        cwd = Path.cwd()
        try:
            os.chdir(repo)
            self.precision = precision(torch)
            self.model, self.transform, _ = make_model(asset, torch)
            install(self.model)
        finally:
            os.chdir(cwd)
        self.torch = torch
        self.hashes = hashes
        if not np.array_equal(self.model.smpl.parents.cpu().numpy()[:24], PARENTS):
            raise ValueError('Unexpected HybrIK SMPL joint order')

    def __call__(self, image, box):
        torch = self.torch
        rgb = np.asarray(image.convert('RGB'), dtype=np.float32)
        inp, adjusted, principal = self.transform.test_transform(rgb, list(box))
        adjusted, principal = np.asarray(adjusted), np.asarray(principal)
        focal = (adjusted[2:] - adjusted[:2]) * float(self.model.focal_length) / float(self.model.input_size)
        with torch.no_grad():
            native = self.model(inp[None].cuda(), flip_test=True,
                                bboxes=torch.as_tensor(adjusted, dtype=torch.float32, device='cuda')[None],
                                img_center=torch.as_tensor(principal, dtype=torch.float32, device='cuda')[None])
        root = native.cam_root.reshape(3).cpu().numpy()
        joints = native.pred_xyz_jts_24_struct.reshape(24, 3).cpu().numpy() * float(self.model.depth_factor)
        joints = joints - joints[:1] + root
        if np.any(joints[:, 2] <= 0) or not np.isfinite(joints).all():
            raise ValueError('Invalid SMPL camera depths')
        raw = native.pred_xyz_jts_29.reshape(29, 3).cpu().numpy() * float(self.model.depth_factor) + root
        raw_uv = (native.pred_uvd_jts.reshape(29, 3).cpu().numpy()[:, :2] + .5) * (
            adjusted[2:] - adjusted[:2]) + adjusted[:2]
        if not np.allclose(raw[:, :2] / raw[:, 2:] * focal + principal, raw_uv, atol=.05, rtol=0):
            raise ValueError('HybrIK camera projection disagrees with native crop coordinates')
        unit, lengths = directions(joints)
        uv = joints[:, :2] / joints[:, 2:] * focal + principal
        confidence = getattr(native, 'maxvals', None)
        confidence = None if confidence is None else [
            float(value) if np.isfinite(value) else None for value in confidence.cpu().numpy().ravel()]
        # Some HybrIK variants expose scores rather than maxvals.
        if confidence is None and getattr(native, 'scores', None) is not None:
            confidence = [float(value) if np.isfinite(value) else None
                          for value in native.scores.cpu().numpy().ravel()]
        return dict(directions=unit.tolist(), lengths=lengths.tolist(), root=root.tolist(),
                    uv=uv.tolist(), focal=focal.tolist(), principal=principal.tolist(), confidence=confidence)


def recover_case_crop(source, available, mask):
    """Register the original COCO pixels to the legacy case's visible region."""
    import cv2

    sift = cv2.SIFT_create()
    region = cv2.erode(np.uint8(~mask & (available.max(axis=2) > 0)) * 255, np.ones((11, 11), np.uint8))
    a, da = sift.detectAndCompute(np.asarray(source.convert('L')), None)
    b, db = sift.detectAndCompute(cv2.cvtColor(available, cv2.COLOR_RGB2GRAY), region)
    if da is None or db is None or len(db) < 2:
        raise ValueError('Too few visible image features for case registration')
    matches = [m for pair in cv2.BFMatcher().knnMatch(da, db, k=2) if len(pair) == 2
               for m, n in [pair] if m.distance < .72 * n.distance]
    if len(matches) < 10:
        raise ValueError('Too few COCO-to-case image matches')
    xy = np.array([a[m.queryIdx].pt for m in matches])
    uv = np.array([b[m.trainIdx].pt for m in matches])
    _, inliers = cv2.estimateAffine2D(xy, uv, ransacReprojThreshold=3.)
    if inliers is None or inliers.sum() < 10:
        raise ValueError('Unable to register legacy case canvas')
    keep = inliers.ravel().astype(bool)
    if np.any(np.ptp(uv[keep], axis=0) < 70):
        raise ValueError('Visible matches do not constrain both canvas axes')
    scale, offset = np.array([np.polyfit(xy[keep, i], uv[keep, i], 1) for i in range(2)]).T
    rms = float(np.sqrt(np.mean(np.sum((xy[keep] * scale + offset - uv[keep]) ** 2, axis=1))))
    if np.any(scale <= 0) or rms > 2.5:
        raise ValueError(f'Invalid case registration: {rms:.2f} px')
    return scale, offset, dict(inliers=int(keep.sum()), rms_px=rms)


def mask_box(mask):
    y, x = np.nonzero(mask)
    if len(x) == 0:
        raise ValueError('Case mask is empty')
    return [int(x.min()), int(y.min()), int(x.max() + 1), int(y.max() + 1)]


def find_b0(base, case, seed):
    flat = case.replace('/', '_')
    # Only archived pre-step FP32 latents and their original inpainting conditioning are comparable.
    final_seen = False
    for batch in sorted((p for p in base.iterdir() if p.is_dir()), reverse=True):
        for location in ('outputs/stage1', 'outputs', 'reference_b0', 'reference_b0_readout'):
            folder = batch / location / flat
            for group in ('B0_sdxl_baseline', 'B0_readout', 'B0_keypoint'):
                tag = f'{group}_seed{seed}'
                run = folder / 'runs' / tag
                final, complete = run / 'final_composited.png', run / 'complete.json'
                if not final.is_file():
                    continue
                final_seen = True
                condition = folder / 'frozen_conditioning.npz'
                if not condition.is_file() or not complete.is_file():
                    continue
                latents = {str(step): folder / 'baseline_prefix' / f'seed{seed}' / f'step_{step:03d}.npz'
                           for step in range(5, 51, 5)}
                frames = {str(step): folder / 'frames' / tag / f'raw_{step - 1:03d}.png' for step in range(5, 51, 5)}
                if not all(path.is_file() for path in (*latents.values(), *frames.values())):
                    continue
                run_record = read_json(complete)
                if (run_record.get('final_sha256') != digest(final) or run_record.get('method') != 'baseline'
                        or run_record.get('steps') != 100 or run_record.get('case') != case
                        or run_record.get('seed') != seed):
                    continue
                if not all(match_archived_step(path, frames[step], run_record) for step, path in latents.items()):
                    continue
                return dict(state='available', final=str(final), conditioning=str(condition),
                            latents={step: str(path) for step, path in latents.items()},
                            group=group, conditioning_sha256=digest(condition))
    return dict(state='unavailable', reason='no compatible archived pre-step latents and conditioning'
                if final_seen else 'no archived B0 final image')


def match_archived_step(path, raw, run_record):
    try:
        with np.load(path, allow_pickle=False) as saved:
            if not {'latent', 'raw_sha256', 'initial_sha256'} <= set(saved.files):
                return False
            return (saved['latent'].shape == (1, 4, 128, 128) and saved['latent'].dtype == np.float32
                    and np.isfinite(saved['latent']).all()
                    and saved['raw_sha256'].item() == digest(raw)
                    and saved['initial_sha256'].item() == run_record.get('initial_sha256'))
    except (OSError, ValueError):
        return False


def prepare_cases(root, coco, selected, images, teacher):
    results = []
    for case, ann in selected.items():
        if case == CASES[-1]:
            continue
        info = images[ann['image_id']]
        path = source_path(coco, info)
        inputs = root / 'cases' / case / 'inputs'
        with Image.open(path) as source, Image.open(inputs / 'available_rgb.png') as visible, Image.open(inputs / 'mask.png') as hole:
            source = source.convert('RGB')
            visible = np.asarray(visible.convert('RGB'))
            mask = np.asarray(hole.convert('L')) > 127
        if mask.shape != (SIZE, SIZE) or visible.shape != (SIZE, SIZE, 3) or np.any(visible[mask]):
            raise ValueError(f'Invalid black input for {case}')
        rect = mask_box(mask)
        if int(mask.sum()) != (rect[2] - rect[0]) * (rect[3] - rect[1]):
            raise ValueError(f'Case mask is not rectangular: {case}')
        scale, offset, registration = recover_case_crop(source, visible, mask)
        box = xyxy(ann['bbox'])
        label = label_on_canvas(teacher(source, box), scale, offset)
        mapped_box = np.tile(scale, 2) * box + np.tile(offset, 2)
        record = dict(case=case, image_id=ann['image_id'], source=str(path), source_sha256=digest(path),
                      scale=scale.tolist(), offset=offset.tolist(), box=rect, label=label,
                      target_source='HybrIK clean COCO original', registration=registration, baselines={})
        for seed in (100, 101):
            archive = find_b0(root.parent, case, seed)
            if archive['state'] == 'available':
                with Image.open(archive['final']) as final:
                    archive['label'] = teacher(final, mapped_box)
                archive['final_sha256'] = digest(archive['final'])
            record['baselines'][str(seed)] = archive
        results.append(record)
    write_json(root / 'case_labels.json', results)


def image_index(folder):
    images = {}
    for path in sorted(folder.rglob('*')):
        if path.suffix.lower() not in ('.jpg', '.jpeg', '.png') or not path.is_file():
            continue
        key = path.name.lower()
        if key in images:
            raise ValueError(f'Ambiguous dataset image {key}: {images[key]}, {path}')
        images[key] = path
    if not images:
        raise FileNotFoundError(f'No extracted images at {folder}')
    return images


def coco_annotations(coco, test_ids):
    case_ids = {int(case.split('/')[0][4:]) for case in CASES}
    test, cases, images, files = {}, {}, {}, []
    for split in ('val2014', 'val2017', 'train2017'):
        path = coco / f'annotations/person_keypoints_{split}.json'
        if not path.is_file():
            continue
        files.append(path)
        document = read_json(path)
        for row in document['annotations']:
            if row['id'] in test_ids:
                test.setdefault(row['id'], row)
            if row['id'] in case_ids:
                cases.setdefault(row['id'], row)
        ids = {row['image_id'] for row in cases.values()}
        images.update({row['id']: row for row in document['images'] if row['id'] in ids})
    return test, test_annotations(cases.values()), images, files


def eft_record(dataset, sample_id, image_id, source, pose):
    joints, uv, valid, camera, center, side = pose
    box = np.r_[center - side / 2, center + side / 2]
    scale, offset = crop_transform(box)
    unit, lengths = directions(joints)
    uv = uv * scale + offset
    return dict(dataset=dataset, sample_id=sample_id, image_id=image_id, source=str(source),
                source_bbox=box.tolist(), scale=scale, offset=offset,
                rectangle_feasible=bool(rectangle_options(uv)[1]),
                label=dict(directions=unit.tolist(), lengths=lengths.tolist(), uv=uv.tolist(),
                           camera=camera.tolist(), openpose18_validity=valid.tolist()))


def eft_rows(datasets, coco, config, rest):
    eft = datasets / 'eft'
    mpii_file = annotation_file(datasets / 'mpii', 'mpii_human_pose*.mat', config.get('mpii_annotations'))
    lspet_file = annotation_file(datasets / 'lspet', 'joints.mat', config.get('lspet_annotations'))
    mpii = mpii_annotations(mpii_file)
    lspet = lspet_annotations(lspet_file)
    indexes = {'mpii': image_index(datasets / 'mpii/images'), 'lspet': image_index(datasets / 'lspet')}
    errors = {name: [] for name in ('mpii', 'lspet', 'coco')}
    fit_files = {}
    pool = []
    for name, (dataset, expected_count) in EFT_TRAIN_FILES.items():
        version, rows = load_fits(eft / name)
        if len(rows) != expected_count:
            raise ValueError(f'{name} has {len(rows)} fits, expected {expected_count}')
        fit_files[name] = dict(version=version, count=len(rows), sha256=digest(eft / name))
        for index, row in enumerate(rows):
            image = image_name(row)
            source = indexes[dataset].get(image.lower())
            if source is None:
                raise FileNotFoundError(f'Missing {dataset} image for EFT fit: {image}')
            pose = eft_pose(row, rest)
            points = mpii_points(mpii, image, pose[-2], pose[-1]) if dataset == 'mpii' else lspet_points(lspet, image)
            errors[dataset].append(source_projection_errors(dataset, points, pose))
            pool.append(eft_record(dataset, f'{name}:{index}', image.lower(), source, pose))
        print('EFT_FITS', name, len(rows), flush=True)
    version, rows = load_fits(eft / EFT_COCO_FILE)
    if len(rows) != 10510 or len({int(row['annotId']) for row in rows}) != len(rows):
        raise ValueError('Expected 10,510 distinct COCO2014-Val EFT persons')
    fit_files[EFT_COCO_FILE] = dict(version=version, count=len(rows), sha256=digest(eft / EFT_COCO_FILE))
    rng = np.random.default_rng(SEED + 41)
    chosen = [rows[index] for index in sorted(rng.choice(len(rows), COCO_TEST_COUNT, replace=False))]
    test_annotations_by_id, cases, images, coco_files = coco_annotations(coco, {int(row['annotId']) for row in chosen})
    test = []
    for row in chosen:
        ann_id = int(row['annotId'])
        image_id = coco_image_id(image_name(row))
        source = source_path(coco, dict(file_name=f'{image_id:012}.jpg'))
        pose = eft_pose(row, rest)
        annotation = test_annotations_by_id.get(ann_id)
        if annotation is not None:
            if annotation['image_id'] != image_id:
                raise ValueError(f'COCO image/annotation ID mismatch for EFT annotation {ann_id}')
            errors['coco'].append(source_projection_errors('coco', np.asarray(annotation['keypoints']).reshape(17, 3), pose))
        test.append(dict(eft_record('coco', f'coco:{ann_id}', image_id, source, pose), annotation_id=ann_id))
    expected = Counter(row['dataset'] for row in [*pool, *test])
    projections = projection_report(errors, expected)
    annotations = {str(path): digest(path) for path in (mpii_file, lspet_file, *coco_files)}
    return pool, test, cases, images, projections, fit_files, annotations


def label_clean_coco(root, test, teacher):
    for index, row in enumerate(test, 1):
        with Image.open(row['source']) as image:
            try:
                result = teacher(image, row['source_bbox'])
            except ValueError as error:
                if 'camera projection disagrees' in str(error):
                    raise
                row['hybrik_failure'] = str(error)
            else:
                row['hybrik_directions'] = result['directions']
        if index % 100 == 0:
            write_json(root / 'running.json', dict(stage='labeling', teacher_rows=index, target=len(test)))
            print('COCO_HYBRIK', index, len(test), flush=True)
    if not any('hybrik_directions' in row for row in test):
        raise RuntimeError('HybrIK produced no valid clean-image COCO test poses')


def prepare(root):
    host = read_json(root / 'host.json')
    config = host['bone3d_data']
    datasets = Path(config['datasets_root'])
    coco = Path(config['coco_root']).expanduser()
    neutral = Path(config['neutral_smpl'])
    reference = read_json(root / 'cases' / CASES[0] / 'reference.json')
    neutral_hash = digest(neutral)
    expected = [value for path, value in reference['hybrik_asset_sha256'].items() if Path(path).name == neutral.name]
    if [neutral_hash] != expected:
        raise ValueError('Configured neutral SMPL differs from the pinned workstation model')
    pool, test, selected, images, projections, sources, annotations = eft_rows(datasets, coco, config, smpl_rest_basis(neutral))
    write_json(root / 'eft_projection_check.json', projections)
    print('EFT_PROJECTION', projections, flush=True)
    if not all(row['passed'] for row in projections.values()):
        raise RuntimeError('EFT camera projection check failed; inspect eft_projection_check.json')
    rng = np.random.default_rng(SEED)
    train, val = split_eft(pool, rng)
    check_split(train, val, test)
    teacher = CleanHybrIK(host, reference)
    prepare_cases(root, coco, selected, images, teacher)
    label_clean_coco(root, test, teacher)

    splits = dict(train=train, validation=val, test=test)
    for split, rows in splits.items():
        write_json(root / f'{split}.json', rows)
    black_probability = {name: feasible_black_probability(rows) for name, rows in (('train', train), ('validation', val))}
    boxes = Counter()
    for row in train:
        box, kind = mixed_box(row, rng, black_probability['train'])
        boxes[f'{kind}/{area_bin(box_area(box))}'] += 1
    swap_rng = np.random.default_rng(SEED + 42)
    swap_ids = [test[index]['sample_id'] for index in sorted(swap_rng.choice(len(test), SWAP_COUNT, replace=False))]
    summary = dict(label_source='EFT SMPL fits, CC-BY-NC 4.0', eft_repository='https://github.com/facebookresearch/eft',
                   label_axes='camera +x right, +y down, +z forward',
                   eft_sources=sources, annotations_sha256=annotations,
                   neutral_smpl=str(neutral), neutral_smpl_sha256=neutral_hash,
                   transform='1024px square on EFT bbox center, side 1.8 * bbox_scale * 200, bicubic, black pad',
                   camera='EFT weak perspective; crop normalized xy = scale * joints_xy + [tx, ty]',
                   projection=projections, seed=SEED, target_validation_count=1000,
                   coco_sample_seed=SEED + 41, swap_sample_seed=SEED + 42,
                   split_counts={name: dict(Counter(row['dataset'] for row in rows)) for name, rows in splits.items()},
                   split_image_counts={name: len({sample_key(row) for row in rows}) for name, rows in splits.items()},
                   split_sha256={name: digest(root / f'{name}.json') for name in splits},
                   split_sample_ids={name: [row['sample_id'] for row in rows] for name, rows in splits.items()},
                   coco_test_image_ids=sorted({row['image_id'] for row in test}), coco_test_swap_recipients=swap_ids,
                   full_black_probability=FULL_BLACK_PROB, feasible_full_black_probability=black_probability,
                   rectangle_infeasible={name: sum(not row['rectangle_feasible'] for row in rows) for name, rows in splits.items()},
                   large_rect_probability=LARGE_BOX_PROB, box_area_bins=BOX_BINS, sampled_training_box_distribution=boxes,
                   hybrik_assets_sha256=teacher.hashes, teacher_precision=teacher.precision)
    write_json(root / 'data.json', summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    args = parser.parse_args()
    prepare(args.batch.resolve())
