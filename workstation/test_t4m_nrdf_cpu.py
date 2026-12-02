"""Check frozen NRDF orders, source provenance, and the 100-step CPU controller."""

import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

os.environ['CUDA_VISIBLE_DEVICES'] = ''

import numpy as np
import torch

from analyze_robust_hybrik import B0, H3, T4A, step_rows
from analyze_t4m_nrdf_truth import bone_error, coco_points, crop_affine, final_openpose
from engine import Controller
from geometry import LANDMARKS
from hybrik_service import Service
from model import fixed_rgb_target
from prepare_robust_hybrik import validate_baseline, validate_robust_prepared
from prepare_t4_targets import PROJECT, read, sha
from prepare_t4m_nrdf import freeze_case, geodesic_midpoint, load_nrdf_case, validate_nrdf_targets
from run_case import (DEFAULT_ROBUST_GROUPS, H3M5_GROUP, ROBUST_HYBRIK_GROUPS, SEEDS, T4M_GROUP_SETS, T4M_INPUT_GROUPS,
                      T4M_NRDF_GROUPS, T4M_TARGET_GROUPS, configure_robust_hybrik, robust_group_protocol,
                      stage_robust_targets)
from spatial_update import install
from test_h3m5_cpu import check_window_controller
from test_teacher_targets_cpu import check_controller
from torch_geometry import fk, project, qmat


def check_projection(scratch, case):
    unit, half_turn = np.eye(4)[:2]
    expected = (unit + half_turn) / np.sqrt(2)
    np.testing.assert_allclose(geodesic_midpoint(unit, -half_turn), expected)
    np.testing.assert_allclose(geodesic_midpoint(-half_turn, unit), expected)
    np.testing.assert_allclose(geodesic_midpoint(unit, -unit), unit)
    geometry = case['combined']
    hidden = {child for _, child in case['bones']}
    assert set(case['smpl_joint_indices']) == {smpl for smpl, op in LANDMARKS if op in hidden}
    fixed = sorted(set(range(24)) - set(case['smpl_joint_indices']))
    np.testing.assert_array_equal(geometry['q24'][fixed], np.asarray(case['geometry']['q24'], np.float32)[fixed])
    np.testing.assert_allclose(np.linalg.norm(geometry['q24'], axis=-1), 1., atol=1e-6)
    path = scratch / 'geometry.npz'
    np.savez(path, **geometry)
    service = Service.__new__(Service)
    service.visible_input_only = True
    service.mask_t = torch.from_numpy(case['mask'].copy())[None]
    image = torch.zeros(3, 1024, 1024)
    with patch.object(service, 'fit_target', return_value='projected') as fit:
        assert service.project_archived_pose(path, image) == 'projected'
    fit.assert_called_once()
    geo, maxvals, diagnostics, nrdf, joints3d, openpose, raster = fit.call_args.args
    assert (maxvals, diagnostics, nrdf, joints3d, openpose, raster) == (None, {}, True, False, True, False)
    torch.testing.assert_close(geo['points'], project(fk(geo['rest'], qmat(geo['q24'])),
                                                      geo['root'], geo['focal'], geo['principal']))


def check_median(bones, readings, target):
    for a, b in bones:
        # For two non-antipodal directions the circular median tie rule picks
        # the normalized sum of their unit vectors.
        unit = []
        for pose in readings:
            vector = pose[b] - pose[a]
            unit.append(vector / np.linalg.norm(vector))
        expected = np.sum(unit, axis=0)
        vector = np.asarray(target[b]) - target[a]
        np.testing.assert_allclose(vector / np.linalg.norm(vector), expected / np.linalg.norm(expected), atol=1e-10)


def check_lengths(case, target):
    points = target['teacher_points_px']
    for a, b in case['bones']:
        original = np.linalg.norm(case['raw'][b] - case['raw'][a])
        np.testing.assert_allclose(np.linalg.norm(np.asarray(points[b]) - points[a]), original)


