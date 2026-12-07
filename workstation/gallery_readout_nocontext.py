"""Render the archived COCO EFT protocol as a nine-head readout gallery."""

import argparse
from collections import Counter
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from uuid import uuid4


STEPS = (5, 25, 45)
SWAP_STEP = 25
SELECTION_SEED = 20261207
AREA_BINS = ('0%-10%', '10%-20%', '20%-30%', '30%-40%')
TILE = 256
HEADER = 48
EVAL_MIN_FREE_MIB = 22528
HEAD_GROUPS = (
    ('Reference', (('official', ('RGB',)),)),
    ('Black box', (('P2b', ('RGB',)), ('S25a', ('Depth',)), ('S25b', ('RGB', 'Depth')))),
    ('All black F', (('P2f', ('RGB',)), ('S25aF', ('Depth',)), ('S25bF', ('RGB', 'Depth')))),
    ('SDXL base B', (('S25aB', ('Depth',)), ('S25bB', ('RGB', 'Depth')))),
)
HEADS = {head: channels for _, heads in HEAD_GROUPS for head, channels in heads}


def select_people(indices_by_area, matched, seed=SELECTION_SEED):
    rng = random.Random(seed)
    people = []
    for area in AREA_BINS:
        candidates = sorted(indices_by_area[area])
        paired = [index for index in candidates if index in matched]
        if len(candidates) < 4 or len(paired) < 2:
            raise ValueError(f'{area} needs four people and two archived matches')
        reserved = rng.sample(paired, 2)
        chosen = reserved + rng.sample([index for index in candidates if index not in reserved], 2)
        people.extend(sorted(chosen))
    return people


def row_specs(has_donor):
    for mode in ('all_black', 'rectangular'):
        for step in STEPS:
            yield mode, step, False
            if has_donor and mode == 'rectangular' and step == SWAP_STEP:
                yield mode, step, True


def row_filename(index, mode, step, swapped):
    variant = 'swap' if swapped else 'original'
    return f'person_{index:04d}__{mode}__step_{step:03d}__{variant}.png'


def columns(swapped):
    result = [('Recipient', 'source', 'Clean image'), ('Recipient', 'truth_rgb', 'Truth RGB'),
              ('Recipient', 'truth_depth', 'Truth depth')]
    result.extend((group, f'{head}_{channel.lower()}', f'{head} {channel}')
                  for group, heads in HEAD_GROUPS for head, channels in heads for channel in channels)
    if swapped:
        result.extend((('Donor', 'donor_source', 'Clean image'), ('Donor', 'donor_rgb', 'Truth RGB'),
                       ('Donor', 'donor_depth', 'Truth depth')))
    return result


def compose_row(images, swapped):
    from PIL import Image, ImageDraw

    layout = columns(swapped)
    sheet = Image.new('RGB', (TILE * len(layout), TILE + HEADER), '#141821')
    draw = ImageDraw.Draw(sheet)
    for col, (group, key, label) in enumerate(layout):
        x = col * TILE
        if col == 0 or layout[col - 1][0] != group:
            draw.text((x + 10, 5), group, fill='#a4cbee')
            draw.line((x, 0, x, HEADER - 1), fill='#546277')
        draw.text((x + 10, 25), label, fill='white')
        sheet.paste(images[key].resize((TILE, TILE), Image.Resampling.BILINEAR), (x, HEADER))
    return sheet


