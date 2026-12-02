"""Online image and SMPL augmentation for the v2 training split."""

import numpy as np
from PIL import Image

from kp25d_data import eft_points
from prepare_bone3d_data import SIZE, rectangle_options, sample_box

# SMPL joint order. Spine, pelvis, neck and head stay in place.
LEFT_RIGHT = np.array([0, 2, 1, 3, 5, 4, 6, 8, 7, 9, 11, 10, 12, 14, 13, 15,
                       17, 16, 19, 18, 21, 20, 23, 22])
FLIP_PROBABILITY = .5
MAX_ROTATION = 30.
MAX_SCALE_CHANGE = .3
RECTANGLE_ATTEMPTS = 12
MIN_EXPANSION, MAX_EXPANSION = 1.2, 3.
EDGE_PROBABILITY = .2
EDGE_MARGIN = .015
MAX_EDGE_CROP = .12


def similarity(flip, angle, scale):
    theta = np.deg2rad(angle)
    cosine, sine = np.cos(theta), np.sin(theta)
    # With y pointing down, positive angles rotate clockwise in the image.
    rotation = np.array([[cosine, -sine], [sine, cosine]])
    return scale * rotation @ np.diag([-1 if flip else 1, 1])


def transform_points(points, flip, matrix, translation=0.):
    result = points[LEFT_RIGHT].copy() if flip else points.copy()
    result[:, :2] = (result[:, :2] - .5) @ matrix.T + .5 + translation
    # Weak-perspective projection changes the canvas units of z with the zoom.
    result[:, 2] *= np.linalg.norm(matrix[:, 0])
    return result


def transform_image(image, row, matrix, translation=0.):
    # Compose the original crop and augmentation, so the source is sampled once.
    linear = matrix @ np.diag(row['scale'])
    shift = matrix @ (np.asarray(row['offset']) - SIZE / 2) + SIZE / 2 + SIZE * translation
    inverse = np.linalg.inv(linear)
    coefficients = tuple(np.column_stack((inverse, -inverse @ shift)).ravel())
    return image.transform((SIZE, SIZE), Image.Transform.AFFINE, coefficients,
                           resample=Image.Resampling.BICUBIC, fillcolor=(0, 0, 0))


def sample_composition(row, points, flip, edge, rng, rectangular):
    box = np.asarray(row['source_bbox'])
    original_expansion = SIZE / ((box[2:] - box[:2]).max() * row['scale'][0])
    for _ in range(RECTANGLE_ATTEMPTS):
        expansion = rng.uniform(MIN_EXPANSION, MAX_EXPANSION)
        zoom = rng.uniform(max(1 - MAX_SCALE_CHANGE, expansion / MAX_EXPANSION),
                           min(1 + MAX_SCALE_CHANGE, expansion / MIN_EXPANSION))
        matrix = similarity(flip, rng.uniform(-MAX_ROTATION, MAX_ROTATION), original_expansion * zoom / expansion)
        transformed = transform_points(points, flip, matrix)
        uv = transformed[:, :2]
        lower, upper = uv.min(axis=0), uv.max(axis=0)
        low, high = EDGE_MARGIN - lower, 1 - EDGE_MARGIN - upper
        if (low > high).any():
            continue
        translation = rng.uniform(low, high)
        if edge:
            axis = rng.integers(2)
            extent = upper[axis] - lower[axis]
            amount = rng.uniform(-EDGE_MARGIN, min(MAX_EDGE_CROP, .35 * extent))
            translation[axis] = -lower[axis] - amount if rng.random() < .5 else 1 - upper[axis] + amount
        uv += translation
        if not rectangular or rectangle_options(uv * SIZE)[1]:
            return matrix, translation, transformed

    # Keep the pinned rectangle mix for fits with no feasible augmented crop.
    matrix = similarity(flip, 0, 1)
    transformed = transform_points(points, flip, matrix)
    if rectangular and not rectangle_options(transformed[:, :2] * SIZE)[1]:
        matrix = similarity(False, 0, 1)
        transformed = points
    return matrix, np.zeros(2), transformed


def augmented_sample(row, rng, augmentation_rng, black_probability):
    points = eft_points(row)
    rectangular = rng.random() >= black_probability and row['rectangle_feasible']
    flip = augmentation_rng.random() < FLIP_PROBABILITY
    edge = augmentation_rng.random() < EDGE_PROBABILITY
    matrix, translation, transformed = sample_composition(row, points, flip, edge, augmentation_rng, rectangular)
    uv = transformed[:, :2] * SIZE
    box, mode = sample_box(uv, rng, rectangular=True) if rectangular else ((0, 0, SIZE, SIZE), 'all_black')
    with Image.open(row['source']) as image:
        clean = transform_image(image.convert('RGB'), row, matrix, translation)
    return clean, transformed, uv, box, mode
