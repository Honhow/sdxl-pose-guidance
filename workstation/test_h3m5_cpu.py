"""Check H3m5 window selection and its use by the Spatial controller."""

from math import cos, radians, sin
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE / 'project' if (HERE / 'project').is_dir() else HERE.parent / 'project'
sys.path.insert(0, str(PROJECT / 'runtime'))
from rotation_window import medoid, preview_request


def check_window_selection():
    def pose(step):
        angle = (-170, -170, -170, -170, -170, 0, 10, 20, 120, 30)[step - 1]
        phase = radians(angle) / 2
        quaternion = [cos(phase), sin(phase), 0., 0.]
        if step == 8:  # q and -q represent the same rotation.
            quaternion = [-value for value in quaternion]
        return [quaternion, [cos(step / 40), 0., sin(step / 40), 0.]] + [[1., 0., 0., 0.]] * 19

    history = [dict(index=step - 1, q0=pose(step)) for step in range(1, 10)]
    scoped = preview_request(10, history, [1, 3])
    assert scoped['steps'] == [6, 7, 8, 9, 10]
    assert scoped['previous_q0'] == [pose(step) for step in range(6, 10)]
    combined, selected = medoid(scoped['steps'], [*scoped['previous_q0'], pose(10)], scoped['smpl_joint_indices'])
    assert selected == {'1': 8, '3': 10}
    assert combined[:2] == [pose(8)[0], pose(10)[1]] and combined[2:] == pose(10)[2:]
    assert preview_request(10, history[5:], [1, 3]) == scoped
    try:
        preview_request(10, history[:-1], [1])
    except ValueError:
        pass
    else:
        raise AssertionError('A missing step passed the window check')