def resolve_weights(root, pose, skel):
    from common import digest, read_json

    official = Path(read_json(root / 'host.json')['paths']['spatial_head'])
    candidates = {'official': [official, root / 'checkpoints/official_pose.pt']}
    expected = {'official': read_json(root / 'input_sources.json')['official_sha256'],
                'P2f': read_json(root / 'checkpoint_sources.json')['P2f']['sha256']}
    p2b_receipt = skel / 'checkpoint_sources.json'
    if p2b_receipt.is_file():
        expected['P2b'] = read_json(p2b_receipt)['P2b']['sha256']
    else:
        expected['P2b'] = read_json(pose / 'P2b/complete.json')['checkpoint_sha256']
    for head in HEADS:
        if head == 'official':
            continue
        if head in ('P2b', 'P2f', 'S25a', 'S25b'):
            source, prior = (pose, 'prior_pose2d') if head.startswith('P2') else (skel, 'prior_skel25d')
            candidates[head] = [root / f'checkpoints/{head}.pt', root / prior / f'{head}/best.pt',
                                root / prior / f'{head}.pt', source / head / 'best.pt',
                                skel / f'checkpoints/{head}.pt']
            if head.startswith('S25'):
                expected[head] = read_json(source / head / 'complete.json')['checkpoint_sha256']
        else:
            candidates[head] = [root / head / 'best.pt']
            expected[head] = read_json(root / head / 'complete.json')['checkpoint_sha256']
            hashes = read_json(root / head / 'official_head_hashes.json')
            if not hashes['unchanged'] or {hashes['before'], hashes['after']} != {expected['official']}:
                raise ValueError(f'Official weight provenance changed during {head} training')

    weights = {}
    for head, paths in candidates.items():
        path = next((candidate for candidate in paths if candidate.is_file()), None)
        if path is None:
            raise FileNotFoundError(f'{head} checkpoint missing. Checked: {", ".join(map(str, paths))}')
        checksum = digest(path)
        if checksum != expected[head]:
            raise ValueError(f'{head} weight hash differs from its archived receipt: {path}')
        weights[head] = dict(path=str(path), sha256=checksum)
    return weights


def load_heads(weights, pipe, calibration, training_hashes):
    from evaluate_readout_nocontext import load_head, load_skel
    from readout_pose2d import verify_checkpoint
    from readout_skel25d import load_head as load_prior_skel

    official = Path(weights['official']['path'])
    model, hooks, spec = load_head(official, pipe)
    models = {'official': model}
    try:
        if not spec['use_emb']:
            raise ValueError('Expected the time-conditioned official RGB head')
        for name in HEADS:
            if name == 'official':
                continue
            path = Path(weights[name]['path'])
            if name in ('P2b', 'P2f'):
                saved = verify_checkpoint(path, official, pipe.unet, name)
                if saved['config']['training_sha256'] != training_hashes:
                    raise ValueError(f'{name} used different training labels')
                models[name], _, _ = load_head(path, pipe, shared_hooks=hooks)
            else:
                loader = load_prior_skel if name in ('S25a', 'S25b') else load_skel
                models[name] = loader(path, name, pipe, hooks, official, calibration)
    except Exception:
        hooks.close()
        raise
    return models, hooks


def protocol(root):
    import evaluate_readout_nocontext as ev

    source, manifest = ev.checked_source(root, (*ev.TRAIN_FILES, 'test.json'))
    data, train, val = ev.load_dataset(source)
    test, swap_ids = ev.load_coco_test(source, data, train, val)
    ev.load_depth_labels(root, 'test', test)
    masks = ev.test_masks(test)
    pairs = ev.match_swaps(test, swap_ids, masks)
    by_area = {area: [] for area in AREA_BINS}
    distribution = Counter({'all_black/100%': len(test)})
    for index, rectangle in enumerate(masks):
        if rectangle is not None:
            area = ev.area_bin(ev.box_area(rectangle[0]))
            distribution[f'rectangular/{area}'] += 1
            by_area[area].append(index)
    ev.check_priors(root, manifest['sha256']['test.json'], distribution, pairs)
    selected = select_people(by_area, {index for index, (donor, _, _) in pairs.items() if donor is not None})
    return test, masks, pairs, selected, manifest


def person_record(index, test, masks, pairs):
    import evaluate_readout_nocontext as ev

    row = test[index]
    box = tuple(map(int, masks[index][0]))
    donor, _, pair = pairs.get(index, (None, None, None))
    return dict(test_index=index, sample_id=row['sample_id'], image_id=row['image_id'],
                seed=ev.SEED + 20000 + index, rectangular_box=box, all_black_box=ev.FULL_BOX,
                area_fraction=ev.box_area(box), area_bin=ev.area_bin(ev.box_area(box)), pair=pair,
                donor_test_index=donor, donor_sample_id=test[donor]['sample_id'] if donor is not None else None)


def image_rgb(tensor):
    from PIL import Image

    rgb = (tensor[0].movedim(0, -1) + .5).clamp(0, 1).mul(255).round().byte()
    return Image.fromarray(rgb.cpu().numpy())


