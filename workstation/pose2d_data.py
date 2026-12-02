"""Use the pinned EFT split and project the five T4 facial mesh landmarks."""

import argparse
from pathlib import Path
import pickle

import numpy as np
from PIL import Image

from prepare_bone3d_data import COCO_TEST_COUNT, EFT_COCO_FILE, PARENTS, SIZE, check_split, sample_box
from bone3d_eft import coco_image_id, image_name, load_fits, project_eft, smpl_rest_basis
from common import digest, read_json, write_json
from geometry import fk
from hybrik_service import render_pose
from t4_geometry import FACE_VERTICES, OPENPOSE_FLIP, openpose18

FULL_BOX = (0, 0, SIZE, SIZE)


class FaceProjection:
    def __init__(self, neutral):
        self.rest, self.rest_blend = smpl_rest_basis(neutral)
        with neutral.open('rb') as stream:
            model = pickle.load(stream, encoding='latin1')
        indices = list(FACE_VERTICES)
        self.template = np.asarray(model['v_template'])[indices]
        self.shape = np.asarray(model['shapedirs'])[indices, :, :10]
        self.pose = np.asarray(model['posedirs'])[indices]
        self.weights = np.asarray(model['weights'])[indices]

    def vertices(self, beta, rotations):
        rest = self.rest + self.rest_blend @ beta
        global_rotations = rotations.copy()
        for joint, parent in enumerate(PARENTS[1:], 1):
            global_rotations[joint] = global_rotations[parent] @ rotations[joint]
        joints = fk(rest, rotations) + rest[0]
        offsets = self.template + self.shape @ beta + self.pose @ (rotations[1:] - np.eye(3)).ravel()
        skinned = np.einsum('jab,vjb->vja', global_rotations, offsets[:, None] - rest)
        return np.einsum('vj,vjc->vc', self.weights, skinned + joints)


def add_face_landmarks(root, data, rows):
    assets = read_json(root / 'eft_paths.json')
    neutral = Path(data['neutral_smpl'])
    if digest(neutral) != data['neutral_smpl_sha256']:
        raise ValueError('Unexpected neutral SMPL data')
    projector = FaceProjection(neutral)
    grouped = {}
    for row in rows:
        name, key = row['sample_id'].rsplit(':', 1)
        grouped.setdefault(EFT_COCO_FILE if name == 'coco' else name, []).append((int(key), row))
    for name, samples in grouped.items():
        path = Path(assets['datasets_root']) / 'eft' / name
        if digest(path) != data['eft_sources'][name]['sha256']:
            raise ValueError(f'EFT fit file differs from the pinned split: {name}')
        _, fits = load_fits(path)
        coco = name == EFT_COCO_FILE
        lookup = {int(fit['annotId']): fit for fit in fits} if coco else fits
        for key, row in samples:
            fit = lookup[key]
            image = image_name(fit)
            if (coco_image_id(image) if coco else image.lower()) != row['image_id']:
                raise ValueError(f'EFT fit image mismatch: {row["sample_id"]}')
            bbox = np.asarray(row['source_bbox'])
            points = projector.vertices(np.asarray(fit['parm_shape']).reshape(10),
                                        np.asarray(fit['parm_pose']).reshape(24, 3, 3))
            uv = project_eft(points, np.asarray(row['label']['camera']),
                             (bbox[:2] + bbox[2:]) / 2, bbox[2] - bbox[0])
            row['pose2d'] = openpose18(row['label']['uv'], uv * row['scale'] + row['offset'])


def load_projections(root, split, rows):
    path = root / 'labels' / f'{split}.json'
    saved = read_json(path)
    ids = [row['sample_id'] for row in rows]
    poses = np.asarray(saved['openpose18'], dtype=float)
    expected = read_json(root / 'source.json')['sha256'][f'{split}.json']
    if (saved['source_split_sha256'] != expected or saved['sample_ids'] != ids
            or poses.shape != (len(ids), 18, 2) or not np.isfinite(poses).all()):
        raise ValueError(f'Invalid Pose2D labels: {path}')
    for row, pose in zip(rows, poses):
        row['pose2d'] = pose


def prepare_labels(root, *, test=False):
    # Run in the existing HybrIK environment that originally read the SMPL pickle.
    manifest = read_json(root / 'source.json')
    source = Path(manifest['source_batch'])
    names = ('train', 'validation', 'test') if test else ('train', 'validation')
    for name in ('data', *names):
        if digest(source / f'{name}.json') != manifest['sha256'][f'{name}.json']:
            raise ValueError(f'Unpinned EFT file: {name}')
    data = read_json(source / 'data.json')
    all_splits = {name: read_json(source / f'{name}.json') for name in names}
    check_split(*all_splits.values())
    counts = (19046, 1000, COCO_TEST_COUNT) if test else (19046, 1000)
    for (name, rows), count in zip(all_splits.items(), counts):
        if len(rows) != count or [row['sample_id'] for row in rows] != data['split_sample_ids'][name]:
            raise ValueError(f'Unexpected pinned EFT samples: {name}')
    splits = {'test': all_splits['test']} if test else all_splits
    add_face_landmarks(root, data, [row for rows in splits.values() for row in rows])
    for name, rows in splits.items():
        write_json(root / 'labels' / f'{name}.json', dict(
            source_split_sha256=manifest['sha256'][f'{name}.json'],
            sample_ids=[row['sample_id'] for row in rows], openpose18=[row['pose2d'].tolist() for row in rows]))
        print('POSE2D_LABELS', name, len(rows), flush=True)


def transform_openpose(points, flip, matrix, translation):
    points = points[list(OPENPOSE_FLIP)] if flip else points
    return (points - SIZE / 2) @ matrix.T + SIZE / 2 + SIZE * translation


def augmented_pose_sample(row, mask_rng, augmentation_rng, black_probability):
    from kp25d_data import eft_points
    from kp25d_v2_data import EDGE_PROBABILITY, FLIP_PROBABILITY, sample_composition, transform_image

    # Sample the same crops and candidate boxes for both training heads.
    rectangular = mask_rng.random() >= black_probability and row['rectangle_feasible']
    flip = augmentation_rng.random() < FLIP_PROBABILITY
    edge = augmentation_rng.random() < EDGE_PROBABILITY
    points = eft_points(row)
    matrix, translation, body = sample_composition(row, points, flip, edge, augmentation_rng, rectangular)
    flipped = matrix[0, 0] < 0
    pose = transform_openpose(row['pose2d'], flipped, matrix, translation)
    box, mode = sample_box(body[:, :2] * SIZE, mask_rng, rectangular=True) if rectangular else (FULL_BOX, 'all_black')
    with Image.open(row['source']) as image:
        clean = transform_image(image.convert('RGB'), row, matrix, translation)
    return clean, pose, box, mode


def training_box(variant, mixed_box):
    return FULL_BOX if variant == 'P2f' else mixed_box


def on_canvas(points):
    return ((points >= 0) & (points < SIZE)).all(axis=-1)


def pose_raster(points):
    # Use the identical 1024→128 rasterizer as the fixed Spatial teacher.
    return render_pose([point.tolist() if valid else None for point, valid in zip(points, on_canvas(points))])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--test', action='store_true')
    args = parser.parse_args()
    prepare_labels(args.batch.resolve(), test=args.test)
