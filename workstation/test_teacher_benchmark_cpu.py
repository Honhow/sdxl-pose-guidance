"""CPU geometry, data isolation and end-to-end analysis checks for the benchmark."""

import argparse
from collections import Counter
from contextlib import contextmanager
import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import DEFAULT, Mock, call, patch

import numpy as np
from PIL import Image

from analyze_teacher_benchmark import (
    BINS, COCO_TO_OP, HEAD_JOINTS, LIMBS, agreement_bin, agreeing_choice, analyze, angle,
    benchmark_manifest, canvas_crop, circular_median, circular_std, coco_to_openpose, direction,
    inside, joint_clearance, occlusion_boxes, other_occluded_joints, prepare_data, seed_agreement,
    select_cases, square_away_from_root, stats,
)
from run_pose_hypotheses import humr_bbox, masked_body_rows, smpl_to_smplx_body, smplx_to_smpl_body
from run_teacher_benchmark import final_expected, input_expected, teacher_path
import run_pose_hypotheses as pose_hypotheses
import run_teacher_benchmark as benchmark
from teacher_benchmark_common import (
    HYPOTHESIS_COUNTS, PROTOCOL, SEEDS, digest, hypothesis_failure_path, hypothesis_path, input_dir, load_cases,
    load_final, load_images, load_prepared_cases, output_dir, preparation_dir, preparation_record,
    prepared_path, read_json, run_dir, runtime_dir, save_png, write_json,
)

POSE = np.array([
    (320, 100), (320, 165), (270, 165), (207, 210), (145, 255), (370, 165),
    (430, 210), (492, 252), (280, 305), (250, 395), (226, 500), (360, 305),
    (386, 395), (414, 505), (310, 95), (330, 95), (295, 100), (345, 100),
], dtype=float)
CROP = (120, 75, 410, 475)


def expect_error(fn, substring):
    try:
        fn()
    except (ValueError, FileNotFoundError) as error:
        assert substring in str(error), repr(error)
    else:
        raise AssertionError(f'Expected an error containing {substring}')


def test_mapping_and_geometry():
    keypoints = np.stack((np.arange(17), np.arange(17)+30, np.full(17, 2)), axis=1)
    expected = [0, 5.5, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3]
    got = coco_to_openpose(keypoints.ravel())
    np.testing.assert_array_equal(got, np.column_stack((expected, np.array(expected)+30)))
    keypoints[0, 2] = 1
    expect_error(lambda: coco_to_openpose(keypoints), '17 finite, visible')
    crop = canvas_crop(CROP, 640, 640)
    assert crop[2]-crop[0] == crop[3]-crop[1] == 570

    chain = LIMBS['arm'][0]
    points = np.tile([40., 40.], (18, 1))
    points[list(chain)] = [(310, 512), (480, 512), (550, 512)]
    box = occlusion_boxes(points, chain, image_id=17)['full']
    assert occlusion_boxes(points, chain, image_id=17) == {'full': box}
    assert occlusion_boxes(points, chain, image_id=18) != {'full': box}
    center = (np.array(box[:2])+box[2:])/2
    midpoint = (points[chain[1]]+points[chain[2]])/2
    assert 0 < np.max(np.abs(center-midpoint)) <= .15*240+.5
    for theta in (0., np.pi/4, np.pi/2, np.pi):
        rotation = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
        rotated = points.copy()
        rotated[list(chain)] = (points[list(chain)]-512) @ rotation.T + 512
        x0, y0, x1, y1 = rotated_box = occlusion_boxes(rotated, chain, image_id=17)['full']
        assert x1-x0 == y1-y0 == 240
        assert joint_clearance(rotated[chain[0]], rotated_box) >= 8
        assert all(inside(rotated[j], rotated_box) for j in chain[1:])
        assert not any(inside(rotated[j], rotated_box) for j in HEAD_JOINTS)

    shifted = square_away_from_root(np.array([300., 400.]), np.array([[330., 400.], [430., 400.]]),
                                    np.array([362., 400.]), 130)
    assert shifted == (308, 335, 438, 465)
    boundary = points.copy()
    boundary[list(chain)] = [(800, 512), (900, 512), (1020, 512)]
    shrunk = occlusion_boxes(boundary, chain, image_id=17)['full']
    assert shrunk[2]-shrunk[0] == shrunk[3]-shrunk[1] == 216
    assert shrunk[2] == 1024 and joint_clearance(boundary[chain[0]], shrunk) == 8

    obstructed = points.copy()
    obstructed[0] = center
    rejected = []
    assert occlusion_boxes(obstructed, chain, rejected, image_id=17) is None
    assert rejected[0]['reason'] == 'head_joint_in_square'
    obstructed[0] = points[0]
    obstructed[[5, 6]] = center
    assert occlusion_boxes(obstructed, chain, image_id=17)['full'] == box
    assert other_occluded_joints(obstructed, chain, box) == [5, 6]
    obstructed[7] = center
    rejected.clear()
    assert occlusion_boxes(obstructed, chain, rejected, image_id=17) is None
    assert rejected[0]['reason'] == 'too_many_other_joints_in_square'
    folded = points.copy()
    folded[chain[2]] = folded[chain[0]]
    rejected.clear()
    assert occlusion_boxes(folded, chain, rejected, image_id=17) is None
    assert rejected[0]['reason'] == 'cannot_clear_root_and_cover_target_joints'


