"""Exercise the real NRDF fitting and teacher handoff on CPU with synthetic HybrIK geometry."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

os.environ['CUDA_VISIBLE_DEVICES'] = ''

import numpy as np
from PIL import Image, ImageFont
import torch

from analyze_hidden_nrdf import bytes_sha, teacher_trace, validate_references
from analyze_t4 import PROJECT, npz
from engine import Controller, frozen_rotation_joints
from hybrik_service import Service
from prepare_t4_targets import read
from run_case import DEFAULT_ROBUST_GROUPS, EVERY5, HIDDEN_NRDF_GROUPS, ROBUST_DIRECT, ROBUST_HYBRIK_GROUPS
from torch_geometry import fk, project, qmat


def geometry(marker):
    generator = torch.Generator().manual_seed(501)
    q24 = torch.randn((24, 4), generator=generator) * .13
    q24[:, 0] = 1
    q24[:, 1] += marker
    q24 = torch.nn.functional.normalize(q24, dim=-1)
    q24[3, 3] = -0.0
    rest = torch.rand((24, 3), generator=generator) * (.6 + marker)
    root = torch.tensor([marker, 0., 3.])
    focal = torch.tensor([800., 800. + 20 * marker])
    principal = torch.tensor([512., 512. + marker])
    beta = torch.full((10,), marker)
    return dict(q24=q24, rest=rest, root=root, focal=focal, principal=principal, beta=beta,
                points=project(fk(rest, qmat(q24)), root, focal, principal))


def service_for(geometry_for_projection, mask, points):
    service = Service.__new__(Service)
    service.torch = torch
    service.mask = mask
    service.visible_input_only = True
    service.original_points = points
    service.nrdf = lambda q: .5 + q[..., 1].square().mean()
    service.openpose_points = lambda geo, uv, native=None: uv[:18].detach().numpy()
    service.model = SimpleNamespace(smpl=lambda pose_axis_angle, **_: SimpleNamespace(
        joints=fk(geometry_for_projection['rest'], qmat(pose_axis_angle.reshape(24, 4)))))
    return service


def same_bytes(a, b):
    assert a.shape == b.shape and a.dtype == b.dtype
    assert a.tobytes() == b.tobytes()


def check_fit(mask, points, hidden, legacy):
    start, preview = geometry(0.), geometry(.2)
    source = {key: value.numpy() for key, value in start.items() if key != 'points'}
    args = (preview, None, {}, True, False, True, True)
    fitter = service_for(preview, mask, points)
    old_arrays, old_info = legacy(fitter, *args) if legacy else fitter.fit_target(*args)
    current, info = fitter.fit_target(*args, free_rotations=None, stitch_from=None)
    assert current.keys() == old_arrays.keys() and info == old_info and info['accepted_teacher_steps'] > 0
    for key in current:
        same_bytes(current[key], old_arrays[key])
    visible = sorted(set(range(21)) - set(hidden))
    assert current['qtarget'][visible].tobytes() != current['q0'][visible].tobytes()
    for stitch_from in (None, source):
        smpl_geometry = start if stitch_from else preview
        arrays, info = service_for(smpl_geometry, mask, points).fit_target(
            *args, free_rotations=hidden, stitch_from=stitch_from)
        assert info['accepted_teacher_steps'] > 0
        same_bytes(arrays['q0'][hidden], preview['q24'].numpy()[1:22][hidden])
        same_bytes(arrays['qtarget'][visible], smpl_geometry['q24'].numpy()[1:22][visible])
        assert arrays['qtarget'][hidden].tobytes() != arrays['q0'][hidden].tobytes()
        full = [0, 22, 23]
        same_bytes(arrays['q24'][full], smpl_geometry['q24'].numpy()[full])
        for key in ('rest', 'root', 'focal', 'principal', 'beta'):
            same_bytes(arrays[key], smpl_geometry[key].numpy())
    locked, info = fitter.fit_target(*args, free_rotations=[])
    same_bytes(locked['q0'], locked['qtarget'])
    assert info['teacher_iterations'] == 0


def check_controller(root, label, mask, points, hidden):
    group = HIDDEN_NRDF_GROUPS[label]
    tag = f'{label}_seed100'
    folder = root / 'observations' / tag
    sequential = group['flow'] == 'sequential'
    events = []
    pixelmask = torch.from_numpy(mask)[None, None]
    input_rgb = torch.zeros((1, 3, 1024, 1024))

    def call(operation, rgb, **kwargs):
        assert operation == 'target' and kwargs['nrdf'] and kwargs['include_t4_points']
        assert not kwargs['render_target'] and not kwargs['use_fixed_shape']
        marker = float(rgb[0, 0][pixelmask[0, 0]][0])
        events.append(('teacher', marker))
        current = geometry(marker)
        archival = npz(Path(kwargs['stitch_from'])) if 'stitch_from' in kwargs else None
        model = service_for(geometry(0.) if archival else current, mask, points)
        arrays, meta = model.fit_target(current, None, {}, True, False, True, False,
                                        free_rotations=kwargs.get('free_rotations'), stitch_from=archival)
        return arrays, meta, None

    scheduler = SimpleNamespace(sigmas=torch.tensor([1.]), step_index=0)
    latent_mask = torch.tensor([[[[True, False]]]])
    ctrl = Controller(SimpleNamespace(scheduler=scheduler), None, {}, None, {'mask': latent_mask}, input_rgb,
                      pixelmask, torch.zeros((1, 3, 128, 128)), SimpleNamespace(call=call), 'direct_nrdf', folder)
    ctrl.initialize_hidden_teacher(group, points, hidden, input_rgb)
    ctrl.guidance_timesteps = set(EVERY5)
    ctrl.expected_steps = len(EVERY5) + 1
    ctrl.t4_study = False

    def evaluate(value, t, sigma, need_rgb=False):
        if need_rgb:
            return None, None, pixelmask.expand_as(input_rgb) * value[0, 0, 0, 0]
        return value, torch.zeros((2, 3, 128, 128)), None

    def spatial(value, t, sigma, raster):
        arrays, info, _ = ctrl.hidden_teacher
        events.append(('spatial', info['source_step'], bytes_sha(arrays['qtarget'])))
        assert raster is ctrl.target
        return value + latent_mask * .125, dict(spatial_before=2., spatial_after=1.)

    def direct(value, t, sigma, arrays, path, check, keep):
        options = ctrl.direct_tracking_options()
        same_bytes(npz(path)['qtarget'], arrays['qtarget'])
        events.append(('direct', float(value[0, 0, 0, 0]), options['qtarget_sha256']))
        assert options['rotation_indices'] == hidden
        return value + latent_mask * .25, dict(rgb_gradient=options, fd=[], gradient_norm=1.,
                                               accepted=True, lr=.02, trials=[], before=1., after=.5)

    ctrl.evaluate, ctrl.spatial_step, ctrl._direct_once = evaluate, spatial, direct
    with patch('resource_guard.check'):
        value = torch.tensor([[[[.25, .0]]]])
        ctrl(0, 1, value, None)
        for step in EVERY5:
            moved, _ = ctrl(step - 1, step, value, None)
            assert moved[0, 0, 0].tolist() == [.625, 0.]
    ctrl.finish()
    assert events[0] == ('teacher', 0.)
    trace = teacher_trace(folder, label, hidden, [(5, 6)])
    for k, step in enumerate(EVERY5):
        order = events[1 + 3*k:4 + 3*k]
        spatial_event = ('spatial', step - 5 if sequential else step,
                         trace[k if sequential else k+1]['qtarget_sha256'])
        teacher_event = ('teacher', .375 if sequential else .25)
        direct_event = ('direct', .375, trace[k+1]['qtarget_sha256'])
        assert order == ([spatial_event, teacher_event, direct_event] if sequential else
                         [teacher_event, spatial_event, direct_event])
        with Image.open(folder / 'hidden_teachers' / f'step_{step:03d}.png') as preview:
            pixels = np.asarray(preview)
            assert np.all(pixels[mask] == (96 if sequential else 64))
            assert not pixels[~mask].any()
    complete = read(folder / 'complete.json')
    assert complete['nrdf_guidance_steps'] == list(EVERY5) and complete['direct_updates'] == len(EVERY5)
    if label == 'S2':
        import evaluate_uncorrected as evaluator

        frames = root / 'frames' / tag
        frames.mkdir(parents=True)
        for step in EVERY5:
            index = step - 1
            shutil.copyfile(folder / 'spatial_readout' / f'step_{index:03d}.png', frames / f'readout_{index:03d}.png')
        with patch.object(evaluator, 'ROOT', root), patch.object(evaluator, 'font', lambda _: ImageFont.load_default()):
            gif = evaluator.teacher_gif(tag, label, (0, 0, 1024, 1024))
        with Image.open(gif) as image:
            assert image.n_frames == len(EVERY5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    assert tuple(HIDDEN_NRDF_GROUPS) == ('P0', 'P1', 'P2', 'S0', 'S1', 'S2')
    assert not (set(HIDDEN_NRDF_GROUPS) & set(DEFAULT_ROBUST_GROUPS))
    for label, group in HIDDEN_NRDF_GROUPS.items():
        assert {k: v for k, v in group.items() if k not in ('flow', 'teacher_rule')} == dict(ROBUST_DIRECT, moving_spatial=True)
        assert group == ROBUST_HYBRIK_GROUPS[label]
    baseline = PROJECT.parent / '_backup_before_20261126_hidden_nrdf/project/runtime/hybrik_service.py'
    legacy = None
    if baseline.is_file():
        spec = importlib.util.spec_from_file_location('previous_hybrik_service', baseline)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        legacy = module.Service.fit_target
    initial = geometry(0.)['points'].numpy()
    mask = np.zeros((1024, 1024), dtype=bool)
    x, y = np.rint(initial[20]).astype(int)
    mask[y, x] = True
    points = initial[:18].tolist()
    points[6] = None
    hidden = frozen_rotation_joints(initial, mask, fallback=False)
    assert hidden == [17]
    check_fit(mask, points, hidden, legacy)
    scratch = (args.batch or PROJECT.parent) / 'agent/tmp'
    scratch.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix='hidden_nrdf_cpu_', dir=scratch) as directory:
        for label in HIDDEN_NRDF_GROUPS:
            check_controller(Path(directory) / label, label, mask, points, hidden)
    if args.batch:
        manifest = read(args.batch / 'cases.json')
        assert len(manifest['cases']) == 3 and manifest['robust_hybrik_groups'] == list(HIDDEN_NRDF_GROUPS)
        for case in manifest['cases']:
            validate_references(args.batch, case)
    print('ALL PASSED')


if __name__ == '__main__':
    main()
