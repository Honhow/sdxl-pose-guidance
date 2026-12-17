"""Verify and decode the step-zero T4a teacher shared with D0."""

import hashlib
import io
from pathlib import Path

import numpy as np
from PIL import Image

from common import digest, read_json
from geometry import PARENTS, fk, qmat
from kp25d_oracle import SEEDS, SIZE
from plan import TEACHER_ETA, TEACHER_STEPS, VISIBLE_SCALE_PX, VISIBLE_SLACK_PX, VISIBLE_WEIGHT
from seq_depth import DEPTH_CONVENTION, RGB, canvas_depth, relative_depth
from seq_depth_1to1 import RECIPES as DEPTH_RECIPES
from readout_nocontext import RECIPES as NOCONTEXT_RECIPES


DIRECT = 'D0_S25bF_oc'
T4A = 'T4a_oc'
DIRECT_ROTATIONS = tuple(range(21))
T4A_SOURCE = 'readout_pose2d_20261129_063949_ws2'
D0_SOURCE = 'd0_pose2d_20261202_041724_ws2'
NRDF = dict(rule='r0', steps=TEACHER_STEPS, eta=TEACHER_ETA, visible_weight=VISIBLE_WEIGHT,
            visible_scale_px=VISIBLE_SCALE_PX, visible_slack_px=VISIBLE_SLACK_PX)
RGB_ONLY = dict(rgb_head='S25bF', depth_multipliers={})
RECIPES = {'S25bF_rgb_oc': RGB_ONLY, 'F1p_oc': DEPTH_RECIPES['F1p'].protocol(),
           'F2p_oc': DEPTH_RECIPES['F2p'].protocol()}


def protocol(label):
    return dict(RECIPES[label], rgb=NOCONTEXT_RECIPES['S25bF_rgb'].protocol(),
                teacher_source='available_rgb.png', teacher_source_step=0)


def black_input(inputs, expected_sha):
    path = inputs / 'available_rgb.png'
    content = path.read_bytes()
    sha = hashlib.sha256(content).hexdigest()
    if sha != expected_sha:
        raise ValueError(f'Teacher input SHA-256 differs from available_rgb.png provenance: {path}')
    with Image.open(io.BytesIO(content)) as image, Image.open(inputs / 'mask.png') as mask:
        rgb, mask = image.convert('RGB'), mask.convert('L')
    hole = np.asarray(mask) > 127
    if rgb.size != (SIZE, SIZE) or mask.size != rgb.size or not hole.any() or np.any(np.asarray(rgb)[hole]):
        raise ValueError(f'Expected the 1024px black-box input: {path}')
    return rgb, mask


def load_teacher(directory, inputs):
    """Derive all targets from the same cached HybrIK + NRDF fit."""
    manifest = read_json(directory / 'prepare_complete.json')
    for relative, expected in manifest['sha256'].items():
        if digest(directory / relative) != expected:
            raise ValueError(f'Archived T4a teacher changed: {directory / relative}')
    fits = []
    for seed in SEEDS:
        folder = directory / f'seed{seed}'
        meta = read_json(folder / 'target_input.json')
        info = meta['teacher']
        if (meta['source'] != 'input' or Path(meta['source_image']).name != 'available_rgb.png'
                or meta['seed'] != seed or info['full_source_rgb_used'] or info['source_skeleton_used']
                or not info['teacher_requested'] or info['fixed_visible_shape']
                or info['teacher_iterations'] > TEACHER_STEPS
                or digest(folder / 'target_input.png') != meta['raster_sha256']
                or meta['raster_sha256'] != manifest['t4a_target_sha256'][str(seed)]):
            raise ValueError(f'Expected an archived T4a black-input NRDF fit: {folder}')
        fits.append(meta)
    if (fits[0]['source_sha256'], fits[0]['raster_sha256'], fits[0]['points_px'],
            manifest['sha256']['seed100/teacher_input.npz']) != (
            fits[1]['source_sha256'], fits[1]['raster_sha256'], fits[1]['points_px'],
            manifest['sha256']['seed101/teacher_input.npz']):
        raise ValueError('The step-zero teacher differs between seeds')
    meta = fits[0]
    rgb, mask = black_input(inputs, meta['source_sha256'])
    with np.load(directory / 'seed100/teacher_input.npz', allow_pickle=False) as arrays:
        fixed = teacher_geometry(arrays, np.asarray(mask) > 127)
    fixed.update(input_sha256=meta['source_sha256'], raster_sha256=meta['raster_sha256'],
                 npz_sha256=manifest['sha256']['seed100/teacher_input.npz'], source_step=0,
                 depth_convention=DEPTH_CONVENTION, nrdf=NRDF, openpose18_px=meta['points_px'],
                 t4a_source=T4A_SOURCE, direct_source=D0_SOURCE, fit=meta['teacher'])
    return fixed, rgb, mask


def teacher_geometry(arrays, mask):
    from engine import frozen_rotation_joints

    q = arrays['q24'].copy()
    q[1:22] = arrays['qtarget']
    joints = fk(arrays['rest'], qmat(q)) + arrays['root']
    uv = arrays['uvtarget']
    depth = canvas_depth(joints, arrays['focal'][0])
    # Freeze bone membership from the input reading. NRDF may move a child across the mask edge.
    uv0 = arrays['uv0']
    xy = np.rint(uv0).astype(int)
    on_canvas = ((xy >= 0) & (xy < SIZE)).all(axis=1)
    hidden = np.zeros(len(xy), dtype=bool)
    hidden[on_canvas] = mask[xy[on_canvas, 1], xy[on_canvas, 0]]
    hidden[0] = False
    children = np.flatnonzero(hidden)
    rotations = frozen_rotation_joints(uv0, mask, fallback=False)
    if not len(children) or not rotations:
        raise ValueError('No hidden bones in the black-input HybrIK teacher')
    return dict(points=np.column_stack((uv / SIZE, depth)).tolist(), hidden=hidden.tolist(),
                hidden_children=children.tolist(), parents=PARENTS[children].tolist(),
                relative_depth=relative_depth(depth, children).tolist(), joints3d_m=joints.tolist(),
                uv0=uv0.tolist(), uv_target=uv.tolist(), moving_free_rotations=rotations,
                qtarget_sha256=hashlib.sha256(arrays['qtarget'].tobytes()).hexdigest())