def test_angles():
    x = np.array([1., 0.])
    y = np.array([0., 1.])
    assert angle(x, x) == 0 and angle(x, y) == 90 and angle(x, -x) == 180
    assert angle(x, x+y) == 45 and angle(x, None) is None
    assert direction([[2, 2], [2, 2]], (0, 1)) is None
    assert [agreement_bin(value) for value in (0, 15, 30, 60, 61, None)] == [
        BINS[0], BINS[1], BINS[2], BINS[2], BINS[3], BINS[4]]
    assert circular_std([x]*4) == 0
    assert circular_std([x, y, -x, -y]) is None
    assert circular_std([x, None, x, x]) is None
    degrees = np.deg2rad([179, -179, 178, -178])
    wrapped = list(np.column_stack((np.cos(degrees), np.sin(degrees))))
    assert abs(circular_std(wrapped)-1.5812) < .001
    assert angle(circular_median(wrapped), -x) < 1e-8
    np.testing.assert_allclose(agreeing_choice(y, wrapped[:2]), -x, atol=1e-8)
    np.testing.assert_array_equal(agreeing_choice(y, [x, -x]), y)
    check = seed_agreement({}, 'nrdf', [x, y], circular_median([x, y]), x)
    assert (check['seed_gap_deg'], check['bin'], check['seed100_error_deg'],
            check['seed101_error_deg']) == (90, '>60', 0, 90)
    assert stats([45, 46, None]) == dict(n_total=3, n_valid=2, n_missing=1,
                                        median_deg=45.5, fraction_gt45=.5)


def test_hypothesis_inputs():
    original = np.arange(24*4).reshape(24, 4)
    body = smpl_to_smplx_body(original)
    np.testing.assert_array_equal(body, original[1:22])
    changed = body+100
    restored = smplx_to_smpl_body(np.stack([body, changed]), original)
    np.testing.assert_array_equal(restored[0], original)
    np.testing.assert_array_equal(restored[1, 1:22], changed)
    np.testing.assert_array_equal(restored[1, [0, 22, 23]], original[[0, 22, 23]])
    assert masked_body_rows(dict(side='right', limb='arm'), 'full') == [16, 18, 20]
    assert masked_body_rows(dict(side='right', limb='arm'), 'half') == [18, 20]
    assert masked_body_rows(dict(side='left', limb='leg'), 'full') == [0, 3, 6, 9]
    assert masked_body_rows(dict(side='left', limb='leg'), 'half') == [3, 6, 9]
    expect_error(lambda: masked_body_rows(dict(side='left', limb='leg', bbox=[1, 2, 3, 4]), 'half'),
                 'coordinate-free')
    assert humr_bbox((1024, 1024)) == [0, 0, 1024, 1024]
    expect_error(lambda: humr_bbox((671, 274)), 'canvas dimensions')


