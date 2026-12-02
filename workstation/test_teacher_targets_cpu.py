"""Exercise the archived inputs, teacher selection, T4a raster and 100-step CPU guidance."""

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
from PIL import Image
import torch

from analyze_robust_hybrik import T4A, verify_trace
from analyze_t4 import npz, uv_points
from prepare_robust_hybrik import validate_baseline, validate_robust_prepared
from prepare_t4_targets import PROJECT, read, sha
from prepare_teacher_targets import (b0_median_pose, dposer_body_rows, freeze_case, hypothesis_identity, infer_mode,
                                     load_case, read_hypothesis, validate_teacher_targets)
from engine import Controller
from hybrik_service import render_pose
from run_case import (DEFAULT_ROBUST_GROUPS, PROJECTION_GROUPS, ROBUST_HYBRIK_GROUPS, ROBUST_SPATIAL, SEEDS,
                      T4_GROUPS, TEACHER_TARGET_GROUPS, robust_group_protocol, robust_teacher_identity,
                      stage_robust_targets)
from spatial_update import install
from test_t4_projection_cpu import test_controller


def mock_modes(folder, name, case):
    from prepare_t4_targets import write

    def dposer(image, teacher, task, kind, *, body_rows):
        assert image is case['image'] and teacher['input_geometry'] == case['geometry']
        assert len(body_rows) == (4 if (1, 2) in case['bones'] else 3)
        assert body_rows == dposer_body_rows(case['bones'])
        samples = np.repeat(case['raw'][None], 10, axis=0)
        samples[3, -1, 0] += 20
        return samples, 3, None, None, dict(unobserved_smplx_body_rows=body_rows)

    def humr(image, teacher, task, kind):
        from run_pose_hypotheses import humr_bbox

        assert image is case['image']
        samples = np.repeat(case['raw'][None], 25, axis=0)
        samples[0, -1, 1] += 20
        return samples, 0, None, None, dict(bbox_xyxy=humr_bbox(image.size))

    modes = {}
    for method, infer in (('dposer', dposer), ('humr', humr)):
        expected = hypothesis_identity(name, case, method)
        model = SimpleNamespace(infer=infer, provenance={})
        result = infer_mode(model, case, method, expected['seed'])
        path = folder / (method + '.json')
        write(path, dict(result, **expected))
        modes[method] = read_hypothesis(path, expected)
    return modes


def check_median(case):
    from analyze_teacher_benchmark import circular_median, direction

    raw, finals, bones = (case[key] for key in ('raw', 'finals', 'bones'))
    result = b0_median_pose(raw, finals, bones)
    np.testing.assert_allclose(result, b0_median_pose(raw, finals[::-1], bones), atol=1e-10)
    for a, b in bones:
        expected = circular_median([direction(points, (a, b)) for points in finals])
        np.testing.assert_allclose(direction(result, (a, b)), expected, atol=1e-10)
        np.testing.assert_allclose(np.linalg.norm(result[b] - result[a]), np.linalg.norm(raw[b] - raw[a]))


