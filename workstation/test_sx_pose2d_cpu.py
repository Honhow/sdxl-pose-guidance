"""Verify the paired update, group settings, frozen hashes, and preview timing on CPU."""
import argparse
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import math
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import torch

import d0_pose2d as d0
from engine import Controller, frozen_rotation_joints
from parallel_guidance import combine
import run_case
import run_case_sx_pose2d as entry
from spatial_update import install
from sx_pose2d import validate_hidden_reference, validate_teacher


def test_schedule_and_update():
    origin = torch.tensor([[[[0., 0., -0.]]]])
    spatial = torch.tensor([[[[3., 0., 200.]]]])
    direct = torch.tensor([[[[0., 4., -300.]]]])
    mask = torch.tensor([[[[1., 1., 0.]]]])
    for recipe in entry.RECIPES.values():
        for step, weight in recipe.direct_weights.items():
            size = recipe.scale / step
            moved, info = combine(origin, spatial, direct, mask, weight, size)
            amount = math.sqrt(2 / (1 + weight**2)) * size
            torch.testing.assert_close(moved, torch.tensor([[[[-amount, -weight*amount, -0.]]]]))
            assert moved[0, 0, 0, 2].signbit()
            assert info['gradient_cosine'] == 0. and info['spatial_weight'] == 1.
            assert math.isclose(info['update_rms'], size, abs_tol=2e-7)
    cancelled, info = combine(origin, spatial, -spatial, mask, 1., .05)
    assert torch.equal(cancelled.view(torch.uint8), origin.view(torch.uint8))
    assert info['gradient_cosine'] == -1. and info['update_rms'] == 0.
    _, info = combine(origin, spatial, torch.zeros_like(direct), mask, 1., .05)
    assert info['gradient_cosine'] is None


