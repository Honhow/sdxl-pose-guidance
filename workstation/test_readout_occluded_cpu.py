"""CPU acceptance for the occluded readout study. No checkpoints are loaded.

Run with the readout_sdxl Python. --stdlib-only runs the CLI and queue tests.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import types
from unittest.mock import patch

from test_split_spatial_cpu import HERE, ROOT, functions, load, plan, scheduler_tests


B0_FINAL_GROUPS = ('R1b_b0final', 'R2b_b0final', 'D1b_b0final')


def stdlib_tests(folder):
    case = load(ROOT / 'project/run_case.py', 'readout_occluded_case')
    manifest_path = ROOT / 'inputs/readout-occluded/cases.json'
    manifest = json.loads((manifest_path if manifest_path.is_file() else ROOT / 'cases.json').read_text())
    assert manifest['readout_occluded_groups'] == list(case.READOUT_OCCLUDED_GROUPS)
    assert len(manifest['cases']) * len(case.SEEDS) * len(case.READOUT_OCCLUDED_GROUPS) == 48
    assert manifest['run_after_by_host'] == {
        'ws1auto': 't4_teacher_oracle_20261119_141448_ws1',
        'ws2auto': 'split_spatial_20261119_125641_ws2',
    }
    assert manifest['run_after'] in manifest['run_after_by_host'].values()
    assert set(manifest['t4_teacher_source'].values()) == {'input'}
    options = ['--visible-pose-file', 'visible', '--fixed-target-dir', 'targets', '--baseline-case', 'baseline']
    methods, steps, visible = plan(case, ['--readout-occluded-study', *options])
    assert not visible and [entry[1] for entry in methods] == [
        'spatial', 'spatial', 'direct_nrdf', 'direct_nrdf', 'nrdf_only', 'nrdf_only']
    assert set(steps.values()) == {(1, 2, 4, 7, 11, 16, 22, 29, 37, 46)}
    groups = manifest['readout_occluded_groups']
    for name in manifest['cases']:
        sources = case.readout_occluded_teacher_sources(groups, manifest['t4_teacher_source'][name])
        assert sources == {label: 'b0_final' if label in B0_FINAL_GROUPS else 'input' for label in groups}
    assert case.readout_occluded_teacher_sources(groups[:2], 'b0_step20') == {
        'R1_readout_occluded': 'b0_step20', 'R1b_b0final': 'b0_final'}
    targets = folder / 'prepared'
    inputs = folder / 'package_inputs'
    inputs.mkdir()
    for seed in case.SEEDS:
        prepared = targets / f'seed{seed}'
        prepared.mkdir(parents=True)
        for source in set(sources.values()):
            for name in (f'target_{source}.png', f'target_{source}.json', f'teacher_{source}.npz'):
                (prepared / name).write_bytes(f'{seed}/{name}'.encode())
    copied = case.stage_readout_occluded_targets(targets, inputs, sources)
    for label, source in sources.items():
        for seed in case.SEEDS:
            raster, archive = copied[source, seed]
            assert raster.read_bytes() == f'{seed}/target_{source}.png'.encode(), label
            assert archive.read_bytes() == f'{seed}/teacher_{source}.npz'.encode(), label
    for label in ('R2b_b0final', 'D1b_b0final'):
        selected = case.readout_occluded_teacher_sources([label], 'input')
        assert selected == {label: 'b0_final'}
        assert case.required_readout_occluded_sources(selected) == ['b0_final', 'input']
    backup = ROOT / '_backup_before_20261119_readout_occluded/project/run_case.py'
    for mode, groups in (('--t4-study', case.T4_GROUPS), ('--split-spatial-study', case.SPLIT_SPATIAL_GROUPS)):
        args = [mode, *options, '--t4-teacher-source', 'input']
        legacy, _, visible = plan(case, args)
        assert visible and [entry[0] for entry in legacy] == list(groups)
        if backup.is_file():
            old = load(backup, 'pre_readout_occluded_case')
            assert plan(case, args) == plan(old, args)
    scheduler_tests(folder)
    print('PASS six groups, 48 trajectories, three B0-final groups and three input groups, unchanged T4 and split plans')
    return case


def numeric_tests(folder, case):
    import numpy as np
    import torch
    import torch.nn.functional as F
    from PIL import Image

    torch.set_num_threads(1)

    names = ('spatial_region_masks', 'spatial_loss', 'occluded_spatial_loss')
    math = functions(ROOT / 'project/runtime/model.py', names, dict(torch=torch, F=F))
    model = types.ModuleType('model')
    for name in names:
        setattr(model, name, math[name])
    mask = torch.zeros(1, 1, 1024, 1024)
    mask[:, :, 21:810, 19:607] = 1
    outside, hidden = model.spatial_region_masks(mask)
    assert torch.equal(hidden, mask.bool().reshape(1, 1, 128, 8, 128, 8).any(5).any(3))
    torch.manual_seed(123)
    target = torch.rand(1, 3, 128, 128)
    readout = torch.rand(2, 3, 128, 128, requires_grad=True)
    altered = torch.where(outside, torch.full_like(readout, float('nan')), readout.detach()).requires_grad_()
    loss = model.occluded_spatial_loss(readout, target, hidden)
    changed = model.occluded_spatial_loss(altered, target, hidden)
    expected = (readout - target).square()[:, :, hidden[0, 0]].mean((1, 2)).sum()
    torch.testing.assert_close(loss, expected)
    g = torch.autograd.grad(loss, readout)[0]
    changed_gradient = torch.autograd.grad(changed, altered)[0]
    assert torch.equal(loss, changed) and torch.equal(g, changed_gradient)
    assert not g.masked_select(outside.expand_as(g)).any()
    print('PASS exact outside-mask loss/gradient invariance and per-branch hidden RGB mean')

    model.forward = lambda *args, **kwargs: None
    resources = types.ModuleType('resource_guard')
    resources.check = lambda: None
    with patch.dict(sys.modules, {'model': model, 'resource_guard': resources}):
        engine = load(ROOT / 'project/runtime/engine.py', 'readout_occluded_engine')
        update = load(ROOT / 'project/runtime/spatial_update.py', 'readout_occluded_update')
        update.install(engine.Controller)
        from hybrik_service import Service

        qtarget = np.tile(np.array([1., 0., 0., 0.], np.float32), (21, 1))
        qtarget[15] = [np.cos(.25), 0., 0., np.sin(.25)]
        q24 = np.tile(np.array([1., 0., 0., 0.], np.float32), (24, 1))
        uv = np.tile(np.array([1., 1.], np.float32), (24, 1))
        uv[18] = (3., 3.)
        fixture = dict(q24=q24, q0=q24[1:22], qtarget=qtarget, uv0=uv, uvtarget=uv,
                       root=np.zeros(3), focal=np.ones(2), principal=np.zeros(2), beta=np.zeros(10),
                       hybrik_maxvals=np.ones(29), joints3d_hybrik=np.zeros((24, 3)),
                       joints3d_teacher=np.zeros((24, 3)), known_smpl_indices=np.array([], dtype=int),
                       known_anchors_px=np.empty((0, 2)))
        targets = folder / 'numeric_prepared'
        inputs = folder / 'numeric_package_inputs'
        inputs.mkdir()
        teacher_by_source = {}
        b0_uv = np.tile(uv[0], (24, 1))  # No occluded joints in this teacher projection.
        pixel_by_source = {'input': 0, 'b0_final': 160}
        for seed in case.SEEDS:
            prepared = targets / f'seed{seed}'
            prepared.mkdir(parents=True)
            for source, half_angle in (('input', .25), ('b0_final', .40)):
                half_angle += (seed - 100) * .02
                teacher_q = q24[1:22].copy()
                teacher_q[15] = [np.cos(half_angle), 0., 0., np.sin(half_angle)]
                teacher_by_source[source, seed] = teacher_q
                png = prepared / f'target_{source}.png'
                Image.new('RGB', (128, 128), (pixel_by_source[source],) * 3).save(png)
                png.with_suffix('.json').write_text(json.dumps(dict(source=source,seed=seed,
                    raster_sha256=case.sha(png),teacher=dict(raw_before=1.,raw_after=.8))))
                np.savez_compressed(prepared / f'teacher_{source}.npz',
                    **dict(fixture, qtarget=teacher_q, uv0=uv if source == 'input' else b0_uv))
        sources = case.readout_occluded_teacher_sources(case.READOUT_OCCLUDED_GROUPS, 'input')
        files = case.stage_readout_occluded_targets(targets, inputs, sources)
        teacher_info = dict(source_step=0, raw_before=1., raw_after=.8, accepted_teacher_steps=0)
        region = torch.zeros(1, 1, 8, 8)
        region[:, :, 2:6, 2:6] = 1
        hidden = F.interpolate(region, size=(128, 128)).bool()
        service = Service.__new__(Service)
        service.torch = torch

        def infer(rgb, adapter):
            # One tracked rotation depends on the masked image and one untracked
            # rotation depends on a different RGB channel.
            angles = torch.zeros(24)
            angles[16] = rgb[0, 2:6, 2:6].mean()
            angles[17] = rgb[1].mean()
            cos, sin = angles.cos(), angles.sin()
            ones, zeros = torch.ones_like(angles), torch.zeros_like(angles)
            matrices = torch.stack((cos, -sin, zeros, sin, cos, zeros, zeros, zeros, ones), -1)
            return types.SimpleNamespace(pred_theta_mats=matrices.reshape(24, 3, 3)), []

        service.infer = infer

        class Client:
            def __init__(self, teacher_path, qhash):
                self.requests = []
                self.teacher_path = teacher_path
                self.qhash = qhash

            def call(self, operation, rgb, **kwargs):
                self.requests.append(operation)
                if operation == 'target':
                    assert not kwargs['nrdf'] and not kwargs['render_target']
                    return dict(fixture, qtarget=fixture['q0']), teacher_info, None
                assert operation == 'track' and Path(kwargs['target']) == self.teacher_path
                assert kwargs['rotation_indices'] == [15] and kwargs['qtarget_sha256'] == self.qhash
                with np.load(kwargs['target'], allow_pickle=False) as archive:
                    pinned = {name: archive[name] for name in archive.files}
                arrays, info = service.tracking(rgb.detach()[0], pinned, backward=kwargs['backward'],
                    adapter=kwargs['adapter'], rotation_indices=kwargs['rotation_indices'],
                    qtarget_sha256=kwargs['qtarget_sha256'])
                if kwargs['backward']:
                    assert not arrays['rgb_gradient'][1:].any()
                return arrays, info, None

        def evaluate(value, t, sigma, need_rgb=False):
            rgb = value[:, :3]
            return value * .1, F.interpolate(rgb, size=(128, 128)).expand(2, -1, -1, -1), rgb if need_rgb else None

        with patch.object(torch.Tensor, 'cuda', lambda self: self):
            for label, group in case.READOUT_OCCLUDED_GROUPS.items():
                method, schedule, steps = (group[key] for key in ('method', 'schedule', 'steps'))
                source = 'b0_final' if label in B0_FINAL_GROUPS else 'input'
                seed = 101 if label == 'D1b_b0final' else 100
                teacher_path = inputs / f'teacher_{source}_seed{seed}.npz'
                expected_q = teacher_by_source[source, seed]
                qhash = hashlib.sha256(expected_q.tobytes()).hexdigest()
                scheduler = types.SimpleNamespace(step_index=0, sigmas=torch.ones(100))
                client = Client(teacher_path, qhash)
                ctrl = engine.Controller(types.SimpleNamespace(scheduler=scheduler), None,
                    types.SimpleNamespace(clear=lambda: None), {}, dict(mask=region.expand(2, -1, -1, -1)),
                    None, region, torch.full((1, 3, 128, 128), -.5), client, method, folder / label)
                ctrl.evaluate = evaluate
                ctrl.expected_steps = 100
                ctrl.guidance_timesteps = {1001 - 10*s for s in steps}
                ctrl.spatial_optimizer, ctrl.spatial_step_size, ctrl.spatial_schedule = 'rms', .02, schedule
                raster = case.configure_readout_occluded(ctrl, files, sources[label], seed, hidden)
                assert raster == files[source, seed][0]
                assert np.array_equal(ctrl.input_teacher[0]['qtarget'], expected_q)
                if method != 'nrdf_only':
                    torch.testing.assert_close(ctrl.target[:, :, hidden[0, 0]],
                        torch.full_like(ctrl.target[:, :, hidden[0, 0]], pixel_by_source[source] / 255 - .5))
                if method != 'spatial':
                    assert not ctrl.frozen_teacher[0]['qtarget'].flags.writeable
                    pinned = json.loads((ctrl.folder / 'direct_input_teacher.json').read_text())
                    assert pinned['npz_sha256'] == case.sha(teacher_path)
                    assert pinned['qtarget_sha256'] == qhash and pinned['rotation_indices'] == [15]
                z = torch.zeros(1, 4, 8, 8)
                for i in range(100):
                    scheduler.step_index = i
                    with torch.no_grad():
                        z, _ = ctrl(i, torch.tensor(1001 - 10*(i+1)), z, None)
                ctrl.finish()
                completed = json.loads((ctrl.folder / 'complete.json').read_text())
                case.assert_nrdf_guidance(method, steps, completed, input_teacher=True)
                assert client.requests.count('target') == 100
                assert completed['spatial_updates'] == (0 if method == 'nrdf_only' else 10)
                assert [r['index']+1 for r in ctrl.rows if r['active']] == list(steps)
                with np.load(ctrl.folder / 'hybrik_targets.npz') as observations:
                    assert np.array_equal(observations['qtarget'], np.broadcast_to(expected_q, observations['qtarget'].shape))
                if method != 'spatial':
                    hashes = json.loads((ctrl.folder / 'direct_input_teacher_hashes.json').read_text())
                    assert hashes == [dict(step=i, qtarget_sha256=qhash) for i in range(1, 101)]
                    assert completed['direct_updates'] > 0
                else:
                    assert 'track' not in client.requests
                for step in steps:
                    info = json.loads((ctrl.folder / f'step_{step-1:03d}.json').read_text())
                    assert ('spatial_hidden_before' in info) == (method != 'nrdf_only')
                    assert 'spatial_visible_before' not in info
                    assert ('direct' in info) == (method != 'spatial')
                    assert set(info['update_alignment']) >= {'spatial_move_norm', 'nrdf_move_norm', 'displacement_cosine'}
                    if 'direct' in info:
                        assert info['direct']['qtarget_sha256'] == qhash
                        assert info['direct']['prior_after'] <= info['direct']['prior_before']
                if method == 'direct_nrdf':
                    assert any(row.get('displacement_cosine') is not None for row in ctrl.rows)
    print('PASS real Controller and tracking loss: same-seed teacher archive and hash for every Direct group, including R2b and D1b')


def main():
    directory = ROOT / 'agent/tmp'
    directory.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='readout_occluded_cpu_', dir=directory))
    case = stdlib_tests(folder)
    if '--stdlib-only' in sys.argv:
        print('STDLIB CHECKS PASSED')
        return
    numeric_tests(folder, case)
    print('ALL PASSED')


if __name__ == '__main__':
    main()
