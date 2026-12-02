"""CPU integration checks for the real Controller; only numpy + torch are required.

Run from any directory: python /path/to/test_washout_cpu.py
Keep project/ beside workstation/, or copy this script beside a deployed project/.
Keep analyze_washout.py and analyze_dose.py alongside this script as well.
No model assets, CUDA, Pillow, diffusers, or HybrIK installation are used. Model
inference and image I/O are substitutes; Controller/analysis logic is real.
Artifacts are retained in agent/tmp/washout_cpu_<unique>/ beneath the project.
"""
from pathlib import Path
import contextlib
import csv
import io
import importlib.machinery
import json
import math
import os
import random
import struct
import sys
import tempfile
import traceback
import types
import zlib

os.environ['CUDA_VISIBLE_DEVICES'] = ''
import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if (HERE.parent / 'project/runtime/engine.py').is_file() else HERE
if not (ROOT / 'project/runtime/engine.py').is_file():
    raise SystemExit('FAIL: copy project/ next to workstation/ or next to this script')
sys.path[:0] = [str(ROOT / 'project/runtime'), str(HERE)]


def png_chunk(tag, data):
    return struct.pack('!I', len(data)) + tag + data + struct.pack('!I', zlib.crc32(tag + data))


class ArrayImage:
    """Small PNG sink/source replacing only Pillow I/O, not observation logic."""
    def __init__(self, data):
        self.data = np.asarray(data, dtype=np.uint8)

    def save(self, path):
        data = self.data
        height, width = data.shape[:2]
        color = 0 if data.ndim == 2 else 2
        raw = b''.join(b'\0' + row.tobytes() for row in data)
        Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' +
            png_chunk(b'IHDR', struct.pack('!IIBBBBB', width, height, 8, color, 0, 0, 0)) +
            png_chunk(b'IDAT', zlib.compress(raw)) + png_chunk(b'IEND', b''))

    def convert(self, mode):
        assert mode == 'L' and self.data.ndim == 2
        return self

    def __array__(self, dtype=None, copy=None):
        return np.array(self.data, dtype=dtype, copy=True)


def open_png(path):
    data = Path(path).read_bytes()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    width, height, depth, color, *_ = struct.unpack('!IIBBBBB', data[16:29])
    assert depth == 8 and color == 0
    offset, compressed = 8, b''
    while offset < len(data):
        length = struct.unpack('!I', data[offset:offset+4])[0]
        if data[offset+4:offset+8] == b'IDAT':
            compressed += data[offset+8:offset+8+length]
        offset += length + 12
    raw = np.frombuffer(zlib.decompress(compressed), np.uint8).reshape(height, width+1)
    assert not raw[:, 0].any()
    return ArrayImage(raw[:, 1:])


class EulerDiscreteScheduler:
    """Deterministic epsilon Euler contract, with the live step-index lifecycle."""
    def __init__(self):
        self.sigmas = torch.linspace(1., 0., 101)
        self.timesteps = torch.arange(100., 0., -1)
        self.step_index = 0
        self.config = types.SimpleNamespace(prediction_type='epsilon')

    def scale_model_input(self, value, timestep):
        return value / (self.sigmas[self.step_index].square() + 1).sqrt()

    def step(self, eps, timestep, value, s_churn=0):
        assert s_churn == 0 and timestep == self.timesteps[self.step_index]
        delta = self.sigmas[self.step_index+1] - self.sigmas[self.step_index]
        result = value + delta * eps
        self.step_index += 1
        return types.SimpleNamespace(prev_sample=result)


class Hooks:
    def __init__(self):
        self.values = {}

    def clear(self):
        self.values.clear()


class UNet:
    def __call__(self, value, timestep):
        return value * .1 + .001


class VAE:
    config = types.SimpleNamespace(scaling_factor=1.)

    def decode(self, value, return_dict=False):
        return (value[:, :3] * .5,)


def forward(pipe, value, timestep, mask, masked, context, extra, hooks, head, use_emb=True):
    hooks.values['captured'] = value
    eps = pipe.unet(pipe.scheduler.scale_model_input(value, timestep), timestep)
    return eps, torch.cat((value[:, :3], value[:, :3]))


def spatial_loss(readout, target, support=None):
    return (readout - target).square().mean((1, 2, 3)).sum()


def substitute_module(name, **attributes):
    module = types.ModuleType(name)
    module.__spec__ = importlib.machinery.ModuleSpec(name, loader=None)
    module.__dict__.update(attributes)
    sys.modules[name] = module
    return module