def check_window_controller(folder, case, anchors, reference):
    from contextlib import nullcontext
    from hashlib import sha256
    from types import SimpleNamespace
    from unittest.mock import patch

    import numpy as np
    import torch

    from analyze_robust_hybrik import verify_trace
    from analyze_t4 import npz
    from engine import Controller
    from hybrik_service import Service
    from prepare_t4_targets import read
    from run_case import H3M5_GROUP, configure_robust_hybrik, robust_group_protocol, robust_teacher_identity
    from torch_geometry import fk, project, qmat

    check_window_selection()
    group = robust_group_protocol(H3M5_GROUP, {}, [list(edge) for edge in case['bones']])
    scheduler = SimpleNamespace(step_index=0, sigmas=torch.ones(100))
    mask = torch.zeros(1, 1, 2, 2)
    mask[..., 1, :] = 1
    ctrl = Controller(SimpleNamespace(scheduler=scheduler), None, SimpleNamespace(clear=lambda: None), {},
                      {'mask': mask}, None, mask, torch.zeros(1, 3, 128, 128), None, 'spatial', folder)
    assert configure_robust_hybrik(ctrl, group, {}, 100, *anchors) is None
    assert not ctrl.moving_spatial_target_hashes and torch.all(ctrl.target == -.5)
    ctrl.spatial_optimizer = 'rms'
    ctrl.spatial_step_size = .02
    ctrl.spatial_schedule = group['schedule']
    ctrl.record_hybrik_steps = ctrl.t4_study = True
    ctrl.probe_steps = set(group['guided_steps'])
    ctrl.guidance_timesteps = {1001 - 10 * step for step in ctrl.probe_steps}
    ctrl.expected_steps = 100
    ctrl.evaluate = lambda z, *args: (torch.zeros_like(z), z.mean().expand(2, 3, 128, 128), None)

    previews = npz(reference / 'hybrik_steps.npz')
    calls, fits = [], []
    service = Service.__new__(Service)
    geometry = {key: torch.tensor(value, dtype=torch.float32) for key, value in case['geometry'].items()}
    geometry['points'] = project(fk(geometry['rest'], qmat(geometry['q24'])),
                                 geometry['root'], geometry['focal'], geometry['principal'])

    def observe(origin, timestep, sigma, nrdf, *, rotation_window=None):
        index = scheduler.step_index
        step = index + 1
        calls.append(step)
        assert nrdf == (step in ctrl.probe_steps) == (rotation_window is not None)
        raw = {key: value[index] for key, value in previews.items() if key != 'indices'}
        raw['openpose0'] = case['raw']
        if not nrdf:
            raw['qtarget'] = raw['q0']
            return None, raw, {}, None
        correct = list(range(step - 4, step + 1))
        assert rotation_window['steps'] == correct
        np.testing.assert_array_equal(rotation_window['previous_q0'], previews['q0'][step-5:step-1])
        geo = dict(geometry, q24=torch.from_numpy(raw['q24']))

        def fit(candidate, maxvals, diagnostics, project_nrdf, joints3d, pose, raster):
            fits.append((step, project_nrdf))
            for key in ('rest', 'root', 'focal', 'principal', 'beta'):
                assert candidate[key] is geo[key]
            arrays = dict(raw, q0=candidate['q24'][1:22].numpy(), qtarget=candidate['q24'][1:22].numpy(),
                          openposetarget=case['raw'])
            if project_nrdf:
                expected, _ = medoid(correct, previews['q0'][step-5:step], rotation_window['smpl_joint_indices'])
                np.testing.assert_array_equal(arrays['q0'], np.asarray(expected, np.float32))
            return arrays, dict(raw_before=.2, raw_after=.1, accepted_teacher_steps=int(project_nrdf))

        with patch.object(service, 'fit_target', side_effect=fit):
            arrays, info = service.fit_preview_window(geo, None, {}, rotation_window, True)
        np.testing.assert_array_equal(arrays['q0'], raw['q0'])
        return None, arrays, info, None

    ctrl.target_for = observe
    z = torch.ones(1, 1, 2, 2)
    with patch('torch.autograd.graph.save_on_cpu', return_value=nullcontext()):
        for i in range(100):
            scheduler.step_index = i
            step = i + 1
            moved, _ = ctrl(i, 1001 - 10 * step, z, None)
            torch.testing.assert_close(moved[~mask.bool()], z[~mask.bool()], atol=0, rtol=0)
            assert (not torch.equal(moved, z)) == (step in ctrl.probe_steps)
            z = moved
    ctrl.finish()
    assert calls == list(range(1, 51))
    assert fits == [(step, nrdf) for step in group['guided_steps'] for nrdf in (False, True)]
    trace = read(folder / 'moving_spatial_target_hashes.json')
    assert [row['step'] for row in trace] == group['guided_steps'] and trace[1]['source_steps'] == [6, 7, 8, 9, 10]
    observed = read(folder / 'complete.json')
    assert observed['spatial_updates'] == observed['nrdf_teacher_calls'] == 10 and observed['direct_updates'] == 0
    assert trace[1]['projection_input_q0_sha256'] == sha256(npz(folder / 'hybrik_targets.npz')['qtarget'][1].tobytes()).hexdigest()
    steps = [read(folder / f'step_{i:03d}.json') for i in range(100)]
    decisions = [step['hybrik_consistency'] for step in steps[:50]]
    rows = [dict(step=i+1) for i in range(100)]
    run = dict(label=H3M5_GROUP, method='spatial', active_guidance_steps=group['guided_steps'],
               initial_target_sha256=None, fixed_target_sha256=None, observed=observed,
               direct_attempted_steps=[], direct_skipped_steps=[],
               trusted_fraction=sum(row['trusted'] for row in decisions) / len(decisions),
               consensus_trusted_fraction=sum(row['consensus_trusted'] for row in decisions) / len(decisions),
               **robust_teacher_identity(group, 100))
    verify_trace(folder, run, None, None, dict(groups={H3M5_GROUP: group}, trust_threshold_px=30.),
                 100, dict.fromkeys(calls, case['raw']), anchors, rows)


if __name__ == '__main__':
    check_window_selection()
    print('H3m5 WINDOW CHECKS PASSED')
