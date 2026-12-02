"""Evaluate fixed targets and final OpenPose against COCO annotations."""

from pathlib import Path
from statistics import mean

import numpy as np
from PIL import Image

from analyze_dose import vector_angle, write_csv
from analyze_robust_hybrik import B0, H3, T4A
from prepare_t4_targets import read, sha, write
from run_case import H3M5_GROUP, SEEDS, T4M_TARGET_GROUPS, TEACHER_TARGET_GROUPS
from t4_geometry import pixels

DEFAULT_ANNOTATIONS = Path('~/readout_guidance/data/raw/MSCOCO/annotations/person_keypoints_train2017.json').expanduser()
# COCO-17 indices in OpenPose-18 order. The neck is the shoulder midpoint.
COCO_FOR_OPENPOSE = (0, None, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3)


def crop_affine(crop):
    """Map a crop in COCO pixels to its resized rectangle on the case canvas."""
    source, canvas = (np.asarray(crop[key], dtype=float) for key in ('source_xyxy', 'canvas_xyxy'))
    if any(box.shape != (4,) or not np.isfinite(box).all() or np.any(box[2:] <= box[:2])
           for box in (source, canvas)):
        raise ValueError('Expected two nondegenerate crop rectangles in xyxy order')
    scale = (canvas[2:] - canvas[:2]) / (source[2:] - source[:2])
    return scale, canvas[:2] - scale * source[:2]


def recover_crop(source_path, inputs):
    """Recover the legacy case's scale and translation from pixels outside its hole."""
    import cv2

    source = cv2.imread(str(source_path), cv2.IMREAD_GRAYSCALE)
    canvas = cv2.imread(str(inputs / 'available_rgb.png'), cv2.IMREAD_GRAYSCALE)
    hole = cv2.imread(str(inputs / 'mask.png'), cv2.IMREAD_GRAYSCALE)
    if source is None or canvas is None or hole is None or canvas.shape != (1024, 1024) or hole.shape != canvas.shape:
        raise ValueError(f'Cannot recover the case crop from {source_path} and {inputs}')
    visible = cv2.erode(np.uint8((hole < 128) & (canvas > 0)) * 255, np.ones((11, 11), np.uint8))
    sift = cv2.SIFT_create()
    left, ldesc = sift.detectAndCompute(source, None)
    right, rdesc = sift.detectAndCompute(canvas, visible)
    if ldesc is None or rdesc is None or len(rdesc) < 2:
        raise ValueError('Too few image features for crop recovery: ' + str(inputs))
    pairs = cv2.BFMatcher().knnMatch(ldesc, rdesc, k=2)
    strong = [a for a, b in pairs if a.distance < .72 * b.distance]
    if len(strong) < 10:
        raise ValueError('Too few visible COCO-to-canvas matches: ' + str(inputs))
    xy = np.asarray([left[m.queryIdx].pt for m in strong])
    uv = np.asarray([right[m.trainIdx].pt for m in strong])
    affine, inlier = cv2.estimateAffine2D(xy, uv, ransacReprojThreshold=3.)
    if affine is None or inlier is None or np.count_nonzero(inlier) < 10:
        raise ValueError('Could not verify case crop: ' + str(inputs))
    good = inlier.ravel().astype(bool)
    if np.any(np.ptp(uv[good], axis=0) < 70):
        raise ValueError('Visible matches do not constrain both crop axes: ' + str(inputs))
    fits = [np.polyfit(xy[good, axis], uv[good, axis], 1) for axis in (0, 1)]
    scale, offset = np.asarray(fits).T
    errors = np.linalg.norm(xy[good] * scale + offset - uv[good], axis=1)
    residual = float(np.sqrt(np.mean(errors ** 2)))
    if np.any(scale <= 0) or residual > 2.5:
        raise ValueError(f'Crop is inconsistent with axis-aligned resize ({residual:.2f}px): {inputs}')
    return scale, offset, dict(method='visible_rgb_crop_registration', image=str(source_path),
                               inliers=int(good.sum()), rms_px=residual)