# Isolate heavyweight imports and Pillow, retaining production engine + analysis.
image_module = substitute_module('PIL.Image', fromarray=ArrayImage, open=open_png, Image=ArrayImage)
substitute_module('PIL', Image=image_module, __path__=[])
substitute_module('model', forward=forward, spatial_loss=spatial_loss)
substitute_module('resource_guard', check=lambda: None)
substitute_module('monitoring', spatial_monitor=lambda *args: {})
from engine import Controller
import analyze_washout


class Client:
    def __init__(self):
        self.target_calls = 0
        self.target_arrays = None

    def call(self, operation, image, **options):
        # Verify observations restore all three RNGs, even if inference uses them.
        random.random(); np.random.random(); torch.rand(1)
        if operation == 'target':
            self.target_calls += 1
            q0 = np.tile(np.array([1., 0, 0, 0], np.float32), (21, 1))
            qt = q0.copy(); qt[:, 0] = math.cos(.1); qt[:, 1] = math.sin(.1)
            q24 = np.tile(np.array([1., 0, 0, 0], np.float32), (24, 1))
            arrays = dict(q0=q0, qtarget=qt, q24=q24,
                uv0=np.zeros((24, 2)), uvtarget=np.zeros((24, 2)),
                root=np.array([0., 0., 5.]), focal=np.array([1000., 1000.]),
                principal=np.ones(2), beta=np.zeros(10), hybrik_maxvals=np.ones(29),
                joints3d_hybrik=np.zeros((24, 3)), joints3d_teacher=np.ones((24, 3)),
                known_smpl_indices=np.array([0]), known_anchors_px=np.zeros((1, 2)),
                target_raster=np.full((2, 2, 3), .5, np.float32))
            self.target_arrays = arrays
            return arrays, dict(raw_before=1., raw_after=.5, accepted_teacher_steps=1), 'fixed_teacher'
        assert operation == 'track' and options['target'] == 'fixed_teacher'
        loss = (image - .25).square().mean()
        angle = float(image.detach().mean())
        q = np.tile([math.cos(angle/2), math.sin(angle/2), 0., 0.], (21, 1))
        arrays = dict(q=q)
        if options.get('backward'):
            arrays['rgb_gradient'] = (2 * (image.detach() - .25) / image.numel()).numpy()[0]
        return arrays, dict(loss=float(loss.detach()), rgb_fd_passed=True), ''


class ReportBias(Controller):
    """Simulate Direct/inference loss differences without changing its update."""
    def washout_measure(self, value, timestep, sigma, event, k, branch, **kwargs):
        if not hasattr(self, 'measured_latents'):
            self.measured_latents = {}
        self.measured_latents[event['s'], k, branch] = value.detach().numpy().tobytes()
        return super().washout_measure(value, timestep, sigma, event, k, branch, **kwargs)

    def _direct_once(self, *args, **kwargs):
        value, info = super()._direct_once(*args, **kwargs)
        for key in ('before', 'after'):
            info[key] *= 1 + self.report_bias
        return value, info