def image_depth(values):
    import numpy as np
    from PIL import Image

    # One fixed signed palette for truth and every head. Zero is black.
    strength = np.sqrt(np.abs(values).clip(0, 1))[..., None]
    color = np.where(values[..., None] < 0, [48, 177, 255], [255, 164, 64])
    return Image.fromarray(np.rint(strength * color).astype('uint8'))


def marked_image(clean, box):
    from PIL import ImageDraw

    image = clean.resize((TILE, TILE))
    left, top, right, bottom = box
    x, y = image.width / clean.width, image.height / clean.height
    ImageDraw.Draw(image).rectangle((math.floor(left * x), math.floor(top * y),
                                    math.ceil(right * x) - 1, math.ceil(bottom * y) - 1),
                                   outline='#f7d249', width=2)
    return image


def rgb_angles(points, truth, box, common):
    import numpy as np
    from evaluate_readout_nocontext import BODY_LINKS, on_canvas, under_box

    a, b = BODY_LINKS.T
    support = on_canvas(truth)[a] & under_box(truth, box)[b]
    if common is not None:
        support &= common
    found, wanted = points[b] - points[a], truth[b] - truth[a]
    norms = np.linalg.norm(found, axis=-1) * np.linalg.norm(wanted, axis=-1)
    valid = support & np.isfinite(norms) & (norms > 1e-12)
    cosine = (found[valid] * wanted[valid]).sum(axis=-1) / norms[valid]
    return np.degrees(np.arccos(cosine.clip(-1, 1))), int(support.sum())


def score_cell(channel, prediction, references, box, scale, common):
    import numpy as np
    import evaluate_readout_nocontext as ev
    from readout_pose2d import sparse_weights
    from readout_skel25d import bone_errors, sample_depth

    scores = {}
    rgb = channel == 'RGB'
    decoded = ev.decode(prediction) if rgb else None
    for name, (person, target, raster) in references.items():
        truth = person['pose2d']
        if rgb:
            mse = float(ev.sparse_loss(prediction, target))
            angles, eligible = rgb_angles(decoded, truth, box, common)
        else:
            depth_target, ink, _ = raster
            error = np.square(prediction - depth_target)
            foreground = int(ink.sum())
            weights = sparse_weights(foreground, ink.size - foreground)
            mse = float(error[ink].sum() * weights[0] + error[~ink].sum() * weights[1])
            z = sample_depth(prediction, truth, ink) / scale
            angles, eligible = bone_errors(truth, z, person['openpose_depth'], box, common)
        scores[name] = dict(sparse_mse=mse, hidden_bone_deg=float(angles.mean()) if angles.size else None,
                            hidden_bones_measured=int(angles.size), hidden_bones_eligible=eligible)
    return scores


