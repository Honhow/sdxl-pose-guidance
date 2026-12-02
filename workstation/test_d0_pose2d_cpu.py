"""Verify D0 aliases, protocol parity, teacher staging and head routing on CPU."""

import argparse
from copy import deepcopy
from pathlib import Path
import os
import sys
import tempfile
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from d0_pose2d import (B0, CASES, LEGACY_D0, PROJECT, SEEDS, T4A, VARIANTS, digest, flat, output, read_json,
                       teacher_bundle, validate_pose, validate_run, write_json)
import run_case
import run_case_d0_pose2d as entry
import run_case_pose2d as t4a_entry


def test_aliases(historical, folder):
    assert tuple(historical['cases']) == CASES
    lock_parents = [{output(folder, case, variant).parent for variant in VARIANTS} for case in CASES]
    assert lock_parents[0].isdisjoint(lock_parents[1])
    original = deepcopy(run_case.ROBUST_HYBRIK_GROUPS)
    original_t4 = deepcopy(run_case.T4_GROUPS)
    args = SimpleNamespace(**{key: folder / key for key in ('config', 'case', 'output', 'pose_python', 'baseline', 'teacher')})
    for seed in SEEDS:
        stem = folder / f'seed{seed}'
        stem.mkdir()
        for name in ('target_input.png', 'target_input.json', 'teacher_input.npz'):
            (stem / name).write_bytes(name.encode())
    write_json(folder / 'prepare_complete.json', dict(
        sha256={p.relative_to(folder).as_posix(): digest(p) for p in folder.glob('seed*/target*')}
               | {p.relative_to(folder).as_posix(): digest(p) for p in folder.glob('seed*/teacher*')},
        t4a_target_sha256={str(seed): digest(folder / f'seed{seed}/target_input.png') for seed in SEEDS}))
    staged = folder / 'staged'
    staged.mkdir()
    files, _ = run_case.stage_robust_targets(folder, staged, [original[LEGACY_D0]])
    legacy_protocol = run_case.robust_group_protocol(LEGACY_D0, files)
    assert {key: legacy_protocol[key] for key in historical['group']} == historical['group']

    with patch.dict(run_case.ROBUST_HYBRIK_GROUPS):
        labels = []
        for variant in VARIANTS:
            label = entry.register_variant(variant)
            labels.append(label)
            with patch.object(sys, 'argv', ['run_case.py', *entry.case_arguments(args, label)]):
                parsed = run_case.arguments()
            assert parsed.robust_hybrik_study and parsed.robust_hybrik_groups == label
            assert not parsed.t4_study and not parsed.oracle_reproduction
            assert parsed.fixed_target_dir == args.teacher
            assert parsed.visible_pose_file == args.teacher / 'visible_pose_hybrik.json'
            assert parsed.noise_fields == args.case / 'inputs/noise_fields.npz'
            assert parsed.reference_conditioning == args.case / 'frozen_conditioning.npz'
            assert run_case.robust_group_protocol(label, files) == legacy_protocol
        assert all(label not in run_case.DEFAULT_ROBUST_GROUPS for label in labels)
        assert run_case.robust_group_protocol(LEGACY_D0, files) == legacy_protocol
    assert run_case.ROBUST_HYBRIK_GROUPS == original
    assert run_case.T4_GROUPS == original_t4


def test_head_routing(folder):
    package = folder / 'package'
    package.mkdir()
    official = folder / 'official.pt'
    official.write_bytes(b'official')
    pipe = SimpleNamespace(unet=object())
    for variant in VARIANTS:
        learned = None if variant == 'off' else folder / f'{variant}.pt'
        if learned is not None:
            learned.write_bytes(variant.encode())
        chosen = learned or official
        model = ModuleType('model')
        model.load_head = Mock(return_value=('head', 'hooks', dict(checkpoint_sha256=digest(chosen))))
        original = model.load_head
        readout = ModuleType('readout_pose2d')
        readout.verify_checkpoint = Mock()
        with patch.dict(sys.modules, model=model, readout_pose2d=readout):
            with patch.object(run_case, 'prepare_package', return_value=package):
                entry.install_head(variant, learned)
                assert run_case.prepare_package(folder, False) == package
                assert model.load_head(official, pipe)[:2] == ('head', 'hooks')
        original.assert_called_once_with(chosen, pipe)
        if learned is None:
            readout.verify_checkpoint.assert_not_called()
        else:
            readout.verify_checkpoint.assert_called_once_with(learned, official, pipe.unet, variant)
        spec = read_json(folder / 'pose2d_head.json')
        assert (spec['variant'], spec['checkpoint_sha256'], spec['official_sha256']) == (
            variant, digest(chosen), digest(official))

    # The earlier entry point still selects its original Spatial-only protocol.
    for variant in VARIANTS[1:]:
        with patch.dict(run_case.T4_GROUPS), patch.object(run_case, 'prepare_package'):
            label = t4a_entry.configure_head_variant(variant, folder / f'{variant}.pt')
            assert label == f'T4a_{variant}'
            assert run_case.T4_GROUPS[label] == ('spatial', 'reciprocal', run_case.EVERY5, 1, False)