class NoUpdate(ReportBias):
    def spatial_step(self, origin, timestep, sigma, target):
        return origin, dict(spatial_before=0., spatial_after=0., spatial_lr=0.,
            spatial_gradient_norm=0., spatial_displacement_norm=0., gradient_mask_rms=0.)

    def _direct_once(self, origin, timestep, sigma, geometry, path, check, keep):
        _, _, rgb = self.evaluate(origin, timestep, sigma, True)
        _, info, _ = self.client.call('track', rgb, target=path, backward=False)
        loss = info['loss'] * (1 + self.report_bias)
        return origin, dict(rgb_gradient=info, fd=[], gradient_norm=0., accepted=False,
            lr=0., trials=[], before=loss, after=loss)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def run(out, name, inner=1, observe=True, horizon=True, no_update=False, bias=0., baseline=False, native_error=0.):
    random.seed(123); np.random.seed(123); torch.manual_seed(123)
    root = out / name
    case = root / 'outputs/stage1/ann_fixture_arm'
    label = 'B0_sdxl_baseline' if baseline else 'W1_direct_every5'
    folder = case / 'observations' / (label + '_seed100')
    pipe = types.SimpleNamespace(scheduler=EulerDiscreteScheduler(), unet=UNet(), vae=VAE())
    hooks, client = Hooks(), Client()
    common = dict(mask=torch.ones(2, 1, 2, 2), masked_image_latent=torch.zeros(2, 4, 2, 2),
        context=torch.zeros(2, 1), text_embeds=torch.zeros(2, 1), time_ids=torch.zeros(2, 1))
    cls = NoUpdate if no_update else ReportBias
    ctrl = cls(pipe, None, hooks, dict(use_emb=False), common, torch.zeros(1, 3, 2, 2),
        torch.ones(1, 1, 2, 2), torch.zeros(1, 3, 2, 2), client,
        'baseline' if baseline else 'direct_nrdf', folder)
    ctrl.direct_inner_steps = inner; ctrl.report_bias = bias
    ctrl.probe_steps = set(range(5, 51, 5)); ctrl.expected_steps = 100
    ctrl.guidance_timesteps = set() if baseline else {int(pipe.scheduler.timesteps[s-1]) for s in ctrl.probe_steps}
    ctrl.record_hybrik_steps = observe
    if horizon and not baseline:
        ctrl.washout_horizon = 5
    if baseline:
        ctrl.baseline_native_check_steps = {1, 50, 100}
    latent = torch.linspace(.1, .4, 16).reshape(1, 4, 2, 2)
    states, native_calls, live_origins = [], [], {}
    for index, timestep in enumerate(pipe.scheduler.timesteps):
        native = None
        if baseline and index+1 in ctrl.baseline_native_check_steps:
            native = forward(pipe, latent, timestep, None, None, None, None, hooks, None)[0] + native_error
            native_calls.append(index+1)
        before = latent.numpy().tobytes()
        live_origins[index+1] = before
        moved, eps = ctrl(index, timestep, latent, native)
        if baseline:
            assert moved.numpy().tobytes() == before, 'Baseline moved latent'
        latent = pipe.scheduler.step(eps, timestep, moved).prev_sample
        states.append(latent.numpy().tobytes())
        assert not hooks.values and pipe.scheduler.step_index == index+1
    ctrl.finish()
    assert not ctrl.washout_pending
    if observe:
        shapes = dict(q24=(100, 24, 4), q0=(100, 21, 4), qtarget=(100, 21, 4),
            uv0=(100, 24, 2), uvtarget=(100, 24, 2), root=(100, 3), focal=(100, 2),
            principal=(100, 2), beta=(100, 10), hybrik_maxvals=(100, 29),
            joints3d_hybrik=(100, 24, 3), joints3d_teacher=(100, 24, 3))
        with np.load(folder / 'hybrik_steps.npz', allow_pickle=False) as data:
            assert set(data.files) == {'indices', *shapes}
            assert data['indices'].tolist() == list(range(100))
            for field, shape in shapes.items():
                assert data[field].shape == shape, (field, data[field].shape)
                assert np.isfinite(data[field]).all()
        assert client.target_calls == (100 if baseline else 110)
    curves = []
    if horizon and not baseline:
        records = [json.loads(line) for line in (folder / 'washout.jsonl').read_text().splitlines()]
        assert len(records) == 120
        for row in records:
            assert {'s', 'k', 'branch', 'L', 'angle_deg', 'sigma', 'timestep'} <= row.keys()
        curves = analyze_washout.event_curves(records)
        assert len(curves) == 60 and curves[-1]['s'] == 50 and curves[-1]['k'] == 5
        summary = read_json(folder / 'washout_summary.json')
        assert len(summary['direct_checks']) == 10
        assert [row['retained'] for row in curves] == [row['retained'] for row in summary['curves']]
        for check in summary['direct_checks']:
            for branch, prior in (('pre', 'prior_before'), ('post', 'prior_after')):
                row = next(r for r in records if r['s'] == check['s'] and r['branch'] == branch)
                expected = abs(row['L']-row['direct_loss']) / max(abs(row['L']), abs(row['direct_loss']), 1e-12)
                assert row[branch+'_vs_direct_rel'] == expected == check[branch+'_vs_direct_rel']
                assert check[prior] == row['direct_loss']
        assert summary['check_failed'] == (bias > .01)
        if no_update:
            assert all(row['retained'] is None and row['L_cf'] == row['L_g'] for row in curves)
            for row in curves:
                s, k = row['s'], row['k']
                cf, guided = ('pre', 'post') if k == 0 else ('counterfactual', 'guided')
                assert ctrl.measured_latents[s, k, cf] == ctrl.measured_latents[s, k, guided]
        else:
            assert all(row['retained'] == 1. for row in curves if row['k'] == 0)
            for row in curves:
                assert row['retained'] == (row['L_cf']-row['L_g']) / (row['L_pre']-row['L_post'])
        for row in curves:
            if row['k'] > 0:
                assert ctrl.measured_latents[row['s'], row['k'], 'guided'] == live_origins[row['s']+row['k']], \
                    'Guided probe must run before the next guidance update, including k=5'
        # Real analyzer reads Controller output, including real analyze_case().
        inputs = case / 'package/inputs'; inputs.mkdir(parents=True)
        ArrayImage(np.full((2, 2), 255, np.uint8)).save(inputs / 'mask.png')
        (case / 'protocol.json').write_text(json.dumps(dict(case='ann_fixture/arm', washout_study=dict(horizon=5))))
        with contextlib.redirect_stdout(io.StringIO()):
            original_argv = sys.argv
            try:
                sys.argv = ['analyze_washout.py', str(root)]
                analyze_washout.main()
            finally:
                sys.argv = original_argv
        for filename, count in (('washout_curves.csv', 60), ('washout_groups.csv', 6), ('dose_trajectories.csv', 1)):
            with (root / 'analysis' / filename).open(newline='') as stream:
                assert len(list(csv.DictReader(stream))) == count, filename
    if baseline:
        assert native_calls == [1, 50, 100]
        checks = read_json(folder / 'baseline_native_check.json')
        assert [r['step'] for r in checks['checks']] == native_calls
        assert checks['check_failed'] == any(r['max_rel_diff'] > 1e-4 for r in checks['checks'])
        assert (checks['max_abs_diff'] > 0.) == (native_error > 0.)
    numpy_state = np.random.get_state()
    rng = (random.getstate(), (numpy_state[0], numpy_state[1].tobytes(), *numpy_state[2:]),
        torch.get_rng_state().numpy().tobytes())
    return states, rng, ctrl