def test_full_workload(root):
    cases, tasks = [], {}
    for i in range(1, 41):
        name = f'case_{i:03d}_full'
        cases.append(dict(id=name, rgb_sha256='test-rgb', mask_sha256='test-mask'))
        tasks[name] = dict(limb='arm' if i <= 20 else 'leg', side='right')
    write_json(runtime_dir(root)/'cases.json', dict(cases=cases))
    write_json(runtime_dir(root)/'mask_tasks.json', tasks)
    expect_error(lambda: load_prepared_cases(root), 'prepare_complete.json')
    assert Counter(row['limb'] for row in tasks.values()) == {'arm': 20, 'leg': 20}
    assert SEEDS == (100, 101) and len(cases)*len(SEEDS) == 80
    rgb = Image.new('RGB', (8, 8), 'black')
    save_png(preparation_dir(root)/'overview.png', rgb)
    write_json(prepared_path(root), preparation_record(root, cases))
    assert load_prepared_cases(root) == cases
    attempt = root/'attempt'
    attempt.mkdir()
    host = {'paths': {'conda_envs': 'unused'}}
    revision = {'teacher_assets.json': 'pinned'}
    with patch.multiple(benchmark, load_images=DEFAULT, run_teachers=DEFAULT,
                        run_hypotheses=DEFAULT, run_generation=DEFAULT) as stage, \
            patch.object(benchmark.subprocess, 'run'):
        stages = Mock()
        for name in ('run_teachers', 'run_generation', 'run_hypotheses'):
            stages.attach_mock(stage[name], name)
        benchmark.run(root, cases, host, revision, attempt)
    assert [call.args[1] for call in stage['load_images'].call_args_list] == cases
    assert stages.mock_calls == [
        call.run_teachers(root, cases, 'input', host, revision),
        call.run_generation(root, cases, host),
        call.run_teachers(root, cases, 'final', host, revision),
        call.run_hypotheses(root, cases, host),
    ]
    assert read_json(root/'protocol.json')['geometry_version'] == 3
    assert read_json(root/'protocol.json')['cases'] == 40
    assert read_json(root/'protocol.json')['seeds'] == [100, 101]
    assert read_json(attempt/'code_revision.json')['preparation_sha256'] == digest(prepared_path(root))
    save_png(preparation_dir(root)/'overview.png', Image.new('RGB', (8, 8), 'red'))
    expect_error(lambda: load_prepared_cases(root), 'previewed cohort')
    cases[0]['id'] = 'case_001_half'
    write_json(runtime_dir(root)/'cases.json', dict(cases=cases))
    expect_error(lambda: load_cases(root), 'Invalid or duplicate full case ID')


def test_hypothesis_failures(root):
    cases = [dict(id='case_001_full')]
    host = {'memory_gib': {'hybrik_start': 4}}
    methods = []
    failure = hypothesis_failure_path(root, 'dposer')

    def launch(command, *, env, check):
        method = command[command.index('--method')+1]
        methods.append(method)
        if methods == ['dposer']:
            raise subprocess.CalledProcessError(2, command)
        if method == 'humr':
            assert read_json(failure)['active']
        write_json(hypothesis_path(root, cases[0]['id'], method), {})

    with patch.object(benchmark, 'eligible_gpus', return_value=[1]), \
            patch.object(benchmark.subprocess, 'run', side_effect=launch):
        benchmark.run_hypotheses(root, cases, host)
        assert methods == ['dposer', 'humr']
        assert read_json(failure)['returncode'] == 2
        assert not hypothesis_failure_path(root, 'humr').exists()
        benchmark.run_hypotheses(root, cases, host)
        assert methods == ['dposer', 'humr', 'dposer']
        assert read_json(failure)['active'] is False