def test_archived_teachers(reference, historical, scratch):
    for case, fixed in historical['cases'].items():
        src = reference / 'reference_t4a' / flat(case)
        dest = scratch / case
        manifest = teacher_bundle(src, fixed, dest)
        assert manifest['t4a_target_sha256'] == fixed['initial_target_sha256']
        assert all(digest(dest / name) == digest(src / name) for name in manifest['sha256'])
        validate_pose(reference / 'reference_b0' / flat(case), B0, all_steps=False)
        validate_pose(src, T4A, all_steps=False)
        for seed in SEEDS:
            target = read_json(dest / f'seed{seed}/target_input.json')
            assert (target['source'], target['seed'], target['raster_sha256']) == (
                'input', seed, fixed['initial_target_sha256'][str(seed)])
            for key in ('teacher_iterations', 'fixed_visible_shape'):
                assert target['teacher'][key] == historical['teacher_step'][key]
        for index, variant in enumerate(VARIANTS[1:], 1):
            learned = reference / 'outputs' / f'stage{index}' / flat(case)
            label = f'T4a_{variant}'
            protocol = read_json(learned / 'protocol.json')
            prior = read_json(src / 'protocol.json')['t4_study']
            assert protocol['methods'] == [[label, 'spatial', 'reciprocal']]
            assert protocol['t4_study']['groups'][label] == prior['groups'][T4A]
            assert protocol['t4_study']['fixed_target_sha256'] == prior['fixed_target_sha256']
            assert read_json(learned / 'pose2d_head.json')['checkpoint_sha256'] == digest(reference / variant / 'best.pt')
            validate_pose(learned, label, all_steps=True)
        corrupt = dest / 'seed100/target_input.png'
        corrupt.write_bytes(b'changed copy')
        assert digest(corrupt) != digest(src / 'seed100/target_input.png')


def test_archived_protocols(reference, old_d0, historical, scratch):
    """Run the production validator against each archived D0 protocol with its new labels."""
    for case, fixed in historical['cases'].items():
        official = reference / 'reference_t4a' / flat(case)
        legacy = old_d0 / 'outputs/stage1' / flat(case)
        official_sha = read_json(reference / 'cases' / case / 'reference.json')['spatial_sha256']
        for variant in VARIANTS:
            label = f'D0_{variant}'
            head = official_sha if variant == 'off' else digest(reference / variant / 'best.pt')
            dest = scratch / f'{flat(case)}_{variant}'
            protocol = read_json(legacy / 'protocol.json')
            robust = protocol['robust_hybrik_study']
            robust['groups'] = {label: robust['groups'][LEGACY_D0]}
            protocol['methods'] = [[label, 'direct_nrdf', 'reciprocal']]
            protocol['active_steps_by_method'] = {label: historical['group']['guided_steps']}
            protocol['host_alias'] = 'ws2auto'
            write_json(dest / 'protocol.json', protocol)
            write_json(dest / 'package/reference.json', dict(spatial_sha256=official_sha))
            write_json(dest / 'pose2d_head.json', dict(checkpoint_sha256=head, official_sha256=official_sha, variant=variant))
            write_json(dest / 'complete.json', dict(records=[dict(label=label, seed=seed) for seed in SEEDS]))
            for seed in SEEDS:
                old_tag, tag = f'{LEGACY_D0}_seed{seed}', f'{label}_seed{seed}'
                old = read_json(legacy / 'runs' / old_tag / 'complete.json')
                assert old['direct_input_qtarget_sha256'] == fixed['qtarget_sha256'][str(seed)]
                write_json(dest / 'runs' / tag / 'complete.json', dict(old, label=label, tag=tag))
                for step in historical['group']['guided_steps']:
                    seq = f'step_{step - 1:03}.json'
                    log = read_json(legacy / 'observations' / old_tag / seq)
                    write_json(dest / 'observations' / tag / seq, log)
            validate_run(dest, official, historical, variant, head)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pose2d-reference', type=Path)
    parser.add_argument('--old-d0', type=Path)
    args = parser.parse_args()
    batch = Path(__file__).resolve().parent
    local = PROJECT.parent / 'agent/tmp'
    fixture = PROJECT.parent / 'inputs/d0-pose2d/historical_d0.json' if local.is_dir() else batch / 'historical_d0.json'
    scratch = local if local.is_dir() else Path(os.environ['TMPDIR'])
    historical = read_json(fixture)
    with tempfile.TemporaryDirectory(dir=scratch, prefix='d0_pose2d_cpu_') as folder:
        folder = Path(folder)
        test_aliases(historical, folder)
        test_head_routing(folder)
        if args.pose2d_reference:
            test_archived_teachers(args.pose2d_reference, historical, folder / 'targets')
        if args.old_d0:
            if not args.pose2d_reference:
                parser.error('--old-d0 requires --pose2d-reference')
            test_archived_protocols(args.pose2d_reference, args.old_d0, historical, folder / 'protocols')
    print('ALL PASSED')


if __name__ == '__main__':
    main()
