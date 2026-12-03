"""Fit the KN targets in the HybrIK environment using masked inputs and B0 readings."""

import argparse
import os
from pathlib import Path

import numpy as np
from PIL import Image

from common import digest, read_json, write_json
from kp25d_oracle import CASES, SEEDS


def fit_case(root, case):
    import torch
    import hybrik_service
    from geometry import PARENTS
    from kn_teacher import CHECK_STEPS, READ_STEPS, assemble, fit, from_kp_coordinates, points_in_mask
    from worker_progress import start, idle

    output = root / 'outputs/stage1' / case.replace('/', '_')
    inputs = output / 'package/inputs'
    target = root / 'targets' / case
    os.environ['POSEGUIDANCE_HOST_CONFIG'] = str(root / 'host.json')
    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU to HybrIK')
    with Image.open(inputs / 'available_rgb.png') as image, Image.open(inputs / 'mask.png') as hole:
        rgb = np.asarray(image.convert('RGB'))
        mask = np.asarray(hole.convert('L')) > 127
    if rgb.shape != (1024, 1024, 3) or mask.shape != rgb.shape[:2] or np.any(rgb[mask]):
        raise ValueError('KN requires the black-masked inpainting input')
    hybrik_service.PACKAGE = output / 'package'
    start(output)
    service = hybrik_service.Service(output)
    with torch.no_grad():
        image = torch.from_numpy(rgb.copy().transpose(2, 0, 1)).cuda().float() / 255
        geometry, _, diagnostics = service.read_geometry(image, None)
        q24 = geometry['q24']
        _, uv0, xyz0, kp0 = assemble(geometry, q24[1:22])
    hidden = points_in_mask(uv0.cpu().numpy(), mask)
    if not hidden.any():
        raise ValueError('No black-input HybrIK joint lies in the mask')
    # The rotation regularizer uses hidden child joints. Legacy D0 tracking uses all 21.
    hidden_rotations = sorted({int(parent) - 1 for parent in PARENTS[1:][hidden[1:]] if 1 <= parent <= 21})
    hidden_tensor = torch.as_tensor(hidden, device=q24.device)
    nrdf_hash = digest(service.asset['nrdf_checkpoint'])
    input_hashes = {name: digest(inputs / name) for name in ('available_rgb.png', 'mask.png', 'visible_pose.json')}
    for seed in SEEDS:
        folder = target / f'seed{seed}'
        source = read_json(folder / 'b0_readings.json')
        steps = {row['step']: row for row in source['readings']}
        if (source['input_sha256'] != input_hashes['available_rgb.png'] or source['seed'] != seed
                or source['mask_sha256'] != input_hashes['mask.png']
                or sorted(steps) != sorted(set(READ_STEPS) | set(CHECK_STEPS))
                or source['native_epsilon_exact_checks'] != 10):
            raise ValueError('Unexpected unguided reading provenance')
        readings = np.asarray([steps[s]['kp25d'] for s in READ_STEPS], np.float32)
        certainty = np.asarray([steps[s]['confidence'] for s in READ_STEPS], np.float32)
        if (readings.shape != (5, 24, 3) or certainty.shape != (5, 24)
                or not np.isfinite(readings).all() or not np.isfinite(certainty).all()
                or np.any((certainty < 0) | (certainty > 1))):
            raise ValueError('Invalid kp25d readings')
        identity = dict(case=case, seed=seed, input_sha256=input_hashes,
                        readings_sha256=digest(folder / 'b0_readings.json'), nrdf_checkpoint_sha256=nrdf_hash,
                        mask_sha256=input_hashes['mask.png'])
        metadata = folder / 'teacher.json'
        if metadata.is_file():
            saved = read_json(metadata)
            if (any(saved[key] != value for key, value in identity.items())
                    or digest(folder / 'joints.npz') != saved['target_sha256']
                    or digest(folder / 'kn_pose.png') != saved['raster_sha256']):
                raise ValueError('Cached KN target changed')
            continue
        fitted, report = fit(geometry, q24.new_tensor(readings.mean(0)), q24.new_tensor(certainty.mean(0)),
                             hidden_tensor, hidden_rotations, service.nrdf)
        with torch.no_grad():
            full = fitted['fitted_q24']
            body = service.model.smpl(pose_axis_angle=full.reshape(1, 96), betas=geometry['beta'][None],
                                      global_orient=None, transl=None, return_verts=True)
            native = body.joints.reshape(24, 3)
            fk_error = float((native - native[:1] + geometry['root'] - fitted['joints3d_m']).abs().max())
            if fk_error > 5e-5:
                raise RuntimeError('Native SMPL and KN FK projections differ')
            points = service.openpose_points(geometry, fitted['smpl24_px'], body)
        arrays = {key: value.detach().cpu().numpy() for key, value in geometry.items()}
        arrays.update({key: value.detach().cpu().numpy() for key, value in fitted.items()})
        arrays.update(q0=q24[1:22].cpu().numpy(), uvtarget=arrays['smpl24_px'],
                      hidden=hidden, confidence=certainty.mean(0), openpose18_px=points,
                      input_joints3d_m=xyz0.cpu().numpy(), input_kp25d=kp0.cpu().numpy(),
                      known_smpl_indices=np.flatnonzero(~hidden), known_anchors_px=arrays['uv0'][~hidden])
        arrays['stitched_joints3d_m'] = from_kp_coordinates(
            arrays['stitched_kp25d'], arrays['root'], arrays['focal'], arrays['principal'])
        # Preserve the measured visible 3D joints exactly in the evaluation splice.
        arrays['stitched_joints3d_m'][~hidden] = arrays['input_joints3d_m'][~hidden]
        archive, raster = folder / 'joints.npz', folder / 'kn_pose.png'
        np.savez_compressed(archive, **arrays)
        Image.fromarray(np.rint(hybrik_service.render_pose(points) * 255).astype(np.uint8)).save(raster)
        write_json(metadata, dict(identity, source='black-input HybrIK + unguided kp25d + NRDF', source_step=0,
                                  source_step_definition='black-input read and freeze before guided generation',
                                  original_rgb_used=False, orig_teacher_used=False,
                                  read_steps=READ_STEPS, check_steps=CHECK_STEPS, hidden_joints=np.flatnonzero(hidden).tolist(),
                                  hidden_rotations=hidden_rotations, confidence='1 - entropy / log(grid area)',
                                  mean_joint_confidence=arrays['confidence'].tolist(), fit=report,
                                  raw_before=report['before']['nrdf'], raw_after=report['after']['nrdf'],
                                  native_target_fk_max_abs_m=fk_error, hybrik=diagnostics,
                                  depth_convention='(z-z_pelvis) * canvas_focal_x / pelvis_camera_z / 1024',
                                  target_sha256=digest(archive), raster_sha256=digest(raster)))
    idle()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    args = parser.parse_args()
    fit_case(args.root.resolve(), args.case)