def coco_points(annotation, scale, offset):
    annotated = np.asarray(annotation['keypoints'], dtype=float).reshape(17, 3)
    mapped = [tuple(xy * scale + offset) if visibility > 0 else None for *xy, visibility in annotated]
    points = [mapped[k] if k is not None else None for k in COCO_FOR_OPENPOSE]
    if points[2] is not None and points[5] is not None:
        points[1] = tuple((np.asarray(points[2]) + points[5]) / 2)
    return points


def final_openpose(origin, label, seed, results, *, optional=False):
    tag = f'{label}_seed{seed}'
    record = results.get(tag)
    path = origin / 'runs' / tag / 'complete.json'
    if optional and (record is None or not path.is_file()):
        return [None] * 18, None
    final = record['final']
    expected = read(path)['final_sha256']
    if final['step'] != 100 or final['composite_sha256'] != expected:
        raise ValueError('OpenPose is not tied to the final composite: ' + str(path))
    image = path.with_name('final_composited.png')
    if image.is_file() and sha(image) != expected:
        raise ValueError('Final composite differs from its OpenPose record: ' + str(image))
    points = pixels(final['selected_body_keypoints'])
    if len(points) != 18:
        raise ValueError('Expected OpenPose18: ' + str(path))
    return points, expected


def bone_error(points, truth, parent, child):
    if any(point is None for point in (points[parent], points[child], truth[parent], truth[child])):
        return None
    return vector_angle(np.asarray(points[child]) - points[parent], np.asarray(truth[child]) - truth[parent])


def summarize(rows, labels):
    result = []
    for label in labels:
        group = dict(label=label)
        for kind in ('target', 'final_openpose'):
            members = [row for row in rows if row['label'] == label and row['kind'] == kind]
            valid = [row['mean_deg'] for row in members if row['mean_deg'] is not None]
            group.update({f'{kind}_mean_deg': mean(valid) if valid else None,
                          f'{kind}_n': len(valid),
                          f'{kind}_matched_bones': sum(row['matched'] for row in members),
                          f'{kind}_wanted_bones': sum(row['wanted'] for row in members)})
        result.append(group)
    return result