def load_isolated_seed(root, name, seed, isolated):
    """Prepare the real seed-scoped input without the other seed's B0 files."""
    inputs = Path('cases') / name / 'inputs'
    targets = Path('targets') / name
    readings = Path('teacher_readings') / name
    baseline = Path('reference_b0') / name.replace('/', '_')
    final = baseline / 'runs' / f'{B0}_seed{seed}' / 'final_composited.png'
    b0_pair = readings / f'seed{seed}'
    files = (
        inputs / 'available_rgb.png', inputs / 'mask.png',
        targets / 'prepare_complete.json', targets / 'visible_pose_hybrik.json',
        *(targets / f'seed{s}/target_input.json' for s in SEEDS),
        targets / f'seed{seed}/teacher_input.npz',
        readings / 'inventory.json', readings / 'seed100/target_input.json', readings / 'seed100/teacher_input.npz',
        b0_pair / 'target_b0_final.json', b0_pair / 'teacher_b0_final.npz',
        baseline / 'protocol.json', final,
    )
    for relative in files:
        path = isolated / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, path)
    case = load_nrdf_case(isolated, name, seed=seed)
    assert case['provenance']['b0_final_image_sha256'] == {str(seed): sha(root / final)}
    assert len(case['finals']) == 1 and len(case['corrected']) == 2
    indices = np.asarray(case['smpl_joint_indices'])
    with np.load(root / b0_pair / 'teacher_b0_final.npz', allow_pickle=False) as archived:
        np.testing.assert_array_equal(case['corrected'][1], archived['openposetarget'])
        np.testing.assert_array_equal(case['finals'][0], archived['openpose0'])
        expected = geodesic_midpoint(np.asarray(case['geometry']['q24'])[indices], archived['q0'][indices - 1])
    np.testing.assert_allclose(case['combined']['q24'][indices], expected, atol=1e-7)
    with np.load(root / targets / f'seed{seed}/teacher_input.npz', allow_pickle=False) as archived:
        np.testing.assert_array_equal(case['corrected'][0], archived['openposetarget'])
    return case


