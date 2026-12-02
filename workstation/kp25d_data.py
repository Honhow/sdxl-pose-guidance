"""Use the original Bone3D EFT splits and recover joint depth in canvas units."""

import argparse
from pathlib import Path
import sys

import numpy as np

from prepare_bone3d_data import CASES, COCO_TEST_COUNT, PARENTS, PROJECT, SIZE, SWAP_COUNT, box_area, check_split

sys.path.insert(0, str(PROJECT))
from common import digest, read_json, write_json
from train_readout_bone3d import load_dataset, load_label_rows

CASE_INPUTS = ('reference.json', 'inputs/available_rgb.png', 'inputs/mask.png')
PRIOR_CSV = 'bone3d_coco_test_angles.csv'
TRAIN_FILES = ('data.json', 'train.json', 'validation.json', f'cases/{CASES[0]}/reference.json')
SOURCE_FILES = ('data.json', 'train.json', 'validation.json', 'test.json', 'case_labels.json') + tuple(
    f'cases/{case}/{name}' for case in CASES[:3] for name in CASE_INPUTS)


def eft_points(row):
    """Recover only z from the saved bone lengths/directions and use the original projected xy."""
    label = row['label']
    offset_z = np.asarray(label['directions'])[:, 2] * np.asarray(label['lengths'])
    z = np.zeros(24)
    for child, parent in enumerate(PARENTS[1:], 1):
        z[child] = z[parent] + offset_z[child - 1]
    left, _, right, _ = row['source_bbox']
    pixels_per_unit = label['camera'][0] * (right - left) / 2 * row['scale'][0]
    return np.column_stack((label['uv'], z * pixels_per_unit)) / SIZE


def hidden_joints(uv, box):
    if box_area(box) == 1:
        return np.ones(24, dtype=bool)
    uv = np.asarray(uv)
    return ((uv >= box[:2]) & (uv < box[2:])).all(axis=-1)


def checked_source(batch, names, *, source_override=None, prior_csv=None):
    manifest = read_json(batch / 'source.json')
    source = Path(manifest['source_batch']) if source_override is None else source_override
    expected = manifest['sha256']
    for name in names:
        if digest(source / name) != expected[name]:
            raise ValueError(f'Bone3D archive does not match the pinned download: {name}')
    if prior_csv is not None and digest(prior_csv) != manifest['comparison_csv_sha256']:
        raise ValueError('Bone3D comparison CSV does not match the pinned download')
    return source, manifest


def load_coco_test(source, data, train, val):
    test = load_label_rows(source, data, 'test')
    check_split(train, val, test)
    swap_recipients = set(data['coco_test_swap_recipients'])
    if (len(test) != COCO_TEST_COUNT or len(swap_recipients) != SWAP_COUNT
            or not swap_recipients <= {row['sample_id'] for row in test}
            or data['coco_test_image_ids'] != sorted({row['image_id'] for row in test})):
        raise ValueError('Invalid COCO EFT test or swap sample manifest')
    return test, swap_recipients


def verify(batch, source_override=None, prior_csv=None):
    source, manifest = checked_source(batch, SOURCE_FILES, source_override=source_override,
                                      prior_csv=prior_csv if prior_csv is not None else batch / PRIOR_CSV)
    data, train, val = load_dataset(source)
    test, swap_recipients = load_coco_test(source, data, train, val)
    cases = read_json(source / 'case_labels.json')
    if [row['case'] for row in cases] != list(CASES[:3]):
        raise ValueError('Unexpected Bone3D case labels')
    write_json(batch / 'data_reuse.json', {
        'source_batch': str(source), 'sha256': manifest['sha256'],
        'comparison_csv_sha256': manifest['comparison_csv_sha256'],
        'counts': dict(train=len(train), validation=len(val), test=len(test),
                       swap_recipients=len(swap_recipients), cases=len(cases)),
        'split_overlap_check': 'passed',
    })


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--source', type=Path, help='Use a local copy for verification')
    parser.add_argument('--prior-csv', type=Path)
    args = parser.parse_args()
    verify(args.batch.resolve(), args.source, args.prior_csv)