def main():
    tmp = ROOT / 'agent/tmp'; tmp.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='washout_cpu_', dir=tmp))
    print('Artifacts:', out, flush=True)
    for inner in (1, 4):
        off = run(out, f'inner{inner}_off', inner=inner, observe=False, horizon=False)
        on = run(out, f'inner{inner}_on', inner=inner)
        assert off[:2] == on[:2], ('Probe changed latent bytes or RNG', inner)
        print('PASS probes preserve all 100 latent states and RNG; inner =', inner, flush=True)
    # Isolate washout on/off while keeping per-step recording enabled.
    recording = run(out, 'recording_without_washout', horizon=False)
    washout = run(out, 'recording_with_washout')
    assert recording[:2] == washout[:2], 'Washout changed live latent bytes or RNG'
    no_guidance = run(out, 'no_guidance', no_update=True)
    print('PASS no-update counterfactual equals guided at every k; zero denominator -> null', flush=True)
    # B1: small and large differences in both Direct loss reports, no interruption.
    for bias in (5e-7, .005, .05):
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            run(out, 'bias_' + str(bias), bias=bias)
        assert ('WARNING washout Direct mismatch' in log.getvalue()) == (bias > .01)
    print('PASS B1 differences recorded; only >1e-2 warns and flags; generation completes', flush=True)
    baseline = run(out, 'baseline', baseline=True)
    assert no_guidance[0] == baseline[0], 'No-update fixture must follow unguided Euler at all 100 steps'
    tiny = run(out, 'baseline_tiny_difference', baseline=True, native_error=1e-8)
    assert baseline[:2] == tiny[:2]
    assert not read_json(tiny[2].folder / 'baseline_native_check.json')['check_failed']
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        bad = run(out, 'baseline_mismatch', baseline=True, native_error=.01)
    assert baseline[:2] == bad[:2] and 'WARNING baseline native epsilon mismatch' in log.getvalue()
    assert read_json(bad[2].folder / 'baseline_native_check.json')['check_failed']
    print('PASS B0 1/50/100 checks record differences without changing latent or aborting', flush=True)
    # Explicit negative denominator and known numerical curve independent of updates.
    assert analyze_washout.retention(1., 2., 3., 2.) is None
    assert analyze_washout.retention(2., 1., 4., 3.5) == .5
    assert analyze_washout.retention(2., 1., 2., 1.) == 1.
    ctrl = baseline[2]; scheduler = ctrl.pipe.scheduler
    random_state = random.getstate(); numpy_state = np.random.get_state()
    torch_state = torch.get_rng_state().clone()
    try:
        with ctrl.observation(EulerDiscreteScheduler()):
            random.random(); np.random.random(); torch.rand(1)
            ctrl.hooks.values['probe'] = True
            raise ValueError('intentional observation failure')
    except ValueError:
        pass
    assert ctrl.pipe.scheduler is scheduler and not ctrl.hooks.values
    restored_numpy = np.random.get_state()
    assert random_state == random.getstate()
    assert numpy_state[0] == restored_numpy[0] and np.array_equal(numpy_state[1], restored_numpy[1])
    assert numpy_state[2:] == restored_numpy[2:]
    assert torch.equal(torch_state, torch.get_rng_state())
    print('PASS observation exception cleanup and RNG restoration', flush=True)
    print('PASS JSONL/summary/NPZ schemas and real analyzer CSV output', flush=True)
    print('ALL PASSED', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('FAILED: washout CPU integration checks', file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