def check_truth(root, name):
    scale, offset = crop_affine(dict(source_xyxy=[10, 20, 50, 100], canvas_xyxy=[30, 50, 110, 290]))
    keypoints = np.zeros((17, 3))
    keypoints[6], keypoints[5], keypoints[8] = [10, 20, 2], [40, 20, 2], [10, 40, 1]
    truth = coco_points(dict(keypoints=keypoints.ravel()), scale, offset)
    assert truth[2] == (30, 50) and truth[1] == (60, 50) and truth[3] == (30, 110)
    assert bone_error(truth, truth, 2, 3) == 0.
    assert bone_error(truth, truth, 3, 4) is None
    flat = name.replace('/', '_')
    for origin, labels in ((root / 'reference_b0' / flat, (B0,)),
                           (root / 'reference_t4a' / flat, (T4A,)),
                           (root / 'reference_teacher_targets' / name, ('T4m', 'T4r', 'T4h', 'T4d'))):
        results = {r['tag']: r for r in read(origin / 'pose_complete.json')['results']}
        for label in labels:
            for seed in SEEDS:
                points, digest = final_openpose(origin, label, seed, results)
                assert len(points) == 18 and len(digest) == 64


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    root = parser.parse_args().batch.resolve()
    manifest = read(root / 'cases.json')
    labels = manifest['robust_hybrik_groups']
    assert tuple(labels) in T4M_GROUP_SETS and len(manifest['cases']) == 3 and len(SEEDS) == 2
    h3m5 = H3M5_GROUP in labels
    labels = [label for label in labels if label in T4M_TARGET_GROUPS]
    assert set(T4M_TARGET_GROUPS).isdisjoint(DEFAULT_ROBUST_GROUPS)
    groups = [ROBUST_HYBRIK_GROUPS[label] for label in labels]
    for group in groups:
        assert dict(group, teacher_source='b0_median') == ROBUST_HYBRIK_GROUPS['T4m']
    torch.set_num_threads(1)
    install(Controller)
    temp = PROJECT.parent / 'agent/tmp'
    temp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='t4m_nrdf_cpu_', dir=temp) as directory:
        for index, name in enumerate(manifest['cases']):
            validate_baseline(root, name)
            targets = validate_robust_prepared(root, name)
            scratch = Path(directory) / str(index)
            scratch.mkdir()
            with patch('analyze_dose.load_source', side_effect=AssertionError('Teacher accessed source pose')):
                case = load_nrdf_case(root, name)
                cases = {None: case}
                if any(label in T4M_INPUT_GROUPS for label in labels):
                    cases.update({seed: load_isolated_seed(root, name, seed, scratch / f'seed{seed}_only')
                                  for seed in SEEDS})
                projections = {}
                for seed, scoped in cases.items():
                    check_projection(scratch, scoped)
                    projections[seed] = scoped['corrected'][-1], {'mock_cpu_projection': True}
                freeze_case(scratch / 't4m_nrdf', name, cases, projections, labels)
            prepared = validate_nrdf_targets(scratch, name, labels)
            shutil.copyfile(targets / 'prepare_complete.json', scratch / 'prepare_complete.json')
            staged = scratch / 'inputs'
            staged.mkdir()
            files, _ = stage_robust_targets(scratch, staged, groups)
            first_source = T4M_NRDF_GROUPS['T4mn1']
            record = read(files[first_source, 100][0].with_suffix('.json'))
            check_median(case['bones'], case['corrected'], record['points_px'])
            reference = root / 'reference_t4a' / name.replace('/', '_') / 'observations' / f'{T4A}_seed100'
            anchors = case['anchors'], read(targets / 'consensus_hybrik.json')['visible_points_px']
            with patch('torch.autograd.graph.save_on_cpu', return_value=nullcontext()):
                for label in labels:
                    source = T4M_TARGET_GROUPS[label]
                    if label in T4M_NRDF_GROUPS:
                        assert files[source, 100][0].read_bytes() == files[source, 101][0].read_bytes()
                    group = robust_group_protocol(label, files)
                    for seed in SEEDS:
                        scoped = cases[seed] if label in T4M_INPUT_GROUPS else case
                        png = files[source, seed][0]
                        record = read(png.with_suffix('.json'))
                        check_lengths(scoped, record)
                        if label in T4M_INPUT_GROUPS:
                            ctrl = SimpleNamespace(target=torch.zeros(1, 3, 128, 128))
                            assert configure_robust_hybrik(ctrl, group, files, seed, *anchors) == png
                            torch.testing.assert_close(ctrl.target, fixed_rgb_target(png), atol=0, rtol=0)
                            assert set(record['provenance']['b0_final_image_sha256']) == {str(seed)}
                            readings = {'T4mi': [scoped['raw'], *scoped['finals']],
                                        'T4min1': scoped['corrected'],
                                        'T4min2': [projections[seed][0]]}
                            check_median(scoped['bones'], readings[label], record['points_px'])
                    check_controller(scratch / label, files, label, anchors, reference, case['raw'])
            if h3m5 and index == 0:
                check_window_controller(scratch / H3M5_GROUP, case, anchors, reference)
                h3 = root / 'reference_d0_h3' / name.replace('/', '_')
                h3_study = read(h3 / 'protocol.json')['robust_hybrik_study']
                for seed in SEEDS:
                    rows, _ = step_rows(h3, f'{H3}_seed{seed}', targets / f'seed{seed}', name, H3, seed,
                                        manifest['h3_provenance'], anchors, h3_study, archived_h3=True)
                    assert len(rows) == 100
            check_truth(root, name)
            png = prepared / f'seed100/target_{first_source}.png'
            png.write_bytes(png.read_bytes() + b'tampered')
            try:
                validate_nrdf_targets(scratch, name, labels)
            except ValueError:
                pass
            else:
                raise AssertionError('Changed target passed validation')
    print('ALL PASSED')


if __name__ == '__main__':
    main()
