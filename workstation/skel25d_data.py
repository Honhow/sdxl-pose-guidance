"""Extend the archived P2b projections with EFT mesh landmark depths."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from prepare_bone3d_data import CASES, EFT_COCO_FILE, PARENTS, SIZE, check_split, sample_box
from bone3d_eft import coco_image_id, image_name, load_fits, project_eft
from common import digest, read_json, verify_marker, write_json
from pose2d_data import FULL_BOX, FaceProjection, load_projections, transform_openpose
from readout_skel25d import openpose_depth
from t4_geometry import FACE_OPENPOSE, OPENPOSE_FLIP


def eft_body_depth(label, pixels_per_unit):
    # The same parent-chain reconstruction used by kp25d_data.eft_points.
    increments = np.asarray(label['directions'])[:, 2] * np.asarray(label['lengths'])
    depths = np.zeros(24)
    for child, parent in enumerate(PARENTS[1:], 1):
        depths[child] = depths[parent] + increments[child - 1]
    return depths * pixels_per_unit / SIZE


def load_depth_labels(root, split, rows):
    load_projections(root, split, rows)
    record = read_json(root / 'labels' / f'{split}_depth.json')
    values = np.asarray(record['depths'], dtype=float)
    if (record['projection_sha256'] != digest(root / 'labels' / f'{split}.json')
            or record['sample_ids'] != [row['sample_id'] for row in rows]
            or values.shape != (len(rows), 18) or not np.isfinite(values).all()):
        raise ValueError(f'Invalid skeleton depth labels for {split}')
    for row, depth in zip(rows, values):
        row['openpose_depth'] = depth


def prepare_split(root, split, rows, data, projector):
    load_projections(root, split, rows)
    assets = read_json(root / 'eft_paths.json')
    groups = {}
    for row in rows:
        name, key = row['sample_id'].rsplit(':', 1)
        groups.setdefault(EFT_COCO_FILE if name == 'coco' else name, []).append((int(key), row))
    for name, members in groups.items():
        path = Path(assets['datasets_root']) / 'eft' / name
        if digest(path) != data['eft_sources'][name]['sha256']:
            raise ValueError(f'Unexpected EFT file {name}')
        _, fits = load_fits(path)
        coco = name == EFT_COCO_FILE
        indexed = {int(fit['annotId']): fit for fit in fits} if coco else fits
        for key, row in members:
            fit = indexed[key]
            image = image_name(fit)
            if (coco_image_id(image) if coco else image.lower()) != row['image_id']:
                raise ValueError(f'EFT fit image mismatch: {row["sample_id"]}')
            beta = np.asarray(fit['parm_shape']).reshape(10)
            face = projector.vertices(beta, np.asarray(fit['parm_pose']).reshape(24, 3, 3))
            bbox = np.asarray(row['source_bbox'])
            camera = np.asarray(row['label']['camera'])
            side = bbox[2] - bbox[0]
            face_xy = project_eft(face, camera, (bbox[:2] + bbox[2:]) / 2, side)
            np.testing.assert_allclose(face_xy * row['scale'] + row['offset'],
                                       row['pose2d'][list(FACE_OPENPOSE)], rtol=0, atol=1e-6)
            pelvis = projector.rest[0, 2] + projector.rest_blend[0, 2] @ beta
            pixels_per_unit = camera[0] * side / 2 * row['scale'][0]
            face_z = (face[:, 2] - pelvis) * pixels_per_unit / SIZE
            row['openpose_depth'] = openpose_depth(eft_body_depth(row['label'], pixels_per_unit), face_z)
    write_json(root / 'labels' / f'{split}_depth.json', dict(
        projection_sha256=digest(root / 'labels' / f'{split}.json'),
        sample_ids=[row['sample_id'] for row in rows], depths=[row['openpose_depth'].tolist() for row in rows]))


def calibrate(rows):
    from kp25d_v2_data import MAX_SCALE_CHANGE, MIN_EXPANSION

    # This envelope includes P2b's largest possible zoom and its unit-scale fallback.
    peaks = []
    for row in rows:
        bbox = np.asarray(row['source_bbox'])
        expansion = SIZE / ((bbox[2:] - bbox[:2]).max() * row['scale'][0])
        zoom_bound = max(1., expansion * (1 + MAX_SCALE_CHANGE) / MIN_EXPANSION)
        peaks.append(float(np.abs(row['openpose_depth']).max()) * zoom_bound)
    maximum = max(peaks)
    if not np.isfinite(maximum) or maximum <= 0:
        raise ValueError('Cannot calibrate depth without finite nonzero training labels')
    return dict(scale=.95 / maximum, split='train', people=len(rows), range_envelope_canvas=maximum,
                depth_units='kp25d v2 canvas fractions, +z forward, origin at hip midpoint',
                target_range=[-.999, .999], background=0., zoom_envelope=True)


def prepare(root, *, test):
    names = ('data.json', 'train.json', 'validation.json', f'cases/{CASES[0]}/reference.json')
    if test:
        names = (*names, 'test.json')
    manifest = read_json(root / 'source.json')
    source = Path(manifest['source_batch'])
    verify_marker(source, {'sha256': {name: manifest['sha256'][name] for name in names}})
    data = read_json(source / 'data.json')
    splits = {name: read_json(source / f'{name}.json')
              for name in (('train', 'validation', 'test') if test else ('train', 'validation'))}
    check_split(*splits.values())
    for (name, rows), count in zip(splits.items(), (19046, 1000, 2000)):
        if count != len(rows) or [row['sample_id'] for row in rows] != data['split_sample_ids'][name]:
            raise ValueError(f'Unexpected {name} split')
    prior = read_json(root / 'P2b_config.json')['config']
    if any(digest(root / 'labels' / f'{name}.json') != value for name, value in prior['projected_label_sha256'].items()):
        raise ValueError('RGB label bytes differ from P2b training')
    neutral = Path(data['neutral_smpl'])
    if digest(neutral) != data['neutral_smpl_sha256']:
        raise ValueError('Unexpected neutral SMPL asset')
    projector = FaceProjection(neutral)
    for name in (('test',) if test else ('train', 'validation')):
        prepare_split(root, name, splits[name], data, projector)


def calibrate_training_split(root):
    from kp25d_data import TRAIN_FILES, checked_source

    source, manifest = checked_source(root, TRAIN_FILES)
    rows = read_json(source / 'train.json')
    load_depth_labels(root, 'train', rows)
    config = calibrate(rows)
    config.update(training_sha256=manifest['sha256']['train.json'],
                  train_depth_sha256=digest(root / 'labels/train_depth.json'),
                  validation_depth_sha256=digest(root / 'labels/validation_depth.json'))
    write_json(root / 'depth_config.json', config)


def augmented_sample(row, mask_rng, augmentation_rng, black_probability):
    from kp25d_data import eft_points
    from kp25d_v2_data import EDGE_PROBABILITY, FLIP_PROBABILITY, sample_composition, transform_image

    # Match augmented_pose_sample's draws, then apply its zoom and flip to depth.
    rectangular = mask_rng.random() >= black_probability and row['rectangle_feasible']
    flip = augmentation_rng.random() < FLIP_PROBABILITY
    edge = augmentation_rng.random() < EDGE_PROBABILITY
    matrix, translation, body = sample_composition(row, eft_points(row), flip, edge, augmentation_rng, rectangular)
    flipped = matrix[0, 0] < 0
    pose = transform_openpose(row['pose2d'], flipped, matrix, translation)
    depth = row['openpose_depth'][list(OPENPOSE_FLIP)] if flipped else row['openpose_depth']
    depth = depth * np.linalg.norm(matrix[:, 0])
    box, mode = sample_box(body[:, :2] * SIZE, mask_rng, rectangular=True) if rectangular else (FULL_BOX, 'all_black')
    with Image.open(row['source']) as image:
        clean = transform_image(image.convert('RGB'), row, matrix, translation)
    return clean, pose, depth, box, mode


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--test', action='store_true')
    mode.add_argument('--calibrate', action='store_true')
    args = parser.parse_args()
    root = args.batch.resolve()
    if args.calibrate:
        calibrate_training_split(root)
    else:
        prepare(root, test=args.test)
