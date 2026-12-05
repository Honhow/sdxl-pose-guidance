"""Extend the frozen original-image teacher with skeleton and scene depth targets."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from prepare_bone3d_data import label_on_canvas
from common import digest, read_json, write_json
from depth_readout import grid_targets, limb_geometry, rasterize_inverse_depth
from kp25d_oracle import CASES, SIZE, target_points
from prepare_kp25d_oracle import clean_reader
from readout_skel25d import openpose_depth, raster_depth
from t4_geometry import FACE_OPENPOSE, FACE_VERTICES


def prepare(root, case):
    dest = root / 'targets' / case
    oracle = read_json(dest / 'teacher.json')
    config = read_json(root / 'depth_config.json')
    source = Path(oracle['source_image'])
    mask_path = root / 'cases' / case / 'inputs/mask.png'
    if not (digest(source) == oracle['source_sha256'] and digest(mask_path) == oracle['mask_sha256']
            and digest(dest / 'joints.npz') == oracle['target_sha256']):
        raise ValueError(f'Original teacher or inputs changed: {case}')
    limb_spec = read_json(root / 'scene_reference.json')
    identity = dict(oracle_sha256=oracle['target_sha256'], calibration=config, scene_reference=limb_spec)
    metadata = dest / 'depth_teacher.json'
    arrays = dest / 'depth_targets.npz'
    if metadata.is_file():
        saved = read_json(metadata)
        if (saved['identity'] != identity or saved['sha256'] != digest(arrays)
                or saved['preview_sha256'] != digest(dest / 'skeleton_depth.png')):
            raise ValueError(f'Fixed depth target changed: {case}')
        return

    with np.load(dest / 'joints.npz', allow_pickle=False) as archive:
        points, xy, hidden = archive['kp25d'], archive['openpose18_px'], archive['hidden']
    with Image.open(source) as image, Image.open(mask_path) as hole:
        image, mask = image.convert('RGB'), np.asarray(hole.convert('L')) > 127
    reader = clean_reader(root, case)
    native_outputs = []
    hook = reader.model.register_forward_hook(lambda module, args, output: native_outputs.append(output))
    try:
        label = reader(image, oracle['bbox'])
    finally:
        hook.remove()
    native, = native_outputs
    scale, offset = np.asarray(oracle['scale']), np.asarray(oracle['offset'])
    canvas = label_on_canvas(label, scale, offset)
    actual, _ = target_points(canvas)
    np.testing.assert_allclose(actual, points, rtol=0, atol=1e-4)

    from torch_geometry import mquat

    smpl = reader.model.smpl
    root_camera = np.asarray(canvas['root'])
    focal, principal = np.asarray(canvas['focal']), np.asarray(canvas['principal'])
    pose = mquat(native.pred_theta_mats.reshape(24, 3, 3)).reshape(1, 96)
    beta = native.pred_shape.reshape(1, 10)
    _, limb_joints = limb_geometry(limb_spec['masked_bones'][case])
    with reader.torch.no_grad():
        # Reproduce the archived facial projections and the Z1n mesh's shared vertex/joint frame.
        body = smpl(pose_axis_angle=pose, betas=beta, global_orient=None, transl=None, return_verts=True)
        face = (body.vertices.reshape(-1, 3)[list(FACE_VERTICES)] - body.joints.reshape(24, 3)[:1]).cpu().numpy()
        mesh = smpl(pose_axis_angle=pose, betas=beta, global_orient=None,
                    transl=beta.new_zeros((1, 3)), return_verts=True)
        mesh_pelvis = mesh.joints.reshape(24, 3)[:1]
        vertices = (mesh.vertices[0] - mesh_pelvis).cpu().numpy() + root_camera
        mesh_joints = (mesh.joints.reshape(24, 3) - mesh_pelvis).cpu().numpy() + root_camera
        weights = smpl.lbs_weights[:, limb_joints].sum(1).cpu().numpy()
    face_cam = face + root_camera
    face_xy = face_cam[:, :2] / face_cam[:, 2:] * focal + principal
    np.testing.assert_allclose(face_xy, xy[list(FACE_OPENPOSE)], rtol=0, atol=.1)
    mesh_uv = mesh_joints[:, :2] / mesh_joints[:, 2:] * focal + principal
    projection_error = float(np.abs(mesh_uv - np.asarray(canvas['uv'])).max())
    if not np.isfinite(projection_error) or projection_error > .1:
        raise ValueError(f'SMPL scene teacher projection error: {projection_error:.4f} px')
    face_z = face[:, 2] * focal[0] / root_camera[2] / SIZE
    joints_z = openpose_depth(points[:, 2], face_z)
    depth, ink, owners = raster_depth(xy, joints_z, config['scale'], clip_joints=False)
    inverse, limb = rasterize_inverse_depth(vertices, smpl.faces, weights, focal, principal, mask.shape)
    scene = grid_targets(inverse, limb, mask, control_range=limb_spec['control_range'])
    np.savez_compressed(arrays, depth=depth, ink=ink, owners=owners, openpose18_px=xy, openpose_z=joints_z,
                        hidden_smpl=hidden, **scene)
    preview = np.where(ink, (depth + 1.) * 127 + 1., 0.)
    Image.fromarray(np.rint(preview).clip(0, 255).astype(np.uint8)).save(dest / 'skeleton_depth.png')
    write_json(metadata, dict(identity=identity, sha256=digest(arrays),
                              preview_sha256=digest(dest / 'skeleton_depth.png'), fixed_step=0,
                              source='Unmasked original HybrIK, raw SMPL pose and shape',
                              mesh_projection_max_error_px=projection_error,
                              scene_support_pixels=int(scene['support'].sum()), scene_fit_pixels=int(scene['fit'].sum())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('case', choices=CASES)
    args = parser.parse_args()
    prepare(args.batch.resolve(), args.case)