def test_hypothesis_smoke(root, cases, points):
    smoke = root.parent/'hypothesis_smoke'
    base, dest = smoke/'models', smoke/'output'
    for repo in ('DPoser-X', 'humr'):
        (base/repo).mkdir(parents=True)
    checkpoint = smoke/'nrdf.pt'
    checkpoint.write_bytes(b'test checkpoint')
    write_json(root/'teacher_assets.json', dict(nrdf_sha256=digest(checkpoint)))
    host = {'paths': {'nrdf_checkpoint': str(checkpoint)}}
    case_id = cases[0]['id']
    parameter = Mock()
    script_module = Mock()
    script_module.parameters.return_value = [parameter]
    script_module.requires_grad_.side_effect = RuntimeError('unsupported on ScriptModules')
    torch = SimpleNamespace(jit=SimpleNamespace(load=Mock(return_value=script_module)),
                            manual_seed=Mock(), __version__='test')
    for method, count in HYPOTHESIS_COUNTS.items():
        original = hypothesis_path(root, case_id, method)
        original_hash = digest(original)
        model = SimpleNamespace(infer=Mock(return_value=(np.asarray([points]*count), 0, None, None, {})),
                                provenance={})
        with patch.dict(sys.modules, torch=torch), patch.object(sys, 'path', sys.path.copy()), \
                patch.object(benchmark, 'host_setup', return_value=host), \
                patch.object(pose_hypotheses.os, 'chdir'), \
                patch.object(pose_hypotheses, 'load_prepared_cases', return_value=cases), \
                patch.object(pose_hypotheses, 'DPoser' if method == 'dposer' else 'HuMR', return_value=model), \
                patch.object(pose_hypotheses, 'refine_nrdf', return_value=(np.asarray(points), {})) as refine:
            pose_hypotheses.run(root.resolve(), base, method, case_id, output_root=dest)
        model.infer.assert_called_once()
        assert refine.call_args.args[-1] is script_module
        assert len(read_json(hypothesis_path(dest, case_id, method))['hypotheses_px']) == count
        assert digest(original) == original_hash
    assert parameter.requires_grad_.call_args_list == [call(False), call(False)]
    script_module.requires_grad_.assert_not_called()
    expect_error(lambda: pose_hypotheses.run(root.resolve(), base, 'dposer', case_id, output_root=root/'smoke'),
                 'outside the batch')


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def test_teacher_resume_and_parity(root, cases, points):
    import hybrik_service
    from geometry import PARENTS

    protocol = {'run_teacher_benchmark.py': 'r2', 'hybrik_service.py': 'r2', 'teacher_assets.json': 'pinned'}
    revision = dict(protocol, **{'run_teacher_benchmark.py': 'r3', 'hybrik_service.py': 'r3'})
    assert benchmark.batch_identity(root, cases, protocol) == protocol
    original = digest(root/'protocol.json')
    assert benchmark.batch_identity(root, cases, revision) == protocol
    assert digest(root/'protocol.json') == original
    expect_error(lambda: benchmark.batch_identity(root, cases, dict(revision, **{'teacher_assets.json': 'changed'})),
                 'Batch protocol changed')

    class Tensor:
        def __init__(self, value):
            self.value = np.asarray(value)

        def cuda(self):
            return self

        detach = cpu = cuda

        def numpy(self):
            return self.value

        def __getitem__(self, index):
            return Tensor(self.value[index])

    native_crop = SimpleNamespace(
        native_operator=lambda transform, rgb, bbox: dict(native=rgb.transpose(2, 0, 1), bbox=bbox),
        apply=lambda rgb, crop: rgb,
    )
    starts, stops = [], []

    @contextmanager
    def fake_service(service_root, package, assets, gpu):
        starts.append(assets['benchmark_case_reload'])
        worker = hybrik_service.Service.__new__(hybrik_service.Service)
        worker.torch = SimpleNamespace(from_numpy=Tensor)
        worker.root, worker.asset, worker.transform = service_root, assets, None
        worker.model = SimpleNamespace(smpl=SimpleNamespace(parents=Tensor(PARENTS)))
        with patch.object(hybrik_service, 'PACKAGE', package):
            worker.load_case_context()

            def call(operation, pixels, *, nrdf, reload_benchmark_case, **_):
                if reload_benchmark_case:
                    worker.load_case_context()
                assert np.all(worker.crop['native'][:, worker.mask] == 0)
                shift = (worker.crop['bbox'][0] + int(worker.mask.sum()) % 101) / 37
                raw = np.asarray(points) + shift
                visible_count = sum(point is not None for point in worker.original_points)
                projection = raw + (.001*visible_count + float(pixels[0, 0, 0])) * nrdf
                arrays = dict(openpose0=raw, openposetarget=projection,
                              **{key: np.array([shift]) for key in ('q24', 'rest', 'root', 'focal', 'principal', 'beta')})
                details = dict(source_skeleton_used=False, teacher_requested=nrdf, visible_anchor_count=visible_count)
                if reload_benchmark_case:
                    details['benchmark_case_reloaded'] = True
                return arrays, details, None

            try:
                yield SimpleNamespace(call=call)
            finally:
                stops.append(assets['benchmark_case_reload'])

    @contextmanager
    def unlocked(_):
        yield True

    host = {'paths': dict(hybrik_repo='unused', conda_envs='unused', nrdf_checkpoint='unused')}
    write_json(root/'teacher_assets.json', dict(nrdf_sha256='fake', hybrik_asset_sha256={}))
    for i, case in enumerate(cases):
        write_json(output_dir(root, case['id'])/'crop.json', dict(case=case, bbox=[i+11, 0, 1000, 1000],
                                                                  visible_joints=12))
    # Compare both stages across masks, anchor reloads, and multiple B0 images.
    first, second = cases[:2]
    with patch.dict(sys.modules, native_crop=native_crop), patch.object(benchmark, 'service', fake_service), \
            patch.object(benchmark, 'held_lock', unlocked):
        benchmark.verify_teachers(root, [first, second], 'input', 0, host, protocol)
        assert starts == stops == [False]*4+[True]
        starts.clear()
        stops.clear()
        benchmark.teacher_worker(root, [first], 'input', 0, host, protocol)
        existing = teacher_path(root, first['id'])
        saved_hash = digest(existing)
        starts.clear()
        stops.clear()
        benchmark.teacher_worker(root, cases, 'input', 0, host, protocol)
        assert starts == stops == [True]
        assert digest(existing) == saved_hash
        starts.clear()
        stops.clear()
        for case in (first, second):
            image, _ = load_images(root, case)
            for seed in SEEDS:
                dest = run_dir(root, case['id'], seed)
                path = dest/'final_composited.png'
                final = image.copy()
                final.putpixel((0, 0), (seed, 80, 19))
                save_png(path, final)
                write_json(dest/'complete.json', dict(PROTOCOL, case=case, seed=seed,
                                                      final_sha256=digest(path), identity=protocol))
        benchmark.verify_teachers(root, [first, second], 'final', 0, host, protocol)
        assert starts == stops == [False]*2+[True]
        assert digest(existing) == saved_hash