def render_person(out, person, test, pairs, extractor, models, scale):
    import evaluate_readout_nocontext as ev
    from common import digest

    index, seed = person['test_index'], person['seed']
    row, box = test[index], person['rectangular_box']
    clean = ev.clean_canvas(row)
    z, noise, black_mask, black_condition = extractor.latents(clean, ev.pixel_mask(ev.FULL_BOX), seed)
    hole = ev.pixel_mask(box)
    _, _, mask, condition = extractor.latents(clean, hole, seed)
    inputs = {'all_black': (ev.FULL_BOX, black_mask, black_condition), 'rectangular': (box, mask, condition)}

    def reference(item):
        truth = item['pose2d']
        return (item, ev.target_tensor(truth).to(extractor.device),
                ev.raster_depth(truth, item['openpose_depth'], scale))

    recipient = reference(row)
    truth_tiles = dict(truth_rgb=image_rgb(recipient[1]), truth_depth=image_depth(recipient[2][0]))
    source_tiles = {mode: marked_image(clean, inp[0]) for mode, inp in inputs.items()}
    donor_index = person['donor_test_index']
    if donor_index is not None:
        other = test[donor_index]
        donor_clean = ev.clean_canvas(other)
        donor_z, _, _, _ = extractor.latents(donor_clean, hole, seed + 100000)
        donor = reference(other)
        donor_tiles = dict(donor_source=marked_image(donor_clean, box), donor_rgb=image_rgb(donor[1]),
                           donor_depth=image_depth(donor[2][0]))
        _, support, _ = pairs[index]
        a, b = ev.BODY_LINKS.T
        common = support[b] & ev.on_canvas(row['pose2d'])[a] & ev.on_canvas(other['pose2d'])[a]

    rows = []
    for mode, step, swapped in row_specs(donor_index is not None):
        active_box, active_mask, active_condition = inputs[mode]
        latent = extractor.noisy(z, noise, step)
        images = dict(truth_tiles, source=source_tiles[mode])
        references = {'recipient': recipient}
        control = donor_index is not None and mode == 'rectangular' and step == SWAP_STEP and not swapped
        if swapped:
            latent = ev.swap_latents(latent, extractor.noisy(donor_z, noise, step), active_mask)
            references['donor'] = donor
            images.update(donor_tiles)
        features = extractor.features(latent, step, active_mask, active_condition)
        metrics = {}
        control_metrics = {}
        for head, channels in HEADS.items():
            maps = models[head](*features)
            for channel in channels:
                key = f'{head}_{channel.lower()}'
                prediction = maps[:, :3] if channel == 'RGB' else maps[0, -1].cpu().numpy()
                metrics[key] = score_cell(channel, prediction, references, active_box, scale,
                                          common if swapped else None)
                if control:
                    control_metrics[key] = score_cell(channel, prediction, dict(recipient=recipient, donor=donor),
                                                      active_box, scale, common)
                images[key] = image_rgb(prediction) if channel == 'RGB' else image_depth(prediction)
        del features
        path = out / row_filename(index, mode, step, swapped)
        compose_row(images, swapped).save(path)
        record = dict(file=path.name, sha256=digest(path), test_index=index, sample_id=person['sample_id'],
                      input=mode, box=active_box, step=step, swapped=swapped, seed=seed,
                      donor_sample_id=person['donor_sample_id'] if swapped or control else None, metrics=metrics)
        if control:
            record['unswapped_control_metrics'] = control_metrics
        rows.append(record)
    return rows


def verify_sparse_mse(extractor, models, test, person, rows):
    """Rebuild each original input and score exactly as the evaluation scripts do."""
    import evaluate_readout_nocontext as ev

    index = person['test_index']
    row = test[index]
    clean, truth = ev.clean_canvas(row), row['pose2d']
    target = ev.target_tensor(truth).to(extractor.device)
    seed = ev.SEED + 20000 + index
    z, noise, black_mask, black_condition = extractor.latents(clean, ev.pixel_mask(ev.FULL_BOX), seed)
    box = person['rectangular_box']
    _, _, mask, condition = extractor.latents(clean, ev.pixel_mask(box), seed)
    saved = {(row['input'], row['step']): row for row in rows if not row['swapped']}
    checked, max_abs_error = 0, 0.
    for mode, active_mask, active_condition in (('all_black', black_mask, black_condition),
                                                ('rectangular', mask, condition)):
        for step in STEPS:
            features = extractor.features(extractor.noisy(z, noise, step), step, active_mask, active_condition)
            for head, channels in HEADS.items():
                if 'RGB' not in channels:
                    continue
                actual = float(ev.sparse_loss(models[head](*features)[:, :3], target))
                expected = saved[mode, step]['metrics'][f'{head}_rgb']['recipient']['sparse_mse']
                if not math.isclose(actual, expected, rel_tol=1e-5, abs_tol=1e-7):
                    raise RuntimeError(f'Sparse MSE mismatch for {index}, {mode}, {step}, {head}: {expected} vs {actual}')
                max_abs_error = max(max_abs_error, abs(actual - expected))
                checked += 1
            del features
    return dict(sample_id=person['sample_id'], test_index=index, checked_rgb_scores=checked,
                max_absolute_difference=max_abs_error)