def check_controller(folder, files, label, anchors, reference, raw):
    group = robust_group_protocol(label, files)
    previews = npz(reference / 'hybrik_steps.npz')
    # T4a's archive stores SMPL UVs, with facial points supplied by the fixed input for the mock.
    points = []
    for uv in previews['uv0']:
        points.append([raw[j] if xy is None else xy for j, xy in enumerate(uv_points(uv))])
    previews['openpose0'] = np.asarray(points)
    test_controller(folder, files, group, anchors, previews, reference)
    assert not (folder / 'direct_input_teacher_hashes.json').exists()
    steps = [read(folder / f'step_{i:03d}.json') for i in range(100)]
    rows = [dict(step=i + 1, fixed_target_sha256=step['fixed_target_sha256']) for i, step in enumerate(steps)]
    decisions = [step['hybrik_consistency'] for step in steps]
    png, teacher = files[group['teacher_source'], 100]
    run = dict(label=label, method='spatial', initial_target_sha256=sha(png), fixed_target_sha256=sha(png),
               active_guidance_steps=group['guided_steps'], direct_attempted_steps=[], direct_skipped_steps=[],
               trusted_fraction=sum(row['trusted'] for row in decisions) / 100,
               consensus_trusted_fraction=sum(row['consensus_trusted'] for row in decisions) / 100,
               **robust_teacher_identity(group, 100))
    study = dict(groups={label: group}, trust_threshold_px=30.)
    readings = dict(enumerate(previews['openpose0'], 1))
    verify_trace(folder, run, png, teacher, study, 100, readings, anchors, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', required=True, type=Path)
    args = parser.parse_args()
    root = args.batch.resolve()
    manifest = read(root / 'cases.json')
    assert manifest['robust_hybrik_groups'] == list(TEACHER_TARGET_GROUPS) and len(manifest['cases']) == 3
    assert DEFAULT_ROBUST_GROUPS == ('F3_tta_start', 'F4_consensus_anchor', 'F34_tta_anchor', 'D0_t4a_direct',
                                     'D2_t4a_gated_direct', 'H3_t4a_moving_nrdf')
    assert set(TEACHER_TARGET_GROUPS).isdisjoint(PROJECTION_GROUPS)
    groups = [ROBUST_HYBRIK_GROUPS[label] for label in TEACHER_TARGET_GROUPS]
    for group in groups:
        assert dict(group, teacher_source='input') == ROBUST_SPATIAL
        assert tuple(group[key] for key in ('method', 'schedule', 'guided_steps')) == T4_GROUPS[T4A][:3]

    torch.set_num_threads(1)
    install(Controller)
    temp = PROJECT.parent / 'agent/tmp'
    temp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='teacher_targets_cpu_', dir=temp) as temporary:
        for index, name in enumerate(manifest['cases']):
            scratch = Path(temporary) / str(index)
            frozen = scratch / 'teacher_targets'
            validate_baseline(root, name)
            targets = validate_robust_prepared(root, name)
            with patch('analyze_dose.load_source', side_effect=AssertionError('Teacher accessed original skeleton')):
                case = load_case(root, name)
                modes = mock_modes(scratch, name, case)
                check_median(case)
                freeze_case(frozen, name, case, modes)
            validate_teacher_targets(scratch, name)
            shutil.copyfile(targets / 'prepare_complete.json', scratch / 'prepare_complete.json')
            staged = scratch / 'inputs'
            staged.mkdir()
            files, _ = stage_robust_targets(scratch, staged, groups)
            points = read(targets / 'seed100/target_input.json')['points_px']
            original = Image.fromarray(np.rint(render_pose(points) * 255).astype(np.uint8))
            with Image.open(targets / 'seed100/target_input.png') as historical:
                np.testing.assert_array_equal(np.asarray(original), np.asarray(historical))
            for source in TEACHER_TARGET_GROUPS.values():
                png = files[source, 100][0]
                same = files[source, 101][0]
                assert png.read_bytes() == same.read_bytes()
                metadata = read(png.with_suffix('.json'))
                painted = scratch / 't4a_same_points.png'
                Image.fromarray(np.rint(render_pose(metadata['points_px']) * 255).astype(np.uint8)).save(painted)
                assert png.read_bytes() == painted.read_bytes()
                for joint, anchor in enumerate(case['anchors']):
                    if anchor is not None:
                        assert metadata['points_px'][joint] == anchor
            reference = root / 'reference_t4a' / name.replace('/', '_') / 'observations' / f'{T4A}_seed{SEEDS[0]}'
            consensus = read(targets / 'consensus_hybrik.json')['visible_points_px']
            anchors = case['anchors'], consensus
            with patch('torch.autograd.graph.save_on_cpu', return_value=nullcontext()):
                for label in TEACHER_TARGET_GROUPS:
                    check_controller(scratch / label, files, label, anchors, reference, case['raw'])
            # Detect changed PNGs before staging or generation.
            png = frozen / 'seed100/target_b0_median.png'
            png.write_bytes(png.read_bytes() + b'bad')
            try:
                validate_teacher_targets(scratch, name)
            except ValueError:
                pass
            else:
                raise AssertionError('Changed target raster passed validation')
    print('ALL PASSED')


if __name__ == '__main__':
    main()