def analyze_coco(root, out, annotations, crops_path=None):
    manifest = read(root / 'cases.json')
    fresh_labels = manifest['robust_hybrik_groups']
    h3m5 = H3M5_GROUP in fresh_labels
    labels = (B0, T4A, 'T4m', *([H3] if h3m5 else []), *fresh_labels, 'T4r', 'T4h', 'T4d')
    dataset = read(annotations)
    ids = {int(name.split('/')[0][4:]) for name in manifest['cases']}
    selected = {ann['id']: ann for ann in dataset['annotations'] if ann['id'] in ids}
    image_ids = {ann['image_id'] for ann in selected.values()}
    images = {image['id']: image for image in dataset['images'] if image['id'] in image_ids}
    del dataset
    if set(selected) != ids:
        raise ValueError(f'Missing COCO annotation IDs: {sorted(ids - selected.keys())}')
    crops = read(crops_path) if crops_path else {}
    mapping, per_bone, scores = {}, [], []
    for name in manifest['cases']:
        flat = name.replace('/', '_')
        annotation = selected[int(name.split('/')[0][4:])]
        image = images[annotation['image_id']]
        inputs = root / 'cases' / name / 'inputs'
        sidecar = inputs.parent / 'coco_crop.json'
        crop = crops.get(name)
        if crop is None and sidecar.is_file():
            crop = read(sidecar)
        if crop is not None:
            if crop['image_id'] != image['id'] or crop['input_sha256'] != sha(inputs / 'available_rgb.png'):
                raise ValueError('COCO crop provenance mismatch: ' + name)
            scale, offset = crop_affine(crop)
            details = dict(method='case_crop_metadata', crop=crop)
        else:
            source_candidates = [annotations.parent.parent / 'train2017' / image['file_name'],
                                 annotations.parent.parent / 'images/train2017' / image['file_name']]
            source = next((path for path in source_candidates if path.is_file()), None)
            if source is None:
                raise FileNotFoundError(f'No case crop metadata or COCO RGB for {name}: {source_candidates}')
            with Image.open(source) as rgb:
                if rgb.size != (image['width'], image['height']):
                    raise ValueError('COCO RGB dimensions disagree with annotations: ' + str(source))
            scale, offset, details = recover_crop(source, inputs)
        truth = coco_points(annotation, scale, offset)
        mapping[name] = dict(details, annotation_id=annotation['id'], image_id=image['id'],
                             scale_xy=scale.tolist(), offset_xy=offset.tolist(), openpose18_px=truth)
        targets = root / 'targets' / name
        archived = root / 'reference_teacher_targets' / name
        fresh = root / 'outputs/stage1' / flat
        origins = {B0: root / 'reference_b0' / flat, T4A: root / 'reference_t4a' / flat,
                   **dict.fromkeys(TEACHER_TARGET_GROUPS, archived), **dict.fromkeys(fresh_labels, fresh)}
        if h3m5:
            origins[H3] = root / 'reference_d0_h3' / flat
        result_cache = {}
        for origin in set(origins.values()):
            path = origin / 'pose_complete.json'
            result_cache[origin] = {r['tag']: r for r in read(path)['results']} if path.is_file() else {}
        for seed in SEEDS:
            input_target = read(targets / f'seed{seed}/target_input.json')
            bones = input_target['masked_bones']
            for label in labels:
                origin = origins[label]
                target = None
                target_step = 0
                if label == T4A:
                    target = input_target
                elif label in T4M_TARGET_GROUPS:
                    source = T4M_TARGET_GROUPS[label]
                    target = read(targets / 't4m_nrdf' / f'seed{seed}/target_{source}.json')
                elif label == H3M5_GROUP:
                    folder = origin / 'observations' / f'{label}_seed{seed}'
                    update = read(folder / 'moving_spatial_target_hashes.json')[-1]
                    target_step = update['step']
                    if (target_step != 50 or update['source_steps'] != list(range(46, 51)) or
                            sha(folder / 'guidance_target/step_049.png') != update['sha256']):
                        raise ValueError(f'Invalid step-50 H3m5 target: {name}/{seed}')
                    target = dict(points_px=update['points_px'], masked_bones=bones)
                elif label in TEACHER_TARGET_GROUPS:
                    source = TEACHER_TARGET_GROUPS[label]
                    target = read(archived / 'targets' / f'seed{seed}/target_{source}.json')
                if target and target['masked_bones'] != bones:
                    raise ValueError(f'Masked bones differ for COCO evaluation: {name}/{label}/{seed}')
                final, digest = final_openpose(origin, label, seed, result_cache[origin],
                                              optional=label in ('T4r', 'T4h', 'T4d'))
                for kind, pose in (('target', target['points_px'] if target else None), ('final_openpose', final)):
                    if pose is None:  # Original SDXL has no guidance target.
                        continue
                    base = dict(case=name, annotation_id=annotation['id'], label=label, seed=seed, kind=kind,
                                final_image_sha256=digest if kind == 'final_openpose' else None)
                    if h3m5:
                        base['target_step'] = target_step if kind == 'target' else None
                    errors = []
                    for parent, child in bones:
                        error = bone_error(pose, truth, parent, child)
                        per_bone.append(dict(base, parent_openpose=parent, child_openpose=child, error_deg=error))
                        if error is not None:
                            errors.append(error)
                    scores.append(dict(base, mean_deg=mean(errors) if errors else None,
                                       matched=len(errors), wanted=len(bones)))
    write(out / 'coco_case_mapping.json', mapping)
    write_csv(out / 'coco_bone_angles.csv', per_bone)
    write_csv(out / 'coco_trajectory_angles.csv', scores)
    write_csv(out / 'coco_group_angles.csv', summarize(scores, labels))
    write_csv(out / 'coco_group_angles_without_tennis.csv',
              summarize([row for row in scores if row['annotation_id'] != 430225], labels))