def evaluate(root, minimum_free):
    import evaluate_readout_nocontext as ev
    from common import digest

    if ev.torch.cuda.device_count() != 1:
        raise RuntimeError('Expose exactly one CUDA device')
    out = root / 'gallery'
    weights = resolve_weights(root, root.parent / ev.POSE2D_BATCH, root.parent / ev.SKEL_BATCH)
    test, masks, pairs, selected, manifest = protocol(root)
    people = [person_record(index, test, masks, pairs) for index in selected]
    calibration = ev.read_json(root / 'depth_config.json')
    free, total = ev.cap_memory()
    if free < minimum_free * 1024 ** 2:
        raise RuntimeError(f'GPU free memory fell below {minimum_free} MiB before model load')
    pipe, _ = ev.load_pipeline(root)
    training = {name: manifest['sha256'][name] for name in ev.TRAIN_FILES}
    models, hooks = load_heads(weights, pipe, calibration, training)
    images = out / f'rows_{uuid4().hex}'
    images.mkdir()
    rows, verification = [], []
    try:
        with ev.torch.no_grad():
            extractor = ev.KP25DV2Extractor(pipe, hooks)
            for number, person in enumerate(people, 1):
                person_rows = render_person(images, person, test, pairs, extractor, models, calibration['scale'])
                rows.extend(person_rows)
                if number in (1, len(people)):
                    verification.append(verify_sparse_mse(extractor, models, test, person, person_rows))
                ev.check_training_memory(out / 'memory.json', free, total, number, persist=number == len(people))
                print(f'GALLERY {number}/{len(people)} {person["sample_id"]}', flush=True)
    finally:
        hooks.close()
    ev.write_json(out / 'people.json', dict(selection_seed=SELECTION_SEED, test_sha256=manifest['sha256']['test.json'],
                                           canvas_size=ev.FULL_BOX[2], people=people))
    ev.write_json(out / 'index.json', dict(
        batch=root.name, people_sha256=digest(out / 'people.json'), weights=weights, steps=STEPS,
        image_directory=images.name, tile_size=TILE, header_height=HEADER, columns=columns(False),
        swap_columns=columns(True), sparse_mse_verification=verification,
        metric_definitions=dict(rgb_sparse_mse='Archived per-person RGB sparse MSE',
                                depth_sparse_mse='Encoded depth MSE weighted equally by truth ink and background',
                                rgb_hidden_bone_deg='2D, decoded RGB XY against truth XY',
                                depth_hidden_bone_deg='3D, truth XY and predicted Z, as in the archived evaluation',
                                swap_angles='Shared hidden distal joints and proximal joints on both canvases',
                                depth_display='Fixed signed scale, blue negative, amber positive, zero black'),
        rows=rows))


def launch(root, minimum_free):
    """Wait for one GPU by free memory, including cards with other user-owned jobs."""
    from nocontext_batch import POSE2D_BATCH, SKEL_BATCH

    resolve_weights(root, root.parent / POSE2D_BATCH, root.parent / SKEL_BATCH)
    while True:
        result = subprocess.run(['nvidia-smi', '--query-gpu=uuid,memory.free',
                                 '--format=csv,noheader,nounits'], check=True, capture_output=True,
                                text=True, timeout=20)
        devices = [(int(free), uuid.strip()) for uuid, free in (line.split(',') for line in result.stdout.splitlines())]
        if not devices:
            raise RuntimeError('nvidia-smi reported no GPUs')
        free, uuid = max(devices)
        if free >= minimum_free:
            print(f'GALLERY GPU {uuid}, {free} MiB free', flush=True)
            env = dict(os.environ, CUDA_DEVICE_ORDER='PCI_BUS_ID', CUDA_VISIBLE_DEVICES=uuid)
            subprocess.run([sys.executable, '-u', '-B', __file__, str(root), '--min-free', str(minimum_free)],
                           env=env, check=True)
            return
        print(f'GALLERY waiting for {minimum_free} MiB free, maximum available is {free} MiB', flush=True)
        time.sleep(60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--min-free', type=int, default=EVAL_MIN_FREE_MIB)
    parser.add_argument('--wait-for-gpu', action='store_true')
    args = parser.parse_args()
    if args.min_free < EVAL_MIN_FREE_MIB:
        parser.error(f'--min-free must be at least {EVAL_MIN_FREE_MIB} MiB')
    root = args.batch.resolve(strict=True)
    out = root / 'gallery'
    if not out.is_dir() or out.resolve() != out or (out / 'index.json').exists():
        raise RuntimeError(f'Expected an unpublished gallery directory inside {root}')
    sys.path[:0] = [str(root), str(root / 'project'), str(root / 'project/runtime')]
    if args.wait_for_gpu:
        launch(root, args.min_free)
    else:
        evaluate(root, args.min_free)


if __name__ == '__main__':
    main()
