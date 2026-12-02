"""Check the archived T4 input projection and fixed and moving CPU controller runs."""
import argparse
from contextlib import nullcontext
import hashlib
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

os.environ['CUDA_VISIBLE_DEVICES'] = ''

import numpy as np
from PIL import Image
import torch

from analyze_robust_hybrik import H3, T4A, projection_differences, step_rows
from analyze_t4 import PROJECT, npz
from prepare_robust_hybrik import validate_baseline, validate_robust_prepared
from prepare_t4_targets import read, sha
from engine import Controller
from hybrik_service import render_pose
from model import fixed_rgb_target
from run_case import (DEFAULT_ROBUST_GROUPS, H3_PROJECTION_GROUP, PROJECTION_GROUPS, ROBUST_HYBRIK_GROUPS,
                      SEEDS, T4_GROUPS, T4_PROJECTION_GROUP, configure_robust_hybrik, robust_group_protocol,
                      stage_robust_targets)
from spatial_update import install
from t4_geometry import pixels


def test_controller(folder, files, group, anchors, previews, reference):
    scheduler = SimpleNamespace(step_index=0, sigmas=torch.ones(100))
    mask = torch.zeros(1, 1, 2, 2)
    mask[..., 1, :] = 1
    ctrl = Controller(SimpleNamespace(scheduler=scheduler), None, SimpleNamespace(clear=lambda: None), {},
                      {'mask': mask}, None, mask, torch.zeros(1, 3, 128, 128), None, group['method'], folder)
    png = configure_robust_hybrik(ctrl, group, files, 100, *anchors)
    expected_tensor = fixed_rgb_target(png)
    torch.testing.assert_close(ctrl.target, expected_tensor, atol=0, rtol=0)
    assert ctrl.spatial_support is None and ctrl.spatial_blur_sigma == 0.
    ctrl.spatial_optimizer = 'rms'
    ctrl.spatial_step_size = .02
    ctrl.spatial_schedule = group['schedule']
    ctrl.record_hybrik_steps = ctrl.t4_study = True
    ctrl.probe_steps = set(group['guided_steps'])
    ctrl.guidance_timesteps = {1001 - 10 * step for step in ctrl.probe_steps}
    ctrl.expected_steps = 100
    ctrl.evaluate = lambda z, *args: (torch.zeros_like(z), z.mean().expand(2, 3, 128, 128), None)
    points = read(png.with_suffix('.json'))['teacher_points_px']

    def projected_points(step):
        offset = max(0, step - min(ctrl.probe_steps))
        return [None if point is None else [point[0] + offset, point[1]] for point in points]

    def observe(origin, t, sigma, nrdf):
        assert nrdf
        index = scheduler.step_index
        arrays = {k: v[index] for k, v in previews.items() if k != 'indices'}
        arrays['openposetarget'] = projected_points(index + 1)
        teacher = dict(raw_before=.1, raw_after=.05, accepted_teacher_steps=0)
        return None, arrays, teacher, None

    ctrl.target_for = observe
    z = torch.ones(1, 1, 2, 2)
    for i in range(100):
        scheduler.step_index = i
        step = i + 1
        moved, _ = ctrl(i, 1001 - 10 * step, z, None)
        torch.testing.assert_close(moved[~mask.bool()], z[~mask.bool()], atol=0, rtol=0)
        assert (not torch.equal(moved, z)) == (step in ctrl.probe_steps)
        z = moved
        if step <= min(ctrl.probe_steps):
            assert (folder / 'guidance_target' / f'step_{i:03d}.png').read_bytes() == png.read_bytes()
        if step in ctrl.probe_steps:
            archived = read(reference / f'step_{i:03d}.json')
            current = read(folder / f'step_{i:03d}.json')
            for key in ('spatial_optimizer', 'spatial_schedule', 'spatial_step_size',
                        'spatial_loss_mode', 'spatial_blur_sigma', 'optimizer_steps'):
                assert current[key] == archived[key], (step, key, current[key], archived[key])
    ctrl.finish()
    assert sha(png) == group['initial_target_sha256']['100']
    observed = read(folder / 'complete.json')
    assert observed['spatial_updates'] == 10 and observed['direct_updates'] == 0
    if group['moving_spatial']:
        trace = read(folder / 'moving_spatial_target_hashes.json')
        assert trace[0] == dict(step=0, source_step=0, sha256=sha(png))
        assert [entry['step'] for entry in trace[1:]] == group['guided_steps']
        assert observed['nrdf_guidance_steps'] == group['guided_steps']
        for entry in trace[1:]:
            step = entry['step']
            target = folder / 'guidance_target' / f'step_{step-1:03d}.png'
            assert entry == dict(step=step, source_step=step, sha256=sha(target))
            with Image.open(target) as image:
                expected = np.rint(render_pose(projected_points(step)) * 255).astype(np.uint8)
                np.testing.assert_array_equal(np.asarray(image), expected)
        assert trace[2]['sha256'] != trace[1]['sha256']
    else:
        fingerprint = hashlib.sha256(expected_tensor.contiguous().numpy().tobytes()).hexdigest()
        assert read(folder / 'fixed_target_hashes.json') == [
            dict(step=step, sha256=fingerprint) for step in range(1, 101)]
        assert observed['nrdf_guidance_steps'] == []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    root = parser.parse_args().batch.resolve()
    manifest = read(root / 'cases.json')
    assert manifest['robust_hybrik_groups'] == list(PROJECTION_GROUPS) and len(manifest['cases']) == 3
    assert set(PROJECTION_GROUPS).isdisjoint(DEFAULT_ROBUST_GROUPS)
    config = ROBUST_HYBRIK_GROUPS[T4_PROJECTION_GROUP]
    assert (config['method'], config['schedule'], config['guided_steps']) == T4_GROUPS[T4A][:3]
    assert config['direct_gate'] is None and not config['moving_spatial']
    moving = ROBUST_HYBRIK_GROUPS[H3_PROJECTION_GROUP]
    assert moving == dict(ROBUST_HYBRIK_GROUPS[H3], teacher_source='projection')
    torch.set_num_threads(1)
    install(Controller)
    temp = PROJECT.parent / 'agent/tmp'
    temp.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix='t4_projection_cpu_', dir=temp) as directory:
        for index, case in enumerate(manifest['cases']):
            validate_baseline(root, case)
            targets = validate_robust_prepared(root, case)
            inputs = Path(directory) / str(index)
            inputs.mkdir()
            files, t4a_hashes = stage_robust_targets(targets, inputs, (config, moving))
            group = robust_group_protocol(T4_PROJECTION_GROUP, files)
            moving_group = robust_group_protocol(H3_PROJECTION_GROUP, files)
            assert moving_group == dict(group, moving_spatial=True)
            flat = case.replace('/', '_')
            h3 = root / 'reference_h3' / flat
            h3_study = read(h3 / 'protocol.json')['robust_hybrik_study']
            anchors = (pixels(read(targets / 'visible_pose_hybrik.json')['points']),
                       read(targets / 'consensus_hybrik.json')['visible_points_px'])
            for seed in SEEDS:
                original, _ = files['input', seed]
                png, teacher = files['projection', seed]
                target = read(original.with_suffix('.json'))
                assert sha(original) == t4a_hashes[str(seed)]
                # This is the T4a preparation expression, with identical points as input.
                raster = np.rint(render_pose(target['teacher_points_px']) * 255).astype(np.uint8)
                comparison = inputs / 't4a_same_points.png'
                Image.fromarray(raster).save(comparison)
                assert png.read_bytes() == comparison.read_bytes()
                assert sha(png) != sha(original)
                _, distances = projection_differences(case, seed, targets / f'seed{seed}/target_input.json', png, teacher)
                assert distances['matched_joints'] > 0 and distances['max_px'] > 0
                tag = f'{H3}_seed{seed}'
                rows, _ = step_rows(h3, tag, targets / f'seed{seed}', case, H3, seed,
                                    manifest['reference_batch'], anchors, h3_study)
                assert len(rows) == 100
            if index == 0:
                h3_reference = h3 / 'observations' / f'{H3}_seed100'
                t4a_reference = root / 'reference_t4a' / flat / 'observations' / f'{T4A}_seed100'
                previews = npz(h3_reference / 'hybrik_steps.npz')
                # CUDA pinned memory is unnecessary for the synthetic CPU forward.
                with patch('torch.autograd.graph.save_on_cpu', return_value=nullcontext()):
                    test_controller(inputs / 'fixed', files, group, anchors, previews, t4a_reference)
                    with patch('t4_geometry.stitch', side_effect=AssertionError('H3p called stitch')) as stitch:
                        test_controller(inputs / 'moving', files, moving_group, anchors, previews, h3_reference)
                        stitch.assert_not_called()
    print('ALL PASSED')


if __name__ == '__main__':
    main()
