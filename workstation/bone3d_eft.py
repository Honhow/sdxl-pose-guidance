"""Parse EFT SMPL fits and audit their weak-perspective camera against source annotations."""

from collections import defaultdict
from pathlib import Path
import pickle
import re

import numpy as np

from common import read_json
from geometry import LANDMARKS, PARENTS, fk

EFT_SIZE = 224
SMPL_LIMB_JOINTS = np.array([16, 18, 20, 17, 19, 21, 1, 4, 7, 2, 5, 8])
SOURCE_JOINTS = {
    'mpii': [13, 14, 15, 12, 11, 10, 3, 4, 5, 2, 1, 0],
    'lspet': [9, 10, 11, 8, 7, 6, 3, 4, 5, 2, 1, 0],
    'coco': [5, 7, 9, 6, 8, 10, 11, 13, 15, 12, 14, 16],
}
OPENPOSE_JOINTS = [dict(LANDMARKS)[joint] for joint in SMPL_LIMB_JOINTS]


def load_fits(path):
    document = read_json(path)
    rows = document.get('data')
    if 'ver' not in document or not isinstance(rows, list) or not rows:
        raise ValueError(f'Invalid EFT data file: {path}')
    return document['ver'], rows


def image_name(row):
    return Path(row['imageName'].replace(chr(92), '/')).name


def coco_image_id(name):
    match = re.fullmatch(r'(?:COCO_val2014_)?([0-9]{12})[.]jpg', name, re.IGNORECASE)
    if match is None:
        raise ValueError(f'Unexpected COCO2014-Val filename: {name}')
    return int(match[1])


def smpl_rest_basis(path):
    """Regress the template and each shape blend separately, once for the neutral SMPL asset."""
    with path.open('rb') as stream:
        model = pickle.load(stream, encoding='latin1')
    tree = np.asarray(model['kintree_table'])
    index = {int(joint_id): i for i, joint_id in enumerate(tree[1])}
    parents = [-1] + [index[int(parent_id)] for parent_id in tree[0, 1:]]
    if not np.array_equal(parents, PARENTS):
        raise ValueError('Neutral SMPL joint tree differs from the 24-joint readout')
    template = np.asarray(model['v_template'], dtype=float)
    shapedirs = np.asarray(model['shapedirs'], dtype=float)[:, :, :10]
    regressor = model['J_regressor']
    rest = np.asarray(regressor @ template)
    blend = np.asarray(regressor @ shapedirs.reshape(len(template), 30)).reshape(24, 3, 10)
    return rest, blend


def eft_box(row):
    center = np.asarray(row['bbox_center'], dtype=float).reshape(2)
    side = float(np.asarray(row['bbox_scale']).item()) * 200
    if not np.isfinite(center).all() or not np.isfinite(side) or side <= 0:
        raise ValueError('Invalid EFT bbox center or scale')
    return center, side


def project_eft(joints, camera, center, side):
    """EFT's crop-normalized body camera uses scale times xy plus translation."""
    return center + (joints[:, :2] * camera[0] + camera[1:]) * (side / 2)


def eft_pose(row, rest_basis):
    if row.get('smpltype', 'smpl').lower() != 'smpl':
        raise ValueError('Expected EFT SMPL parameters')
    pose = np.asarray(row['parm_pose'], dtype=float).reshape(24, 3, 3)
    beta = np.asarray(row['parm_shape'], dtype=float).reshape(10)
    camera = np.asarray(row['parm_cam'], dtype=float).reshape(3)
    if (not np.isfinite(camera).all() or camera[0] <= 0 or not np.isfinite(beta).all()
            or not np.allclose(pose @ pose.transpose(0, 2, 1), np.eye(3), atol=.002)
            or not np.allclose(np.linalg.det(pose), 1., atol=.002)):
        raise ValueError('Invalid EFT camera, shape or rotation matrices')
    template, blend = rest_basis
    rest = template + blend @ beta
    # The root rotation is already in camera axes. Preserve SMPL's shaped pelvis for projection.
    joints = fk(rest, pose) + rest[0]
    center, side = eft_box(row)
    uv = project_eft(joints, camera, center, side)
    valid = np.asarray(row['joint_validity_openpose18'], dtype=float).reshape(18)
    if not np.isfinite(valid).all():
        raise ValueError('Invalid EFT OpenPose joint validity mask')
    return joints, uv, valid, camera, center, side


