"""Prepare evaluation-only COCO truth, or score completed benchmark outputs."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import math
import random
from statistics import median

import numpy as np
from PIL import Image, ImageDraw

from teacher_benchmark_common import (
    GEOMETRY_VERSION, HYPOTHESIS_COUNTS, LIMB_TYPES, OCCLUSION, PER_LIMB, SEEDS, SIZE,
    digest, hypothesis_failure_path, hypothesis_path, input_dir, load_cases, load_final, load_hypotheses, load_images,
    load_prepared_cases, load_teacher, output_dir, preparation_dir, preparation_record, prepared_path, read_json,
    run_dir, runtime_dir, save_png, write_json,
)
from common import write_csv
from t4_geometry import EDGES

COCO_TO_OP = (0, None, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3)
LIMBS = {'arm': ((2, 3, 4), (5, 6, 7)), 'leg': ((8, 9, 10), (11, 12, 13))}
OLD_ANNOTATIONS = {422536, 430225, 440827, 450790, 477320, 494378}
OLD_IMAGES = {273094, 366207, 79503}
SAMPLE_SEED = 20261125
BINS = ('<15', '15–<30', '30–60', '>60', 'unavailable')
POSES = ('hybrik', 'nrdf', 't4')
AGREEMENT_DEG = 15
MIN_SIDE_FRACTION = .80
CENTER_JITTER_FRACTION = .15
ROOT_CLEARANCE = 8
MAX_OTHER_JOINTS = 2
HEAD_JOINTS = (0, 14, 15, 16, 17)


def coco_to_openpose(keypoints):
    points = np.asarray(keypoints, dtype=float).reshape(17, 3)
    if not np.isfinite(points).all() or not np.all(points[:, 2] == 2):
        raise ValueError('Expected 17 finite, visible COCO joints')
    return np.array([(points[5, :2]+points[6, :2])/2 if i is None else points[i, :2]
                     for i in COCO_TO_OP])


def canvas_crop(bbox, width, height):
    """Square person-centred crop. Shift it into the image wherever possible."""
    x, y, w, h = bbox
    side = math.ceil(1.20 * max(w, h))
    left = round(x + w/2 - side/2)
    top = round(y + h/2 - side/2)
    left = max(min(0, width-side), min(left, max(0, width-side)))
    top = max(min(0, height-side), min(top, max(0, height-side)))
    return left, top, left+side, top+side


def render_canvas(source, crop):
    x0, y0, x1, y1 = crop
    image = np.asarray(source.convert('RGB'))
    h, w = image.shape[:2]
    crop_pixels = image[max(0, y0):y1, max(0, x0):x1]
    padding = ((max(0, -y0), max(0, y1-h)), (max(0, -x0), max(0, x1-w)), (0, 0))
    if any(n for pair in padding for n in pair):
        crop_pixels = np.pad(crop_pixels, padding, mode='edge')
    return Image.fromarray(crop_pixels).resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def inside(point, box):
    x, y = point
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def joint_clearance(point, box):
    x, y = point
    return math.hypot(max(box[0]-x, x-box[2], 0), max(box[1]-y, y-box[3], 0))


def other_occluded_joints(points, chain, box):
    return [i for i, point in enumerate(points) if i not in chain and inside(point, box)]


def square_away_from_root(root, children, center, side):
    # The allowed origins keep the square on the canvas and both children inside.
    lo = np.maximum(0, np.floor(np.max(children, axis=0)).astype(int)-side+1)
    hi = np.minimum(SIZE-side, np.floor(np.min(children, axis=0)).astype(int))
    if np.any(lo > hi):
        return None
    start = np.clip(np.rint(center-side/2).astype(int), lo, hi)

    def bounds(origin):
        x, y = map(int, origin)
        return x, y, x+side, y+side

    initial = bounds(start)
    if joint_clearance(root, initial) >= ROOT_CLEARANCE:
        return initial
    away = start+side/2-root
    if not np.any(away):
        away = np.mean(children, axis=0)-root
    moving = np.abs(away) > 1e-9
    end = np.where(moving, np.where(away > 0, hi, lo), start)
    best = bounds(end)
    if joint_clearance(root, best) < ROOT_CLEARANCE:
        return None
    # Along the clipped ray the root clearance only increases. Find the first
    # pixel placement that clears the root while retaining both child joints.
    lower, upper = 0., float(np.max((end-start)[moving]/away[moving]))
    for _ in range(32):
        step = (lower+upper)/2
        candidate = bounds(np.clip(np.rint(start+step*away), lo, hi))
        if joint_clearance(root, candidate) < ROOT_CLEARANCE:
            lower = step
        else:
            upper, best = step, candidate
    return best


def occlusion_boxes(points, chain, rejected=None, *, image_id=0):
    root, mid, tip = chain
    a, b, c = points[list(chain)]
    upper, lower = np.linalg.norm(b-a), np.linalg.norm(c-b)
    trials = [] if rejected is None else rejected
    if min(upper, lower) < 48:
        trials.append(dict(reason='bone_under_48px'))
        return None
    length = float(upper+lower)
    nominal = int(math.floor(length+.5+1e-9))
    minimum = math.ceil(MIN_SIDE_FRACTION*length-1e-9)
    if nominal > SIZE:
        trials.append(dict(reason='nominal_square_exceeds_canvas', side_px=nominal))
        return None
    rng = random.Random(f'{SAMPLE_SEED}:{image_id}:{root}')
    jitter = np.array([rng.uniform(-CENTER_JITTER_FRACTION, CENTER_JITTER_FRACTION) for _ in range(2)])
    children = np.array([b, c])
    midpoint = (b+c)/2
    for side in range(nominal, minimum-1, -1):
        box = square_away_from_root(a, children, midpoint+jitter*side, side)
        if box is not None:
            break
    else:
        trials.append(dict(reason='cannot_clear_root_and_cover_target_joints', nominal_side_px=nominal,
                           minimum_side_px=minimum))
        return None
    if np.array_equal(np.array(box[:2])+side/2, midpoint):
        trials.append(dict(reason='square_center_coincides_with_limb_midpoint', box=box))
        return None
    head_hits = [i for i in HEAD_JOINTS if inside(points[i], box)]
    if head_hits:
        trials.append(dict(reason='head_joint_in_square', box=box, joints=head_hits))
        return None
    other_hits = other_occluded_joints(points, chain, box)
    if len(other_hits) > MAX_OTHER_JOINTS:
        trials.append(dict(reason='too_many_other_joints_in_square', box=box, joints=other_hits))
        return None
    return {OCCLUSION: box}


def select_cases(coco, per_limb, skips=None):
    def skip(image, reason, **details):
        if skips is not None:
            skips.append(dict(image_id=image['id'], reason=reason, **details))

    persons = defaultdict(list)
    excluded = OLD_IMAGES | {ann['image_id'] for ann in coco['annotations']
                            if ann['id'] in OLD_ANNOTATIONS}
    for ann in coco['annotations']:
        if ann['category_id'] == 1:
            persons[ann['image_id']].append(ann)
    candidates = []
    for image in sorted(coco['images'], key=lambda item: item['id']):
        annotations = persons[image['id']]
        if image['id'] in excluded:
            skip(image, 'prior_experiment_image')
            continue
        if len(annotations) != 1:
            skip(image, 'requires_one_person_annotation', count=len(annotations))
            continue
        ann, = annotations
        if ann['iscrowd'] or ann['num_keypoints'] != 17:
            skip(image, 'requires_one_noncrowd_annotation_with_17_keypoints')
            continue
        x, y, w, h = ann['bbox']
        width, height = image['width'], image['height']
        if max(w, h) < 160 or min(w, h) < 45 or w*h < .12*width*height:
            skip(image, 'person_bbox_below_size_threshold')
            continue
        try:
            pose = coco_to_openpose(ann['keypoints'])
        except ValueError:
            skip(image, 'requires_17_finite_visible_joints')
            continue
        if not all(inside(p, (0, 0, width, height)) for p in pose):
            skip(image, 'joint_outside_image')
            continue
        crop = canvas_crop((x, y, w, h), width, height)
        points = (pose - crop[:2]) * (SIZE/(crop[2]-crop[0]))
        if not all(inside(p, (0, 0, SIZE, SIZE)) for p in points):
            skip(image, 'joint_outside_canvas')
            continue
        options = {limb: [] for limb in LIMBS}
        rejected = []
        for limb, chains in LIMBS.items():
            for chain in chains:
                trials = []
                boxes = occlusion_boxes(points, chain, trials, image_id=image['id'])
                if boxes is not None:
                    options[limb].append((chain, boxes))
                else:
                    rejected.append(dict(limb=limb, openpose_chain=chain, trials=trials))
        if any(options.values()):
            candidates.append((image, ann, crop, points, options))
        else:
            skip(image, 'no_full_mask_preserves_visible_parts', attempts=rejected)

    rng = random.Random(SAMPLE_SEED)
    rng.shuffle(candidates)
    arm_pool = [item for item in candidates if item[4]['arm']]
    leg_pool = [item for item in candidates if item[4]['leg']]
    if min(len(arm_pool), len(leg_pool)) < per_limb or len(candidates) < 2*per_limb:
        raise ValueError(f'Cannot select {per_limb} distinct cases per limb: eligible arms '
                         f'{len(arm_pool)}, legs {len(leg_pool)}, unique images {len(candidates)}')
    shared_slots = len(leg_pool)-per_limb
    arms = []
    for item in arm_pool:
        shared = bool(item[4]['leg'])
        if shared and not shared_slots:
            continue
        arms.append(item)
        shared_slots -= int(shared)
        if len(arms) == per_limb:
            break
    arm_ids = {item[0]['id'] for item in arms}
    legs = [item for item in leg_pool if item[0]['id'] not in arm_ids][:per_limb]
    selected = []
    for limb, pool in (('arm', arms), ('leg', legs)):
        for image, ann, crop, points, options in pool:
            chain, boxes = rng.choice(options[limb])
            selected.append((image, ann, crop, points, limb, chain, boxes))
    selected_ids = {item[0]['id'] for item in selected}
    for image, _, _, _, _ in candidates:
        if image['id'] not in selected_ids:
            skip(image, 'eligible_outside_balanced_quota')
    rng.shuffle(selected)
    return selected


def dataset_file(coco, relative):
    direct = coco / relative
    if direct.exists():
        return direct
    found = sorted(coco.rglob(Path(relative).name))
    if len(found) != 1:
        raise FileNotFoundError(f'Expected one {relative} under {coco}, found {found}')
    return found[0]


def benchmark_manifest(root):
    return preparation_dir(root)/'cases.json'


def write_overview(root, cases, tasks):
    columns, size, label, gap, header = 8, 176, 24, 10, 46
    rows = math.ceil(len(cases)/columns)
    board = Image.new('RGB', (gap+columns*(size+gap), header+rows*(size+label+gap)), '#141c23')
    draw = ImageDraw.Draw(board)
    draw.text((gap, 9), f'Teacher benchmark | {len(cases)} full masks | geometry v{GEOMETRY_VERSION}', fill='white')
    draw.text((gap, 25), 'Amber outlines show the black regions. Percentages show side length / canvas width.',
              fill='#ffca69')
    for index, case in enumerate(cases):
        image, mask = load_images(root, case)
        x = gap + index%columns*(size+gap)
        y = header + index//columns*(size+label+gap)
        board.paste(image.resize((size, size), Image.Resampling.LANCZOS), (x, y+label))
        name = case['id']
        box = mask.getbbox()
        fraction = (box[2]-box[0])/SIZE
        draw.text((x, y+4), f'{name} | {tasks[name]["limb"]} | {fraction:.1%}', fill='white')
        x0, y0, x1, y1 = (point*size/SIZE for point in box)
        draw.rectangle((x+x0, y+label+y0, x+x1-1, y+label+y1-1), outline='#ffca69', width=1)
    save_png(preparation_dir(root)/'overview.png', board)
    write_json(prepared_path(root), preparation_record(root, cases))


def prepare_data(root, annotations, images, per_limb=PER_LIMB):
    runtime_manifest = runtime_dir(root) / 'cases.json'
    provenance = dict(selection_seed=SAMPLE_SEED, annotations_sha256=digest(annotations),
                      per_limb=per_limb, canvas='person-centred square with 20% total margin, Lanczos',
                      min_bbox_long_px=160, min_bbox_short_px=45, min_bbox_fraction=.12,
                      min_bone_canvas_px=48, nominal_side_bone_sum_fraction=1.,
                      min_side_bone_sum_fraction=MIN_SIDE_FRACTION,
                      center_jitter_side_fraction=CENTER_JITTER_FRACTION, root_clearance_px=ROOT_CLEARANCE,
                      max_other_occluded_joints=MAX_OTHER_JOINTS,
                      occlusion=OCCLUSION, geometry_version=GEOMETRY_VERSION)
    manifest = benchmark_manifest(root)
    if runtime_manifest.exists():
        if read_json(manifest)['provenance'] != provenance or not (runtime_dir(root)/'mask_tasks.json').is_file():
            raise ValueError('Saved benchmark cohort differs from requested data')
        count = per_limb*len(LIMB_TYPES)
        if prepared_path(root).is_file():
            load_prepared_cases(root, count)
        else:
            write_overview(root, load_cases(root, count), read_json(runtime_dir(root)/'mask_tasks.json'))
        return

    skips = []
    try:
        selected = select_cases(read_json(annotations), per_limb, skips)
    finally:
        write_json(preparation_dir(root)/'selection_skips.json',
                   dict(counts=dict(Counter(row['reason'] for row in skips)), skipped=skips))
    cases, examples, truth, tasks = [], [], {}, {}
    for i, (image, ann, crop, points, limb, chain, boxes) in enumerate(selected, 1):
        ident = f'case_{i:03d}'
        with Image.open(images / image['file_name']) as source:
            if source.size != (image['width'], image['height']):
                raise ValueError(f'COCO source dimensions differ: {image["file_name"]}')
            original = render_canvas(source, crop)
        box = boxes[OCCLUSION]
        examples.append(dict(id=ident, image_id=image['id'], annotation_id=ann['id'], crop=list(crop),
                             limb=limb, side='right' if chain in (LIMBS['arm'][0], LIMBS['leg'][0]) else 'left',
                             openpose_chain=list(chain), masks=boxes, mask_side_fraction=(box[2]-box[0])/SIZE,
                             other_occluded_openpose_indices=other_occluded_joints(points, chain, box)))
        truth[ident] = points.tolist()
        case_id = f'{ident}_{OCCLUSION}'
        tasks[case_id] = dict(limb=limb, side=examples[-1]['side'])
        folder = input_dir(root, case_id)
        mask = Image.new('L', (SIZE, SIZE))
        mask.paste(255, boxes[OCCLUSION])
        original.paste((0, 0, 0), boxes[OCCLUSION])
        rgb_file, mask_file = folder/'available_rgb.png', folder/'mask.png'
        save_png(rgb_file, original, root/'preparation_staging')
        save_png(mask_file, mask, root/'preparation_staging')
        cases.append(dict(id=case_id, rgb_sha256=digest(rgb_file), mask_sha256=digest(mask_file)))
    write_json(manifest, dict(provenance=provenance, cases=examples))
    write_json(root / 'evaluation_only' / 'truth_openpose18.json', truth)
    # The intervention label names the intentionally masked limb. It carries no coordinates.
    write_json(runtime_dir(root) / 'mask_tasks.json', tasks)
    write_json(runtime_manifest, dict(cases=cases))
    write_overview(root, cases, tasks)
    print(f'PREPARED {len(examples)} instances and {len(cases)} black-masked inputs', flush=True)


def unit(vector):
    length = np.linalg.norm(vector)
    return vector/length if np.isfinite(length) and length > 1e-8 else None


def direction(points, edge):
    if points is None:
        return None
    a, b = edge
    return unit(np.asarray(points[b])-points[a])


def angle(a, b):
    if a is None or b is None:
        return None
    cross = a[0]*b[1]-a[1]*b[0]
    return round(math.degrees(math.atan2(abs(cross), np.dot(a, b))), 10)


def agreement_bin(degrees):
    if degrees is None:
        return BINS[4]
    if degrees < 15:
        return BINS[0]
    if degrees < 30:
        return BINS[1]
    return BINS[2] if degrees <= 60 else BINS[3]


def circular_std(vectors):
    if len(vectors) < 2 or any(v is None for v in vectors):
        return None
    resultant = float(np.linalg.norm(np.mean(vectors, axis=0)))
    if resultant <= 1e-12:
        return None  # R=0 gives infinite circular standard deviation.
    return math.degrees(math.sqrt(-2*math.log(min(resultant, 1.))))


def circular_median(vectors):
    """Minimize summed geodesic angular distances, with a deterministic tie rule."""
    if not len(vectors) or any(v is None for v in vectors):
        return None
    costs = np.array([sum(angle(v, other) for other in vectors) for v in vectors])
    tied = np.isclose(costs, costs.min(), rtol=0, atol=1e-8)
    midpoint = unit(np.mean(np.asarray(vectors)[tied], axis=0))
    if midpoint is not None and sum(angle(midpoint, v) for v in vectors) <= costs.min()+1e-8:
        return midpoint
    return vectors[int(np.argmin(costs))]


def agreeing_choice(input_vector, b0_vectors):
    gap = angle(*b0_vectors)
    return circular_median(b0_vectors) if gap is not None and gap < AGREEMENT_DEG else input_vector


def stats(values):
    valid = [v for v in values if v is not None]
    return dict(n_total=len(values), n_valid=len(valid), n_missing=len(values)-len(valid),
                median_deg=median(valid) if valid else None,
                fraction_gt45=sum(v > 45 for v in valid)/len(valid) if valid else None)


def stats_rows(rows, key_names):
    groups = defaultdict(list)
    for row in rows:
        for limb in (row['limb'], 'all'):
            key = (limb, *(row[name] for name in key_names))
            groups[key].append(row['error_deg'])
    return [dict(zip(('limb', *key_names), key), **stats(values))
            for key, values in sorted(groups.items())]


def dispersion_row(meta, method, pose, vectors, mode, gt):
    dispersion = circular_std(vectors)
    errors = [angle(v, gt) for v in vectors]
    valid = [error for error in errors if error is not None]
    # A completely balanced set is high dispersion, while missing vectors are unscorable.
    balanced = dispersion is None and len(vectors) >= 2 and len(valid) == len(vectors)
    return dict(meta, method=method, pose=pose, n_hypotheses=len(vectors), n_valid=len(valid),
                dispersion_deg=dispersion, zero_resultant=balanced,
                bin=BINS[3] if balanced else agreement_bin(dispersion), mode_error_deg=angle(mode, gt),
                best_error_deg=min(valid) if valid else None,
                median_sample_error_deg=median(valid) if valid else None)


def dispersion_summary(rows):
    groups, bins, correlations = defaultdict(list), [], []
    for row in rows:
        for limb in (row['limb'], 'all'):
            groups[limb, row['method'], row['pose']].append(row)
    for (limb, method, pose), group in sorted(groups.items()):
        meta = dict(limb=limb, method=method, pose=pose)
        for metric in ('mode_error_deg', 'best_error_deg', 'median_sample_error_deg'):
            paired = [(r['dispersion_deg'], r[metric]) for r in group
                      if r['dispersion_deg'] is not None and r[metric] is not None]
            corr = None
            if len(paired) >= 2:
                from scipy.stats import rankdata
                ranks = rankdata(np.asarray(paired), axis=0)
                if np.all(np.ptp(ranks, axis=0) > 0):
                    corr = float(np.corrcoef(ranks, rowvar=False)[0, 1])
            correlations.append(dict(meta, metric=metric, n=len(paired), spearman_rho=corr))
            for label in BINS:
                rows_in_bin = [r for r in group if r['bin'] == label]
                bins.append(dict(meta, metric=metric, bin=label,
                                 n_zero_resultant=sum(r['zero_resultant'] for r in rows_in_bin),
                                 **stats([r[metric] for r in rows_in_bin])))
    return bins, correlations


def seed_agreement(meta, pose, vectors, center, gt):
    gap = angle(*vectors)
    errors = [angle(vector, gt) for vector in vectors]
    valid = [value for value in errors if value is not None]
    return dict(meta, pose=pose, seed_gap_deg=gap, bin=agreement_bin(gap),
                seed100_error_deg=errors[0], seed101_error_deg=errors[1],
                mode_error_deg=angle(center, gt), best_error_deg=min(valid) if valid else None)


def seed_agreement_summary(rows):
    groups = defaultdict(list)
    for row in rows:
        for limb in (row['limb'], 'all'):
            groups[limb, row['pose'], row['bin']].append(row)
    summary = []
    for limb in ('all', *LIMB_TYPES):
        for pose in POSES:
            for label in BINS:
                group = groups[limb, pose, label]
                for metric in ('seed100_error_deg', 'seed101_error_deg', 'mode_error_deg', 'best_error_deg'):
                    summary.append(dict(limb=limb, pose=pose, bin=label, metric=metric,
                                        **stats([row[metric] for row in group])))
    return summary


def teacher_summary(scores, dispersions, agreements):
    groups = defaultdict(list)
    for row in dispersions:
        for limb in (row['limb'], 'all'):
            groups[limb, row['method'], row['pose']].append(row)
    gaps = defaultdict(list)
    for row in agreements:
        if row['seed_gap_deg'] is not None:
            for limb in (row['limb'], 'all'):
                gaps[limb, row['pose']].append(row['seed_gap_deg'])
    summary = stats_rows(scores, ('source', 'pose', 'estimate'))
    for row in summary:
        method = row['source']
        dispersion_pose = 'projected' if method in HYPOTHESIS_COUNTS else row['pose']
        spread = groups[row['limb'], method, dispersion_pose]
        finite = [item['dispersion_deg'] for item in spread if item['dispersion_deg'] is not None]
        seed_gaps = gaps[row['limb'], row['pose']] if method == 'b0_final' else []
        row.update(n_hypotheses=len(SEEDS) if method == 'b0_final' else HYPOTHESIS_COUNTS.get(method, 1),
                   dispersion_pose=dispersion_pose if spread else None,
                   median_dispersion_deg=median(finite) if finite else None,
                   dispersion_n_finite=len(finite),
                   dispersion_n_zero_resultant=sum(item['zero_resultant'] for item in spread),
                   median_seed_gap_deg=median(seed_gaps) if seed_gaps else None,
                   seed_gap_n_valid=len(seed_gaps))
    return summary


def best_pose(poses, edges, truth):
    """Pick one hypothetical pose using mean error over all scored limb bones."""
    ranking = []
    for pose in poses:
        errors = [angle(direction(pose, edge), direction(truth, edge)) for edge in edges]
        ranking.append(sum(errors)/len(errors) if all(error is not None for error in errors) else math.inf)
    index = int(np.argmin(ranking))
    return poses[index] if math.isfinite(ranking[index]) else None


def score_case(meta, edges, truth, records, hypotheses):
    scores, dispersions, agreements, rules = [], [], [], []
    oracle_poses = {method: best_pose(record['hypotheses_px'], edges, truth)
                    for method, record in hypotheses.items()}
    for edge in edges:
        row = dict(meta, parent=edge[0], child=edge[1])
        gt = direction(truth, edge)
        for pose in POSES:
            vectors = {source: direction(record[pose+'_px'], edge) for source, record in records.items()}
            b0 = [vectors[seed] for seed in SEEDS]
            center = circular_median(b0)
            agreement = seed_agreement(row, pose, b0, center, gt)
            agreements.append(agreement)
            scores.extend([
                dict(row, source='b0_final', seed=None, pose=pose, estimate='circular_median_2',
                     error_deg=agreement['mode_error_deg']),
                dict(row, source='b0_final', seed=None, pose=pose, estimate='best_of_2',
                     error_deg=agreement['best_error_deg']),
            ])
            for source, vector in vectors.items():
                seed = None if source == 'input' else source
                scores.append(dict(row, source='input' if seed is None else 'b0_final', seed=seed,
                                   pose=pose, estimate='single', error_deg=angle(vector, gt)))
            if pose == 'nrdf':
                a = vectors['input']
                single_rules = {'always_input': a, 'b0_circular_median_2': center,
                                'b0_if_agree_else_input': agreeing_choice(a, b0)}
                rules.extend(dict(row, seed=None, rule=name, error_deg=angle(v, gt))
                             for name, v in single_rules.items())
                for seed in SEEDS:
                    b = vectors[seed]
                    rules.extend([
                        dict(row, seed=seed, rule='always_b0_final', error_deg=angle(b, gt)),
                        dict(row, seed=seed, rule='mean_input_and_b0',
                             error_deg=angle(unit(a+b) if a is not None and b is not None else None, gt)),
                    ])
        for method in HYPOTHESIS_COUNTS:
            result = hypotheses.get(method)
            vectors = [direction(p, edge) for p in result['hypotheses_px']] if result else []
            mode = vectors[result['mode_index']] if vectors else None
            spread = dispersion_row(row, method, 'projected', vectors, mode, gt)
            dispersions.append(spread)
            scores.extend([
                dict(row, source=method, seed=None, pose='projected', estimate='mode',
                     error_deg=spread['mode_error_deg']),
                dict(row, source=method, seed=None, pose='projected', estimate='best_of_n_per_bone',
                     error_deg=spread['best_error_deg']),
                dict(row, source=method, seed=None, pose='projected', estimate='best_of_n_pose',
                     error_deg=angle(direction(oracle_poses[method], edge), gt) if result else None),
                dict(row, source=method, seed=None, pose='nrdf', estimate='mode',
                     error_deg=angle(direction(result['nrdf_mode_px'], edge), gt) if result else None),
            ])
    return scores, dispersions, agreements, rules


def panel(image, title, box, points=None, edges=(), color='#ffbf58'):
    side, header = 256, 26
    tile = Image.new('RGB', (side, side+header), '#141c23')
    tile.paste(image.resize((side, side), Image.Resampling.LANCZOS), (0, header))
    draw = ImageDraw.Draw(tile)
    draw.text((6, 6), title, fill='#ffffff')
    x0, y0, x1, y1 = (v*side/SIZE for v in box)
    draw.rectangle((x0, y0+header, x1-1, y1+header-1), outline='#ff595e', width=2)
    if points is not None:
        xy = [(x*side/SIZE, y*side/SIZE+header) for x, y in points]
        for a, b in EDGES:
            highlight = (a, b) in edges
            draw.line([xy[a], xy[b]], fill=color if highlight else '#e8e8e8', width=4 if highlight else 2)
        for x, y in xy:
            draw.ellipse((x-2, y-2, x+2, y+2), fill=color)
    return tile


def inspection_row(kind, image, finals, box, edges, truth, teachers, hypotheses):
    tiles = [panel(image, f'{kind.title()} | masked input + COCO', box, truth, edges, '#5eff9e'),
             panel(image, 'Input NRDF teacher', box, teachers['input']['nrdf_px'], edges)]
    for seed, final in zip(SEEDS, finals):
        with Image.open(final) as source:
            tiles.extend([panel(source, f'B0 final | seed {seed}', box),
                          panel(source, f'B0 final NRDF | seed {seed}', box,
                                teachers[seed]['nrdf_px'], edges, '#7edfef')])
    for method in HYPOTHESIS_COUNTS:
        result = hypotheses.get(method)
        if result is None:
            tiles.append(panel(image, f'{method} | missing', box))
            continue
        mode = result['hypotheses_px'][result['mode_index']]
        tiles.append(panel(image, f'{method} | mode', box, mode, edges, '#ffc799'))
        tiles.append(panel(image, f'{method} | mode + NRDF', box, result['nrdf_mode_px'], edges, '#d6adff'))
    columns = 7
    width, height = tiles[0].size
    row = Image.new('RGB', (columns*width, math.ceil(len(tiles)/columns)*height))
    for i, tile in enumerate(tiles):
        row.paste(tile, ((i%columns)*width, (i//columns)*height))
    return row


def exemplars(agreements, instances):
    rows = [r for r in agreements if r['pose'] == 'nrdf'
            and r['mode_error_deg'] is not None and r['seed_gap_deg'] is not None]
    count = min(10, len(instances))
    selection, seen = [], set()
    for label, score, qualifies in (
        ('low_spread_low_error', lambda s, e, b: -s-e, lambda s, e: s < 15 and e <= 45),
        ('low_spread_high_error', lambda s, e, b: e-s, lambda s, e: s < 15 and e > 45),
        ('high_spread_low_error', lambda s, e, b: s-e, lambda s, e: s >= 15 and e <= 45),
        ('high_spread_high_error', lambda s, e, b: s+e, lambda s, e: s >= 15 and e > 45),
        ('large_oracle_improvement', lambda s, e, b: e-b, lambda s, e: True),
    ):
        ranked = []
        for row in rows:
            spread = row['seed_gap_deg']
            error = row['mode_error_deg']
            ranked.append((qualifies(spread, error), score(spread, error, row['best_error_deg']), row))
        ranked.sort(key=lambda item: item[:2], reverse=True)
        chosen = 0
        for qualifies_row, _, row in ranked:
            if row['instance'] in seen:
                continue
            seen.add(row['instance'])
            selection.append(dict(row, example=label, meets_example_definition=qualifies_row))
            chosen += 1
            if chosen == 2 or len(selection) == count:
                break
        if len(selection) == count:
            break
    for ident in instances:
        if len(selection) == count:
            break
        if ident not in seen:
            selection.append(dict(instance=ident, example='undefined_direction', meets_example_definition=False))
    return selection


def analyze(root, *, per_limb=PER_LIMB):
    data = read_json(benchmark_manifest(root))
    cases = load_prepared_cases(root, per_limb*len(LIMB_TYPES))
    source_examples = {entry['id']: entry for entry in data['cases']}
    examples = [source_examples[case['id'].rsplit('_', 1)[0]] for case in cases]
    if Counter(case['limb'] for case in examples) != dict.fromkeys(LIMB_TYPES, per_limb):
        raise ValueError('Wrong arm/leg cohort balance')
    cohort = dict(occlusion=OCCLUSION, cohort_instances=len(cases),
                  cohort_label=f'仅全挡、{len(cases)} 个实例')
    truth = read_json(root / 'evaluation_only' / 'truth_openpose18.json')
    identity = read_json(root / 'protocol.json')['identity']
    hypothesis_status = {}
    for method in HYPOTHESIS_COUNTS:
        path = hypothesis_failure_path(root, method)
        marker = read_json(path) if path.is_file() else None
        hypothesis_status[method] = (dict(status='missing', failure=marker)
                                     if marker and marker['active'] else dict(status='complete'))
    scores, dispersions, agreements, rules = [], [], [], []
    dest = root / 'analysis'

    def write_table(relative, rows):
        table = []
        for row in rows:
            entry = dict(cohort, **row)
            method = row.get('method', row.get('source'))
            if method in hypothesis_status:
                entry['status'] = hypothesis_status[method]['status']
            table.append(entry)
        write_csv(dest/relative, table)

    for case, example in zip(cases, examples):
        ident = example['id']
        case_id = case['id']
        points = np.asarray(truth[ident])
        chain = example['openpose_chain']
        image, mask = load_images(root, case)
        box = tuple(example['masks'][OCCLUSION])
        if mask.getbbox() != box:
            raise ValueError(f'Actual mask differs from cohort manifest: {case_id}')
        other = other_occluded_joints(points, chain, box)
        if (box[2]-box[0] != box[3]-box[1] or not all(inside(points[j], box) for j in chain[1:])
                or joint_clearance(points[chain[0]], box) < ROOT_CLEARANCE
                or any(inside(points[j], box) for j in HEAD_JOINTS)
                or len(other) > MAX_OTHER_JOINTS or other != example['other_occluded_openpose_indices']):
            raise ValueError(f'Unexpected v3 mask geometry or joint coverage: {case_id}')
        edges = list(zip(chain, chain[1:]))
        input_teacher = load_teacher(output_dir(root, case_id) / 'input_teacher.json',
                                     dict(case=case, image_sha256=case['rgb_sha256'], identity=identity,
                                          source='input', seed=None))
        if input_teacher is None:
            raise FileNotFoundError(f'Missing input teacher for {case_id}')
        teachers = {'input': input_teacher}
        hypotheses = {}
        for method, count in HYPOTHESIS_COUNTS.items():
            if hypothesis_status[method]['status'] == 'missing':
                continue
            path = hypothesis_path(root, case_id, method)
            expected = dict(case=case, method=method,
                            input_teacher_sha256=digest(output_dir(root, case_id)/'input_teacher.json'))
            result = load_hypotheses(path, expected, count)
            if result is None:
                raise FileNotFoundError(f'Missing {method} hypotheses: {case_id}')
            hypotheses[method] = result
        finals = []
        for seed in SEEDS:
            final = load_final(root, case, seed, identity)
            if final is None:
                raise FileNotFoundError(f'Missing B0 final for {case_id}, seed {seed}')
            with Image.open(final) as composite:
                visible = np.asarray(mask) == 0
                if (composite.mode != 'RGB' or composite.size != image.size
                        or not np.array_equal(np.asarray(composite)[visible], np.asarray(image)[visible])):
                    raise ValueError(f'B0 final changed visible RGB: {case_id}, seed {seed}')
            teacher = load_teacher(run_dir(root, case_id, seed) / 'b0_final_teacher.json',
                                   dict(case=case, image_sha256=digest(final), identity=identity,
                                        input_teacher_sha256=digest(output_dir(root, case_id) / 'input_teacher.json'),
                                        source='b0_final', seed=seed))
            if teacher is None:
                raise FileNotFoundError(f'Missing B0 final teacher for {case_id}, seed {seed}')
            finals.append(final)
            teachers[seed] = teacher
        meta = dict(instance=ident, case=case_id, limb=example['limb'], side=example['side'],
                    other_occluded_joint_count=len(other))
        s, d, a, r = score_case(meta, edges, points, teachers, hypotheses)
        scores.extend(s)
        dispersions.extend(d)
        agreements.extend(a)
        rules.extend(r)
        row = inspection_row(OCCLUSION, image, finals, box, edges, points, teachers, hypotheses)
        board = Image.new('RGB', (row.width, 30+row.height), '#141c23')
        ImageDraw.Draw(board).text((6, 8), f'{ident} | COCO image {example["image_id"]} | '
                                  f'{example["side"]} {example["limb"]}', fill='white')
        board.paste(row, (0, 30))
        save_png(dest / 'inspection' / f'{ident}.png', board)

    write_table('teacher_bones.csv', scores)
    write_table('teacher_summary.csv', teacher_summary(scores, dispersions, agreements))
    seed_scores = [dict(row, seed=str(row['seed'])) for row in scores if row['seed'] is not None]
    write_table('b0_summary_by_seed.csv', stats_rows(seed_scores, ('seed', 'pose')))
    write_table('b0_agreement_bones.csv', agreements)
    write_table('b0_agreement_summary.csv', seed_agreement_summary(agreements))
    write_table('dispersion_bones.csv', dispersions)
    bins, correlations = dispersion_summary(dispersions)
    write_table('dispersion_summary.csv', bins)
    write_table('dispersion_correlation.csv', correlations)
    write_table('rule_bones.csv', rules)
    write_table('rule_summary.csv', stats_rows(rules, ('rule',)))
    chosen = exemplars(agreements, [example['id'] for example in examples])
    for i, row in enumerate(chosen, 1):
        row['board'] = f'{i:02d}_{row["instance"]}.png'
        with Image.open(dest / 'inspection' / (row['instance']+'.png')) as image:
            board = Image.new('RGB', (image.width, image.height+30), '#141c23')
            board.paste(image, (0, 30))
            label = row['example']
            if 'seed_gap_deg' in row:
                label += (f' | seed gap {row["seed_gap_deg"]:.1f} deg | median-direction error '
                          f'{row["mode_error_deg"]:.1f} deg | best {row["best_error_deg"]:.1f} deg')
            ImageDraw.Draw(board).text((6, 7), label, fill='white')
            save_png(dest / 'examples' / row['board'], board)
    write_table('examples/index.csv', chosen)
    bytes_saved = sum(path.stat().st_size for path in root.rglob('*') if path.is_file())
    completion = dict(cohort, instances=len(examples), input_teachers=len(cases),
                      preparation_sha256=digest(prepared_path(root)),
                      b0_final_images=len(cases)*len(SEEDS), b0_final_teachers=len(cases)*len(SEEDS),
                      inspection_boards=len(examples), example_boards=len(chosen),
                      teacher_bones='One target-limb bone per observation; other masked joints are counted separately',
                      primary_pose='nrdf projected OpenPose18; hybrik is pre-NRDF; t4 is stitched',
                      hypotheses_per_case=HYPOTHESIS_COUNTS, dispersion_bins=list(BINS),
                      hypothesis_status=hypothesis_status,
                      batch_bytes_before_summary=bytes_saved, storage_target_bytes=3_000_000_000,
                      storage_below_target=bytes_saved < 3_000_000_000,
                      dispersion_unit='DPoser-X and HuMR circular standard deviation in degrees per bone',
                      b0_agreement='Angle between seed 100 and 101 teacher directions in degrees per bone',
                      b0_agreement_bins=list(BINS),
                      oracle='Both a per-bone optimum and one best pose by mean limb angle are reported',
                      selection_rule='Use projected NRDF B0 circular median when seed gap <15 degrees')
    write_json(dest / 'summary.json', completion)
    print(f'ANALYZED {len(cases)} input teachers and {len(cases)*len(SEEDS)} B0 finals', flush=True)
    return completion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--prepare-data', action='store_true')
    parser.add_argument('--coco', type=Path, default=Path('~/readout_guidance/data/raw/MSCOCO'))
    args = parser.parse_args()
    if args.prepare_data:
        coco = args.coco.expanduser()
        prepare_data(args.root, dataset_file(coco, 'annotations/person_keypoints_val2017.json'),
                     dataset_file(coco, 'val2017'))
    else:
        analyze(args.root)


if __name__ == '__main__':
    main()