def test_recipes():
    assert tuple(entry.PHASES) == ('t4a', 'd0', 'sx', 'idea2')
    assert [len(labels)*4 for labels in entry.PHASES.values()] == [12, 12, 40, 24]
    assert entry.PHASES['idea2'] == ('P2_P2f', 'S2_P2f', 'P2t1_P2f', 'S2t1_P2f', 'P2sx_P2f', 'P2sxt1_P2f')
    base = sum(1 / s for s in range(5, 51, 5))
    for label, recipe in entry.RECIPES.items():
        stem, head = label.split('_')
        interval = 2 if stem.startswith('SXe2') else 1 if stem.startswith('SXe1') else 5
        steps = list(range(interval, 51, interval))
        total = 1. if 't1' in stem else sum(1 / s for s in steps) if 'full' in stem else base
        scale = total / sum(1 / s for s in steps)
        protocol = recipe.protocol()
        assert protocol['head'] == head and protocol['guided_steps'] == steps, label
        assert math.isclose(protocol['sum_step_sizes'], total, rel_tol=1e-12), label
        assert math.isclose(protocol['step_scale'], scale, rel_tol=1e-12), label
        assert all(math.isclose(protocol['step_sizes'][str(step)], scale / step, rel_tol=1e-12) for step in steps), label
        joint = protocol.get('joint_update')
        if joint:
            bands = (10, 10, 3, .3, .3) if stem == 'SX10' else (3, 3, 1, .3, .3)
            assert joint['direct_weights'] == {str(step): bands[(step-1)//10] for step in steps}, label
            assert joint['spatial_weight'] == 1. and joint['line_search'] is False
            assert joint['direct_target'] == ('hidden_r2' if stem.startswith('P2') else
                                              'fixed_input' if stem == 'SXf' else 'current_preview')
        else:
            assert not stem.startswith('SX') and 'sx' not in stem
        if recipe.baseline in entry.RECIPES:
            old = vars(entry.RECIPES[recipe.baseline])
            changed = {key for key, value in vars(recipe).items() if old[key] != value} - {'baseline'}
            expected = {
                'SXf': {'direct_target'}, 'SX10': {'weights'}, 'SXe2': {'interval', 'dose'},
                'SXe1': {'interval', 'dose'}, 'SXe2full': {'interval'}, 'SXe1full': {'interval'},
                'SXt1': {'dose'}, 'SXe2t1': {'interval', 'dose'}, 'SXe1t1': {'interval', 'dose'},
                'P2t1': {'dose'}, 'S2t1': {'dose'}, 'P2sx': {'direct_target'}, 'P2sxt1': {'direct_target'},
            }
            assert changed == expected[stem], label


def test_registration(folder):
    before = deepcopy(run_case.ROBUST_HYBRIK_GROUPS)
    original_t4 = deepcopy(run_case.T4_GROUPS)
    original_hidden = deepcopy(run_case.HIDDEN_NRDF_GROUPS)
    args = SimpleNamespace(**{key: folder / key for key in ('config','case','output','pose_python','baseline','teacher')})
    for label, recipe in entry.RECIPES.items():
        args.label = label
        with patch.dict(run_case.ROBUST_HYBRIK_GROUPS), patch.dict(run_case.T4_GROUPS), patch.dict(run_case.HIDDEN_NRDF_GROUPS):
            entry.register_group(label)
            if recipe.phase == 't4a':
                assert run_case.T4_GROUPS[label] == original_t4[d0.T4A]
            elif recipe.phase == 'idea2':
                assert run_case.HIDDEN_NRDF_GROUPS[label] == original_hidden[label[:2]]
                assert run_case.ROBUST_HYBRIK_GROUPS[label] == original_hidden[label[:2]]
            else:
                assert run_case.ROBUST_HYBRIK_GROUPS[label] == dict(before[d0.LEGACY_D0], guided_steps=recipe.steps)
            with patch('sys.argv', ['run_case.py', *entry.arguments_for(args)]):
                parsed = run_case.arguments()
            assert parsed.t4_study == (recipe.phase == 't4a')
            assert parsed.robust_hybrik_study == (recipe.phase != 't4a')
            assert parsed.fixed_target_dir == args.teacher and parsed.visible_pose_file == args.teacher/'visible_pose_hybrik.json'
            assert parsed.noise_fields == args.case/'inputs/noise_fields.npz'
            assert parsed.reference_conditioning == args.case/'frozen_conditioning.npz'
            assert label not in run_case.DEFAULT_ROBUST_GROUPS
        assert all(run_case.ROBUST_HYBRIK_GROUPS[label] == group for label, group in before.items())
    assert run_case.T4_GROUPS == original_t4 and run_case.HIDDEN_NRDF_GROUPS == original_hidden


def test_heads(folder):
    import sys
    from types import ModuleType

    package = folder / 'package'
    package.mkdir()
    official = folder / 'official.pt'
    official.write_bytes(b'official')
    unet = object()
    for label, recipe in entry.RECIPES.items():
        head = recipe.head
        checkpoint = None if head == 'off' else folder / f'{head}.pt'
        if checkpoint is not None:
            checkpoint.write_bytes(head.encode())
        chosen = checkpoint or official
        model = ModuleType('model')
        load = Mock(return_value=('head', 'hooks', dict(checkpoint_sha256=d0.digest(chosen))))
        model.load_head = load
        readout = ModuleType('readout_pose2d')
        readout.verify_checkpoint = Mock()
        with patch.dict(sys.modules, model=model, readout_pose2d=readout):
            with patch.object(run_case, 'prepare_package', return_value=package):
                entry.install_head(head, checkpoint)
                run_case.prepare_package(folder, False)
                pipe = SimpleNamespace(unet=unet)
                model.load_head(official, pipe)
        load.assert_called_once_with(chosen, pipe)
        if checkpoint:
            readout.verify_checkpoint.assert_called_once_with(checkpoint, official, unet, head)
        else:
            readout.verify_checkpoint.assert_not_called()
        assert d0.read_json(folder / 'pose2d_head.json')['variant'] == head, label


def test_spatial_scaling(folder):
    class CPUController(Controller):
        pass

    install(CPUController)
    mask = torch.tensor([[[[1., 0.]]]])
    origin = torch.tensor([[[[.25, .6]]]])
    target = torch.zeros((1, 3, 1, 2))
    for label, recipe in entry.RECIPES.items():
        if recipe.direct_target:
            continue
        scheduler = SimpleNamespace(step_index=4)
        ctrl = CPUController(SimpleNamespace(scheduler=scheduler), None, Mock(), None, dict(mask=mask),
                             None, mask, target, None, 'spatial', folder / label)
        ctrl.spatial_optimizer, ctrl.spatial_step_size, ctrl.spatial_schedule = 'rms', .02, 'reciprocal'
        ctrl.evaluate = lambda value, t, sigma: (None, value.expand(2, 3, 1, 2), None)
        entry.configure(ctrl, recipe)
        with patch('torch.autograd.graph.save_on_cpu', side_effect=lambda **_: nullcontext()):
            for step in recipe.steps:
                scheduler.step_index = step - 1
                moved, info = ctrl.spatial_step(origin, 1001-10*step, None, target)
                size = recipe.scale * (1 / step)
                assert info['spatial_step_size'] == size and moved[0, 0, 0, 1] == origin[0, 0, 0, 1]
                assert math.isclose(float(moved[0, 0, 0, 0]), .25 - size, abs_tol=1e-7)


def test_engine(folder):
    folder.mkdir()
    mask = torch.tensor([[[[1., 1., 0.], [1., 1., 0.]]]])
    q0 = np.zeros((21, 4), dtype=np.float32)
    q0[:, 0] = 1
    uv = np.full((24, 2), 500, dtype=np.float32)
    uv[18] = (1, 0)
    fixed_path = folder / 'd0_teacher.npz'
    np.savez(fixed_path, qtarget=q0, uvtarget=uv, uv0=uv)
    fixed_hash = hashlib.sha256(q0.tobytes()).hexdigest()
    observed = dict(q0=q0, qtarget=q0, uv0=uv, uvtarget=uv, q24=q0, root=np.zeros(3), focal=np.ones(2),
                    principal=np.zeros(2), beta=np.zeros(10), hybrik_maxvals=np.ones(29),
                    joints3d_hybrik=np.zeros((24, 3)), joints3d_teacher=np.zeros((24, 3)), openpose0=np.zeros((18, 2)))
    for label in ('SX_P2f', 'SXf_P2f', 'SXe2_P2f'):
        recipe = entry.RECIPES[label]
        mode = recipe.direct_target
        client = Mock()
        scheduler = SimpleNamespace(step_index=4, sigmas=torch.ones(100))
        ctrl = Controller(SimpleNamespace(scheduler=scheduler), None, Mock(), {}, dict(mask=mask),
                          None, mask, torch.zeros((1, 3, 2, 3)), client, 'direct_nrdf', folder / label)
        entry.configure(ctrl, recipe)
        ctrl.robust_visible_points = (np.zeros((18, 2)), np.zeros((18, 2)))
        ctrl.robust_direct_gate = False
        ctrl.fixed_spatial_target = ctrl.record_hybrik_steps = ctrl.t4_study = True
        steps = tuple(step for step in (5, 10, 12) if step in recipe.steps)
        ctrl.guidance_timesteps = {1001-10*step for step in steps}
        ctrl.probe_steps = set(run_case.EVERY5)
        ctrl.target_for = Mock(return_value=(None, observed, {}, None))
        ctrl.spatial_step = ctrl.direct_step = Mock(side_effect=AssertionError('Sequential update called'))
        ctrl.set_input_teacher(fixed_path, {}, rotation_indices=list(range(21)))
        assert ctrl.input_rotation_indices == frozen_rotation_joints(uv, mask.numpy()[0, 0] > 0) == [15]
        assert ctrl.input_qtarget_sha256 == fixed_hash
        reads, previews = [], []

        def eval_latent(value, t, sigma, need_rgb=False):
            reads.append((value.detach().clone(), need_rgb, value.requires_grad))
            readout = value.expand(2, 3, 2, 3)
            return value, readout, value.expand(1, 3, 2, 3) if need_rgb else None

        def worker(operation, rgb, **options):
            if operation == 'target':
                assert options == dict(nrdf=True, use_fixed_shape=False, include_t4_points=True, render_target=False)
                previews.append(rgb.detach().clone())
                moving_q = q0.copy()
                moving_q[15, 1] = float(rgb[0, 0, 0, 0])
                return dict(observed, qtarget=moving_q, uvtarget=uv + 1), dict(teacher_iterations=20), None
            assert operation == 'track'
            assert options['rotation_indices'] == [15]
            assert options['backward'] and options['adapter'] and not options['fd']
            if mode == 'current_preview':
                assert torch.equal(rgb, previews[-1])
            else:
                assert options['target'] == str(fixed_path)
            with np.load(options['target'], allow_pickle=False) as data:
                qhash = hashlib.sha256(data['qtarget'].tobytes()).hexdigest()
            assert options['qtarget_sha256'] == qhash
            rgb_gradient = np.array([[[0., 1., 0.]] * 2] * 3, dtype=np.float32)
            return dict(rgb_gradient=rgb_gradient), dict(loss=.4, rotation_indices=[15], qtarget_sha256=qhash), None

        ctrl.evaluate = eval_latent
        client.call.side_effect = worker
        if recipe.interval == 2:
            untouched = torch.zeros((1, 1, 2, 3))
            ctrl(4, 951, untouched, None)
            assert not ctrl.targets
        for step, first in zip(steps, (.15, .45)):
            scheduler.step_index = step - 1
            z = torch.tensor([[[[first, .25, .75], [first, .25, .75]]]])
            reads.clear()
            moved, _ = ctrl(step-1, 1001-10*step, z, None)
            assert [(rgb, grad) for _, rgb, grad in reads] == [(False, True), (True, True), (False, False)]
            assert all(torch.equal(value, z) for value, _, _ in reads[:2])
            assert torch.equal(reads[-1][0], moved)
            log = d0.read_json(ctrl.folder / f'step_{step-1:03d}.json')['parallel_guidance']
            assert log['direct_loss'] == .4 and log['direct_weight'] == recipe.direct_weights[step]
            assert log['step_size'] == recipe.scale * (1 / step)
            assert math.isclose(log['spatial_loss'], 2 * float(z.square().mean()), abs_tol=1e-7)
            assert math.isclose(log['gradient_cosine'], .25 / math.hypot(first, .25), abs_tol=1e-6)
            assert ctrl.target_for.call_args.args[3] is False
            assert torch.count_nonzero(ctrl.target) == 0
            if mode == 'current_preview':
                meta = log['teacher']
                assert meta['source_step'] == step and log['qtarget_sha256'] != fixed_hash
                saved = ctrl.folder / 'hidden_teachers' / f'step_{step:03d}'
                assert d0.digest(saved.with_suffix('.png')) == meta['preview_sha256']
                with Image.open(saved.with_suffix('.png')) as image:
                    assert image.getpixel((0, 0)) == (round(first * 255),) * 3
                with np.load(saved.with_suffix('.npz'), allow_pickle=False) as data:
                    np.testing.assert_array_equal(data['uvtarget'], uv + 1)
                    assert data['qtarget'][15, 1] == np.float32(first)
            else:
                assert log['qtarget_sha256'] == fixed_hash
        calls = [call.args[0] for call in client.call.call_args_list]
        assert calls == (['target', 'track'] * 2 if mode == 'current_preview' else ['track'] * 2)
        ctrl.expected_steps = len(ctrl.rows)
        ctrl.record_hybrik_steps = False
        ctrl.finish()
        complete = d0.read_json(ctrl.folder / 'complete.json')
        assert complete['joint_updates'] == 2 and complete['direct_updates'] == 0
        with patch.object(run_case, 'dump'), patch.object(run_case, 'assert_nrdf_guidance', run_case.assert_nrdf_guidance):
            entry.install_protocol(recipe)
            run_case.assert_nrdf_guidance('direct_nrdf', list(steps), complete, input_teacher=True)
            protocol = dict(robust_hybrik_study={}, direct_line_search_trials=12)
            run_case.dump(ctrl.folder / 'protocol.json', protocol)
            assert protocol['direct_line_search_trials'] == 0 and protocol['add1'] == recipe.protocol()


def test_archived_hashes(reference, teachers, historical):
    for case, fixed in historical['cases'].items():
        root = teachers / case if teachers else reference / 'reference_t4a' / d0.flat(case)
        if reference:
            d0.teacher_bundle(root, fixed)
        batch = reference if reference else teachers.parent
        with Image.open(batch / 'cases' / case / 'inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        rotations = []
        for seed in d0.SEEDS:
            path = root / f'seed{seed}/teacher_input.npz'
            with np.load(path, allow_pickle=False) as teacher:
                qtarget_hash = hashlib.sha256(teacher['qtarget'].tobytes()).hexdigest()
                rotations.append(frozen_rotation_joints(teacher['uv0'], mask, fallback=False))
            assert d0.digest(path) == fixed['teacher_npz_sha256'][str(seed)]
            assert qtarget_hash == fixed['qtarget_sha256'][str(seed)]
            assert d0.digest(path.with_name('target_input.png')) == fixed['initial_target_sha256'][str(seed)]
        assert 0 < len(rotations[0]) < 21 and all(indices == rotations[0] for indices in rotations)


def test_r2_joint(folder):
    from model import spatial_loss

    hidden = [15]
    points = [[120 + 40*i, 150 + 30*i] for i in range(18)]
    visible = points[:]
    visible[3] = None
    pixels = torch.ones((1, 1, 1024, 1024))
    uv = np.full((24, 2), 1200, dtype=np.float32)
    uv[18] = (1, 1)
    q0 = np.zeros((21, 4), dtype=np.float32)
    q0[:, 0] = 1.
    rgb_grad = np.zeros((3, 1024, 1024), dtype=np.float32)
    rgb_grad[0, 0, 0] = 1.
    mask = torch.tensor([[[[1., 0.]]]])
    origin = torch.tensor([[[[.25, .6]]]])
    for label in ('P2sx_P2f', 'P2sxt1_P2f'):
        recipe = entry.RECIPES[label]
        events = []
        scheduler = SimpleNamespace(step_index=4, sigmas=torch.ones(100))
        client = Mock()
        ctrl = Controller(SimpleNamespace(scheduler=scheduler), None, Mock(), None, dict(mask=mask),
                          None, pixels, torch.zeros((1, 3, 128, 128)), client, 'direct_nrdf', folder / label)
        entry.configure(ctrl, recipe)
        ctrl.t4_study = True
        ctrl.guidance_timesteps = {951}
        ctrl.spatial_step = ctrl.direct_step = Mock(side_effect=AssertionError('Sequential update called'))

        def eval_latent(value, t, sigma, need_rgb=False):
            events.append(('direct forward' if need_rgb else 'readout', value.detach().clone()))
            scalar = value[..., :1]
            return value, scalar.expand(2, 3, 128, 128), scalar.expand(1, 3, 1024, 1024) if need_rgb else None

        def worker(operation, rgb, **options):
            marker = float(rgb[0, 0, 0, 0])
            events.append((operation, marker))
            if operation == 'target':
                assert options['free_rotations'] == hidden
                assert options['nrdf'] and options['include_t4_points'] and not options['use_fixed_shape']
                assert not options['render_target']
                start = options.get('stitch_from')
                if marker:
                    assert start == str(ctrl.hidden_teacher_input_path)
                else:
                    assert start is None
                q = q0.copy()
                q[15, 1] = marker
                goal = q.copy()
                goal[15, 1] += .1
                op = np.array(points, dtype=np.float32)
                op[3, 1] += 512*marker
                preview = np.zeros((24, 4), dtype=np.float32)
                preview[1:22] = q
                return dict(q0=q, qtarget=goal, uv0=uv, uvtarget=uv+marker, openposetarget=op,
                            q24=preview, preview_q24=preview, rest=np.zeros((24, 3)), beta=np.zeros(10),
                            root=np.zeros(3), focal=np.ones(2), principal=np.zeros(2)), dict(accepted_teacher_steps=20), None
            assert operation == 'track' and options['rotation_indices'] == hidden
            assert options['target'].endswith('step_005.npz')
            with np.load(options['target'], allow_pickle=False) as data:
                target_hash = hashlib.sha256(data['qtarget'].tobytes()).hexdigest()
                assert data['q0'][15, 1] == marker
            assert options['qtarget_sha256'] == target_hash
            return dict(rgb_gradient=rgb_grad), dict(loss=.5, rotation_indices=hidden, qtarget_sha256=target_hash), None

        ctrl.evaluate = eval_latent
        client.call.side_effect = worker
        ctrl.initialize_hidden_teacher(run_case.HIDDEN_NRDF_GROUPS['P2'], visible, hidden,
                                       torch.zeros((1, 3, 1024, 1024)))
        initial_target = ctrl.target.clone()
        moved, _ = ctrl(4, 951, origin, None)
        assert [event[0] for event in events] == ['target', 'direct forward', 'target', 'track', 'readout', 'readout']
        assert events[2][1] == events[3][1] == .25
        assert torch.equal(events[1][1], origin) and torch.equal(events[4][1], origin)
        assert torch.equal(events[5][1], moved) and not torch.equal(ctrl.target, initial_target)
        log = d0.read_json(ctrl.folder / 'step_004.json')['parallel_guidance']
        assert log['qtarget_sha256'] == validate_teacher(ctrl.folder, 5, hidden, recipe, 'pre_spatial')
        expected_loss = float(spatial_loss(origin[..., :1].expand(2, 3, 128, 128), ctrl.target))
        assert log['spatial_loss'] == expected_loss and log['step_size'] == recipe.scale * .2
        assert log['direct_loss'] == .5 and log['line_search'] is False
        ctrl.expected_steps = 1
        ctrl.finish()
        complete = d0.read_json(ctrl.folder / 'complete.json')
        assert complete['joint_updates'] == complete['nrdf_teacher_calls'] == 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--pose2d-reference', type=Path)
    source.add_argument('--teachers', type=Path)
    parser.add_argument('--hidden-reference', type=Path)
    args = parser.parse_args()
    local = d0.PROJECT.parent / 'agent/tmp'
    fixture = d0.PROJECT.parent / 'inputs/d0-pose2d/historical_d0.json' if local.is_dir() else d0.PROJECT.parent / 'historical_d0.json'
    historical = d0.read_json(fixture)
    scratch = local if local.is_dir() else Path(os.environ['TMPDIR'])
    torch.set_num_threads(1)
    test_recipes()
    test_schedule_and_update()
    with tempfile.TemporaryDirectory(dir=scratch, prefix='sx_pose2d_cpu_') as folder:
        folder = Path(folder)
        test_registration(folder)
        test_heads(folder)
        test_spatial_scaling(folder / 'spatial')
        with patch('resource_guard.check'):
            test_engine(folder / 'sx')
            (folder / 'r2').mkdir()
            test_r2_joint(folder / 'r2')
    if args.pose2d_reference or args.teachers:
        test_archived_hashes(args.pose2d_reference, args.teachers, historical)
    if args.hidden_reference:
        if not (args.pose2d_reference or args.teachers):
            parser.error('--hidden-reference also requires --pose2d-reference or --teachers')
        validate_hidden_reference(args.hidden_reference, args.pose2d_reference or args.teachers.parent, historical)
    print('ALL PASSED')


if __name__ == '__main__':
    main()