def source_projection_errors(dataset, points, pose_result):
    joints, uv, valid, camera, center, side = pose_result
    points = np.asarray(points, dtype=float)[SOURCE_JOINTS[dataset]]
    xy = points[:, :2]
    keep = (points[:, 2] > 0) & (valid[OPENPOSE_JOINTS] > 0) & np.isfinite(xy).all(axis=1)
    indices = SMPL_LIMB_JOINTS[keep]
    truth = xy[keep]
    reflected = joints.copy()
    reflected[:, 1] *= -1
    mirrored_uv = project_eft(reflected, camera, center, side)
    return (np.linalg.norm(uv[indices] - truth, axis=1) * EFT_SIZE / side,
            np.linalg.norm(mirrored_uv[indices] - truth, axis=1) * EFT_SIZE / side)


def projection_report(errors, expected_rows):
    report = {}
    for dataset, total in expected_rows.items():
        samples = [row for row in errors.get(dataset, []) if len(row[0])]
        if not samples:
            report[dataset] = dict(rows=total, compared_rows=0, passed=False)
            continue
        direct, mirrored = (np.concatenate(values) for values in zip(*samples))
        median = float(np.median(direct))
        flipped = float(np.median(mirrored))
        report[dataset] = dict(rows=total, compared_rows=len(samples), joints=len(direct),
                               median_eft_crop_px=median, median_1024_canvas_px=median * 1024 / (1.8 * EFT_SIZE),
                               median_reflected_y_eft_crop_px=flipped,
                               y_axis='down' if median < flipped else 'unverified',
                               passed=bool(median <= 35 and flipped > median and len(samples) >= .8 * total))
    return report


def annotation_file(root, pattern, configured):
    paths = [Path(configured).expanduser()] if configured else sorted(root.rglob(pattern))
    if len(paths) != 1 or not paths[0].is_file():
        raise FileNotFoundError(f'Expected one annotation file for {pattern} under {root}: {paths}')
    return paths[0]


def mpii_annotations(path):
    from scipy.io import loadmat

    release = loadmat(path, simplify_cells=True)['RELEASE']
    people = defaultdict(list)
    for image in np.atleast_1d(release['annolist']):
        if not isinstance(image, dict) or not isinstance(image.get('image'), dict):
            continue
        for person in np.atleast_1d(image.get('annorect', [])):
            if not isinstance(person, dict) or not isinstance(person.get('annopoints'), dict):
                continue
            points = np.zeros((16, 3))
            for point in np.atleast_1d(person['annopoints'].get('point', [])):
                points[int(point['id'])] = [float(point['x']) - 1, float(point['y']) - 1, 1.]
            xy = points[points[:, 2] != 0, :2]
            if len(xy) >= 2:
                lo, hi = xy.min(0), xy.max(0)
                people[image['image']['name'].lower()].append((points, (lo + hi) / 2, max(1., np.ptp(xy, axis=0).max())))
    return people


def mpii_points(people, name, center, side):
    candidates = people.get(name.lower(), [])
    if not candidates:
        return np.zeros((16, 3))
    # Use ground-truth extent and crop metadata only to identify the person.
    points, _, _ = min(candidates, key=lambda p: np.linalg.norm(p[1] - center) / side
                       + .25 * abs(np.log(side / (1.2 * p[2]))))
    return points


def lspet_annotations(path):
    from scipy.io import loadmat

    points = np.asarray(loadmat(path)['joints'], dtype=float)
    if points.ndim != 3 or 14 not in points.shape or 3 not in points.shape:
        raise ValueError(f'Unexpected LSPet joint array: {points.shape}')
    joints, coords = points.shape.index(14), points.shape.index(3)
    points = points.transpose(next(i for i in range(3) if i not in (joints, coords)), joints, coords)
    valid = np.isfinite(points[..., :2]).all(axis=-1) & (points[..., :2] > 0).all(axis=-1)
    points[..., :2] -= 1
    points[..., 2] = valid
    # HR-LSPET keeps the original im#####.png ids with 572 of 10,000 missing;
    # joints.mat holds the 9,428 present images in sorted file-name order.
    names = sorted(p.name for p in Path(path).parent.glob('im*.png'))
    if len(names) != len(points):
        raise ValueError(f'LSPet joints.mat has {len(points)} entries but {len(names)} images')
    return dict(zip(names, points))


def lspet_points(points, name):
    if not re.fullmatch(r'im[0-9]+[.](png|jpg)', name, re.IGNORECASE) or name not in points:
        raise ValueError(f'LSPet image does not map to joints.mat: {name}')
    return points[name]
