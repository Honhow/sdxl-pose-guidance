"""Read a clean COCO teacher once and evaluate final images with the same HybrIK crop."""

import argparse
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

from prepare_bone3d_data import CleanHybrIK, label_on_canvas, mask_box, xyxy, PROJECT
from common import digest, read_json, write_json
from hybrik_service import render_pose
from kp25d_oracle import CASES, RECIPES, SEEDS, bone_angles, draw_smpl, hidden_joints, target_points
from t4_geometry import FACE_VERTICES, openpose18


def original_bbox(root, record):
    source = Path(record['source'])
    annotation = source.parents[2] / 'annotations' / f'person_keypoints_{source.parent.name}.json'
    expected = read_json(root / 'clean_case_data.json')['annotations_sha256'][str(annotation)]
    if digest(annotation) != expected:
        raise ValueError(f'Original COCO annotation changed: {annotation}')
    annotation_id = int(record['case'].split('/')[0].removeprefix('ann_'))
    row, = (row for row in read_json(annotation)['annotations'] if row['id'] == annotation_id)
    if row['image_id'] != record['image_id']:
        raise ValueError('Original COCO person and image do not match')
    return xyxy(row['bbox'])


def clean_reader(root, case):
    import torch

    if torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one leased GPU to HybrIK')
    _, total = torch.cuda.mem_get_info()
    torch.cuda.set_per_process_memory_fraction(min(.98, 3 * 1024**3 / total))
    return CleanHybrIK(read_json(root / 'host.json'), read_json(root / 'cases' / case / 'reference.json'))


def clean_with_face(reader, image, bbox):
    from torch_geometry import mquat

    native_outputs = []
    hook = reader.model.register_forward_hook(lambda module, args, output: native_outputs.append(output))
    try:
        label = reader(image, bbox)
    finally:
        hook.remove()
    native, = native_outputs
    with reader.torch.no_grad():
        q = mquat(native.pred_theta_mats.reshape(24, 3, 3))
        body = reader.model.smpl(pose_axis_angle=q.reshape(1, 96), betas=native.pred_shape.reshape(1, 10),
                                 global_orient=None, transl=None, return_verts=True)
        vertices = body.vertices.reshape(-1, 3)[list(FACE_VERTICES)] - body.joints.reshape(24, 3)[:1]
        camera = vertices.cpu().numpy() + np.asarray(label['root'])
    face = camera[:, :2] / camera[:, 2:] * label['focal'] + label['principal']
    return label, face


def prepare(root, case):
    folder = root / 'targets' / case
    metadata = folder / 'teacher.json'
    if metadata.is_file():
        record = read_json(metadata)
        if (digest(folder / 'joints.npz') != record['target_sha256'] or
                digest(folder / 'oracle_pose.png') != record['raster_sha256'] or
                digest(folder / 'oracle_on_original.png') != record['overlay_sha256']):
            raise ValueError('Cached teacher artifacts changed')
        return
    source, = (row for row in read_json(root / 'clean_case_labels.json') if row['case'] == case)
    original = Path(source['source'])
    if digest(original) != source['source_sha256']:
        raise ValueError(f'Original COCO RGB changed: {case}')
    mask_path = root / 'cases' / case / 'inputs/mask.png'
    with Image.open(original) as image, Image.open(mask_path) as hole:
        image, mask = image.convert('RGB'), np.asarray(hole.convert('L')) > 127
    rectangle = mask_box(mask)
    x0, y0, x1, y1 = rectangle
    if rectangle != source['box'] or int(mask.sum()) != (x1-x0)*(y1-y0):
        raise ValueError('Mask differs from the clean COCO registration')
    bbox = original_bbox(root, source)
    reader = clean_reader(root, case)
    label, face = clean_with_face(reader, image, bbox)
    scale, offset = np.asarray(source['scale']), np.asarray(source['offset'])
    canvas = label_on_canvas(label, scale, offset)
    points, joints = target_points(canvas)
    hidden = hidden_joints(points, rectangle)
    if not hidden.any():
        raise ValueError('No oracle joints fall inside the case mask')
    openpose = openpose18(np.asarray(canvas['uv']), face * scale + offset)
    folder.mkdir(parents=True, exist_ok=True)
    raster = folder / 'oracle_pose.png'
    Image.fromarray(np.rint(render_pose(openpose) * 255).astype(np.uint8)).save(raster)
    overlay = folder / 'oracle_on_original.png'
    draw_smpl(ImageDraw.Draw(image), label['uv'], hidden)
    image.save(overlay)
    archive = folder / 'joints.npz'
    np.savez_compressed(archive, kp25d=points, hidden=hidden, joints3d_m=joints,
                        smpl24_px=np.asarray(canvas['uv']), openpose18_px=openpose)
    write_json(metadata, dict(case=case, source='HybrIK raw on unmasked COCO original', source_step=0,
                              source_image=str(original), source_sha256=source['source_sha256'],
                              image_id=source['image_id'], original_size=list(image.size), bbox=bbox.tolist(),
                              scale=scale.tolist(), offset=offset.tolist(), registration=source['registration'],
                              mask_box=rectangle, mask_sha256=digest(mask_path), nrdf=False, direct=False,
                              depth_convention='(z-z_pelvis) * canvas_focal_x / pelvis_camera_z / 1024',
                              label_on_canvas=canvas, asset_sha256=reader.hashes,
                              target_sha256=digest(archive), raster_sha256=digest(raster), overlay_sha256=digest(overlay)))


def evaluate(root, case):
    from kp25d_oracle_batch import references

    output = root / 'outputs/stage1' / case.replace('/', '_')
    folder = root / 'targets' / case
    teacher = read_json(folder / 'teacher.json')
    if digest(folder / 'joints.npz') != teacher['target_sha256']:
        raise ValueError('Oracle changed between generation and evaluation')
    with np.load(folder / 'joints.npz', allow_pickle=False) as archive:
        reference, hidden = archive['joints3d_m'], archive['hidden']
    reader = clean_reader(root, case)
    scale, offset = teacher['scale'], teacher['offset']
    affine = (scale[0], 0, offset[0], 0, scale[1], offset[1])
    groups = references(root, case)
    groups.update({label: (label, output, root.name) for label in RECIPES})
    for label, (original, path, batch) in groups.items():
        for seed in SEEDS:
            final = path / 'runs' / f'{original}_seed{seed}' / 'final_composited.png'
            dest = output / 'final_hybrik' / f'{label}_seed{seed}.json'
            identity = dict(case=case, label=label, seed=seed, source_batch=batch,
                            image_sha256=digest(final), target_sha256=teacher['target_sha256'])
            if dest.is_file() and all(read_json(dest).get(key) == value for key, value in identity.items()):
                continue
            with Image.open(final) as image:
                # Restore the original camera frame with pixels from the final image only.
                restored = image.convert('RGB').transform(tuple(teacher['original_size']), Image.Transform.AFFINE,
                                                         affine, Image.Resampling.BICUBIC)
            label_camera = reader(restored, teacher['bbox'])
            _, joints = target_points(label_camera)
            write_json(dest, dict(identity, joints3d_m=joints.tolist(), **bone_angles(joints, reference, hidden)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('--finals', action='store_true')
    args = parser.parse_args()
    (evaluate if args.finals else prepare)(args.root.resolve(), args.case)