def test_data_and_analysis(root):
    source = root/'synthetic_sources'
    source.mkdir()
    kp = np.zeros((17, 3))
    kp[:, 2] = 2
    for index, joint in enumerate(COCO_TO_OP):
        if joint is not None:
            kp[joint, :2] = POSE[index]
    images, anns = [], []
    for i in range(1, 7):
        filename = f'image{i}.png'
        Image.new('RGB', (640, 640), (27, 81, 139)).save(source/filename)
        images.append(dict(id=i, file_name=filename, width=640, height=640))
        anns.append(dict(id=1000+i, image_id=i, category_id=1, iscrowd=0, num_keypoints=17,
                         bbox=list(CROP), keypoints=kp.ravel().tolist()))
    anns[2]['id'] = 430225
    anns[3]['keypoints'][2] = 1
    anns[4]['bbox'] = [160, 160, 20, 60]
    anns.append(dict(anns[-1], id=1007))
    coco = dict(images=images, annotations=anns)
    assert {item[0]['id'] for item in select_cases(coco, 1)} == {1, 2}
    larger = dict(images=[dict(images[0], id=i) for i in range(200, 250)],
                  annotations=[dict(anns[0], id=1000+i, image_id=i) for i in range(200, 250)])
    selected = [(item[0]['id'], item[4]) for item in select_cases(larger, 20)]
    assert selected == [(item[0]['id'], item[4]) for item in select_cases(larger, 20)]
    assert len({image_id for image_id, _ in selected}) == 40
    assert [limb for _, limb in selected].count('arm') == 20
    samples = root/'synthetic_keypoints.json'
    write_json(samples, coco)
    prepare_data(root, samples, source, per_limb=1)
    first_hash = digest(benchmark_manifest(root))
    prepare_data(root, samples, source, per_limb=1)
    assert digest(benchmark_manifest(root)) == first_hash
    assert {p.name for p in (root/'evaluation_only').iterdir()} == {'truth_openpose18.json'}
    cases = load_prepared_cases(root, 2)
    ids = {case['id'] for case in cases}
    assert {p.name for p in runtime_dir(root).iterdir() if p.is_dir()} == ids
    assert all(name.endswith('_full') for name in ids)
    assert prepared_path(root).is_file() and (preparation_dir(root)/'overview.png').is_file()
    assert not (root/'outputs').exists() and not (root/'launch.json').exists()
    manifest = read_json(benchmark_manifest(root))
    assert manifest['provenance']['geometry_version'] == 3
    assert all(set(example['masks']) == {'full'} for example in manifest['cases'])
    coverage = {f'{example["id"]}_full': len(example['other_occluded_openpose_indices'])
                for example in manifest['cases']}
    skips = read_json(preparation_dir(root)/'selection_skips.json')['counts']
    assert skips['prior_experiment_image'] == 1 and skips['person_bbox_below_size_threshold'] == 1
    tasks = read_json(runtime_dir(root)/'mask_tasks.json')
    assert set(tasks) == {case['id'] for case in cases}
    assert all(set(task) == {'side', 'limb'} for task in tasks.values())
    protocol = {'test': 'synthetic'}
    write_json(root/'protocol.json', dict(identity=protocol))
    source_pose = coco_to_openpose(kp)
    crop = canvas_crop(CROP, 640, 640)
    points = ((source_pose-crop[:2])*1024/(crop[2]-crop[0])).tolist()
    parity = root/'parity'
    shutil.copytree(runtime_dir(root), runtime_dir(parity))
    test_teacher_resume_and_parity(parity, cases, points)
    for case in cases:
        name = case['id']
        image, mask = load_images(root, case)
        missing = np.asarray(mask) > 0
        rgb = np.asarray(image)
        assert not rgb[missing].any()
        assert rgb[~missing][0].tolist() == [27, 81, 139]
        poses = dict(nrdf_px=points, hybrik_px=points, t4_px=points)
        input_teacher = teacher_path(root, name)
        write_json(input_teacher, dict(input_expected(case, protocol), anchors_px=points, **poses))
        for method, count in HYPOTHESIS_COUNTS.items():
            write_json(hypothesis_path(root, name, method), dict(
                case=case, method=method, input_teacher_sha256=digest(input_teacher),
                hypotheses_px=[points]*count, mode_index=0, nrdf_mode_px=points))
        for seed in SEEDS:
            assert load_final(root, case, seed, protocol) is None
            dest = run_dir(root, name, seed)
            final = dest/'final_composited.png'
            repaired = Image.composite(Image.new('RGB', image.size, '#efefef'), image, mask)
            save_png(final, repaired)
            write_json(dest/'complete.json', dict(PROTOCOL, case=case, seed=seed,
                       identity=protocol, final_sha256=digest(final)))
            assert load_final(root, case, seed, protocol) == final
            write_json(dest/'b0_final_teacher.json', dict(final_expected(root, case, seed, protocol, final),
                                                         **poses))

    output = analyze(root, per_limb=1)
    assert (output['input_teachers'], output['b0_final_images'], output['b0_final_teachers']) == (2, 4, 4)
    assert output['inspection_boards'] == output['example_boards'] == 2
    assert output['occlusion'] == 'full' and output['cohort_instances'] == 2
    analysis = root/'analysis'
    summary = read_csv(analysis/'teacher_summary.csv')
    assert all(r['occlusion'] == 'full' and r['cohort_instances'] == '2'
               and r['cohort_label'] == '仅全挡、2 个实例' and 'mask' not in r for r in summary)
    assert {r['limb'] for r in summary} == {'all', 'arm', 'leg'}
    bone_rows = read_csv(analysis/'teacher_bones.csv')
    assert {r['case'] for r in bone_rows} == ids
    assert all(int(r['other_occluded_joint_count']) == coverage[r['case']] for r in bone_rows)
    grouped = [r for r in summary if r['limb'] == 'all' and r['pose'] == 'nrdf']
    assert {(r['source'], r['estimate']): int(r['n_valid']) for r in grouped} == {
        ('input', 'single'): 4, ('b0_final', 'single'): 8, ('b0_final', 'circular_median_2'): 4,
        ('b0_final', 'best_of_2'): 4, ('humr', 'mode'): 4, ('dposer', 'mode'): 4,
    }
    assert all(float(r['median_deg']) == 0 for r in grouped)
    dispersion = read_csv(analysis/'dispersion_summary.csv')
    grouped = [r for r in dispersion if r['limb'] == 'all' and r['bin'] == '<15'
               and r['pose'] in ('nrdf', 'projected') and r['metric'] == 'mode_error_deg']
    assert {r['method']: int(r['n_valid']) for r in grouped} == {'dposer': 4, 'humr': 4}
    pairs = read_csv(analysis/'b0_agreement_bones.csv')
    assert len(pairs) == 12 and all(row['bin'] == '<15' and float(row['seed_gap_deg']) == 0 for row in pairs)
    bins = read_csv(analysis/'b0_agreement_summary.csv')
    assert set(row['bin'] for row in bins) == set(BINS)
    rules = read_csv(analysis/'rule_summary.csv')
    grouped = [r for r in rules if r['limb'] == 'all']
    assert {r['rule']: int(r['n_valid']) for r in grouped} == {
        'always_input': 4, 'always_b0_final': 8, 'b0_circular_median_2': 4,
        'b0_if_agree_else_input': 4, 'mean_input_and_b0': 8,
    }

    test_hypothesis_smoke(root, cases, points)
    failure = dict(method='dposer', active=True, message='synthetic inference failure')
    write_json(hypothesis_failure_path(root, 'dposer'), failure)
    result = analyze(root, per_limb=1)
    assert result['hypothesis_status'] == {
        'dposer': dict(status='missing', failure=failure), 'humr': dict(status='complete'),
    }
    assert result['b0_final_teachers'] == 4
    summary = read_csv(analysis/'teacher_summary.csv')
    missing = [r for r in summary if r['source'] == 'dposer']
    assert len(missing) == 12
    assert all(r['status'] == 'missing' and r['n_valid'] == '0' and not r['median_deg'] for r in missing)
    assert any(r['source'] == 'humr' and r['status'] == 'complete' and r['n_valid'] == '4' for r in summary)
    assert read_csv(analysis/'b0_agreement_bones.csv') == pairs

    changed = cases[1].copy()
    rgb, mask = load_images(root, changed)
    rgb.putpixel(mask.getbbox()[:2], (1, 2, 3))
    path = input_dir(root, changed['id'])/'available_rgb.png'
    save_png(path, rgb)
    changed['rgb_sha256'] = digest(path)
    expect_error(lambda: load_images(root, changed), 'over black RGB')

    stray = input_dir(root, cases[0]['id'])/'truth.json'
    write_json(stray, {'unexpected': 0})
    expect_error(lambda: load_images(root, cases[0]), 'Unexpected files')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tmp', type=Path, required=True)
    args = parser.parse_args()
    args.tmp.mkdir(parents=True, exist_ok=True)
    test_mapping_and_geometry()
    test_angles()
    test_hypothesis_inputs()
    with tempfile.TemporaryDirectory(prefix='teacher_benchmark_cpu_', dir=str(args.tmp)) as folder:
        root = Path(folder)
        test_full_workload(root/'full_workload')
        test_hypothesis_failures(root/'hypothesis_failures')
        batch = root/'analysis_batch'
        batch.mkdir()
        test_data_and_analysis(batch)
    print('ALL PASSED', flush=True)


if __name__ == '__main__':
    main()
