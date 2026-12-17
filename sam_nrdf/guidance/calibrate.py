"""NRDF step-size calibration along unmodified O trajectories. cwd = coco100n20 batch (read only).
usage: calibrate.py rank   (writes only next to this file)"""
from pathlib import Path
import hashlib
import shutil
import sys
import time

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path.cwd()/'limb_mask_20261216'))

import numpy as np
import torch
from PIL import Image
import run_case_kp25d_oracle as oracle
oracle.ALLOCATOR_LIMIT = 30_000_000_000
import run_coco100 as r
from limb_mask_o import regions
from body_depth import BoneBands
from engine import differentiable_rgb, frozen_rotation_joints, mask_rms
from model import fixed_rgb_target
from run_case_official_depth_order import package_client
from native_runtime import render

S3 = r.root.parent/'s3_steps_20261215_041424_ws2'
ASSETS = OUT/'assets'          # images/arrays of s3_steps restored from the local archive
PROBE = (1, 3, 6, 10)
ETAS = (.005, .01, .02, .04)
OP_CHAIN = {(2, 3, 4): (17, 19, 21), (5, 6, 7): (16, 18, 20), (8, 9, 10): (2, 5, 8), (11, 12, 13): (1, 4, 7)}
JOBS = [[('ann_430225/lower_right_region', 100), ('ann_430225/lower_right_region', 101),
         ('case_044_full', 99)],
        [('ann_477320/arm', 100), ('ann_477320/arm', 101), ('case_044_full', 101), ('case_044_full', 100)]]


def package(name, row):
    dest = OUT/'packages'/name.replace('/', '_')
    if dest.exists():
        return dest
    tag = 'ann_430225_lower_right_region' if row else name.replace('/', '_')
    tmp = dest.with_suffix('.partial')
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(S3/'outputs/stage1'/tag/'package', tmp, ignore=shutil.ignore_patterns('__pycache__'))
    if not row:
        for f in ('available_rgb.png', 'mask.png'):
            shutil.copyfile(ASSETS/'cases'/name/'inputs'/f, tmp/'inputs'/f)
    if row:
        for f in (tmp/'inputs').iterdir():
            f.unlink()
        for f in ('available_rgb.png', 'mask.png'):
            shutil.copyfile(r.root/'runtime_inputs'/name/f, tmp/'inputs'/f)
        r.write_json(tmp/'inputs/source_openpose.json', dict(selected_body_keypoints=[None]*18))
        ref = r.read_json(tmp/'reference.json')
        r.write_json(tmp/'reference.json', dict(ref, case=name, preview_bbox=row['bbox']))
    tmp.rename(dest)
    return dest


def load_case(name, models):
    if name.startswith('case_'):
        row = {q['id']: q for q in r.read_json('ready.json')}[name]
        source, mask = r.inputs(r.root, row)
        folder = r.root/'poses'/name
        rgb, bands = r.target(folder, row, mask)
        common = r.condition(models[0], source, mask, models[-1])
    else:
        row = None
        d = ASSETS/'cases'/name
        source = Image.open(d/'inputs/available_rgb.png').convert('RGB')
        mask = Image.open(d/'inputs/mask.png').convert('L')
        folder = ASSETS/'poses'/name/'oc'
        meta = r.read_json(S3/'poses'/name/'oc/complete.json')
        assert r.digest(folder/'P.npz') == meta['P_sha256'] and r.digest(folder/'P.png') == meta['P_rgb_sha256']
        bones = r.read_json(S3/'teachers'/name/'seed100/target_input.json')['masked_bones']
        with np.load(folder/'P.npz') as z:
            bands = BoneBands(mask, bones, z['openpose18_px'], z['joints3d_m'])
        rgb = fixed_rgb_target(folder/'P.png')
        tag = name.replace('/', '_')
        historical = r.read_json(S3/'references/T4o_off'/tag/'protocol.json')
        common, _ = oracle.frozen_inputs(d, historical)
    with np.load(folder/'P.npz') as z:
        pose = {k: z[k] for k in z.files}
    return row, source, mask, rgb, bands, common, pose, folder/'P.npz'


def unit(v):
    return v/np.linalg.norm(v, axis=-1, keepdims=True)


def angles(a, b, chains):
    out = []
    for c in chains:
        for i, j in zip(c, c[1:]):
            out.append(float(np.degrees(np.arccos(np.clip(unit(a[j]-a[i]) @ unit(b[j]-b[i]), -1, 1)))))
    return out


def run(models, name, seed, noises, state, work):
    tag = name.replace('/', '_')
    dest = OUT/'results'/f'{tag}_seed{seed}'
    if (dest/'complete.json').exists():
        return
    dest.mkdir(parents=True, exist_ok=True)
    row, source, mask, rgb_target, bands, common, pose, target_path = load_case(name, models)
    missing = np.asarray(mask) > 127
    weight, zone, tip = regions('O', bands.bones, np.asarray(bands.missing).astype(bool), pose)
    state['weight'] = torch.from_numpy(weight).cuda()
    state['zone'] = torch.from_numpy(zone).cuda()
    rotations = frozen_rotation_joints(pose['uvtarget'], missing, fallback=False)
    edges = {tuple(b) for b in bands.bones}
    chains = [v for k, v in OP_CHAIN.items() if (k[1], k[2]) in edges]
    assert rotations and chains
    q_sha = hashlib.sha256(pose['qtarget'].tobytes()).hexdigest()
    options = dict(target=str(target_path), rotation_indices=rotations, qtarget_sha256=q_sha, prior_weight=0.)
    pipe, config, heads = models[:3]
    m = common['mask'][:1]
    available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].cuda().float()/255
    pixelmask = torch.from_numpy(missing)[None, None].cuda().float()
    noise = noises[seed]
    reference = (S3/'outputs/stage1'/tag/'runs'/f'BD_S3_w025_N20_oc_seed{seed}' if row is None
                 else r.root/'limb_mask_20261216/runs'/name/f'O_seed{seed}')/'complete.json'
    if not reference.exists():      # O seed 99 was generated on workstation1
        reference = ASSETS/'o_refs'/f'{tag}_seed{seed}.json'
    reference = r.read_json(reference)
    assert r.tensor_sha(noise) == reference['noise_sha256']
    recipe = r.trial(20, False)
    obs = dest/'observations'
    obs.mkdir(exist_ok=True)
    pipe.scheduler = sch = r.EulerScheduler.from_config(config)
    sch.set_timesteps(20, device='cuda')
    z = noise.clone()*sch.init_noise_sigma
    assert r.tensor_sha(z) == reference['initial_sha256']
    o_step = r.swap.bind_step(recipe, pipe, common, heads, rgb_target.cuda(), bands, obs)
    hidden_px = missing[np.clip(np.rint(pose['uvtarget'][:, 1]).astype(int), 0, 1023),
                        np.clip(np.rint(pose['uvtarget'][:, 0]).astype(int), 0, 1023)]
    records = []

    def gradient(client, x0, t, sigma):
        evaluate = r.swap.y1.evaluator(pipe, common, heads, t, True)
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
            x = x0.detach().clone().requires_grad_(True)
            eps, _, _ = evaluate(x)
            picture = differentiable_rgb(pipe, x-sigma*eps, available, pixelmask)
            arrays, info, _ = client.call('track', picture, backward=True, adapter=True, **options)
            vjp = torch.from_numpy(arrays['prior_rgb_gradient']).to(picture)[None]
            g, = torch.autograd.grad(picture, x, grad_outputs=vjp)
        g = g*m
        assert torch.isfinite(g).all()
        heads[1].clear()
        return g, float(mask_rms(g, m)), info

    def observe(client, x, t, sigma, save=None):
        evaluate = r.swap.y1.evaluator(pipe, common, heads, t, True)
        with torch.no_grad():
            eps, skeleton, maps = evaluate(x)
            picture = differentiable_rgb(pipe, x-sigma*eps, available, pixelmask)
            arrays, info, _ = client.call('track', picture, backward=False, adapter=False, **options)
        heads[1].clear()
        if save:
            Image.fromarray((picture[0].permute(1, 2, 0).clamp(0, 1)*255).round().byte().cpu().numpy()).save(
                dest/save, quality=92)
        prob = float((maps[0, 1].float().sigmoid()*state['weight']).sum())
        return dict(d=info['d'], L_q=info['L_q'], prob=prob, uv=arrays['uv'], xyz=arrays['xyz'],
                    q=arrays['q'], skeleton=skeleton.float().cpu(), picture=picture.cpu())

    def compare(base, cand, eta, kind, x_base, x):
        cell = m[0, 0].cpu().bool()
        bone = angles(base['xyz'], cand['xyz'], chains)
        drift = np.linalg.norm(cand['uv']-base['uv'], axis=-1)[~hidden_px]
        pix = pixelmask[0, 0].cpu().bool()
        return dict(kind=kind, eta=eta, rms=float(mask_rms(x-x_base, m)), d=cand['d'], L_q=cand['L_q'],
                    prob=cand['prob'], bone_turn_deg=bone, visible_drift_max_px=float(drift.max()),
                    to_P_deg=angles(cand['xyz'], pose['joints3d_m'], chains),
                    rgb_skeleton_change=float((cand['skeleton']-base['skeleton'])[0][:, cell].abs().mean()),
                    preview_change=float((cand['picture']-base['picture'])[0][:, pix].abs().mean()))

    service_root = work/f'{tag}_seed{seed}'
    service_root.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    with package_client(package(name, row), service_root, r.read_json(S3/'host.json')) as client, torch.no_grad():
        for i, t in enumerate(sch.timesteps[:max(PROBE)]):
            step = i+1
            sch.scale_model_input(z, t)
            sigma = sch.sigmas[sch.step_index].to(z)
            moved, info, eps, _ = o_step(z, t, sigma, step)
            heads[1].clear()
            r.write_json(obs/f'step_{i:03d}.json', dict(step=step, **info))
            if step in PROBE:
                clock = time.perf_counter()
                g_pre, rms_pre, pre = gradient(client, z, t, sigma)
                g, rms, at = gradient(client, moved, t, sigma)     # caches visible q for all candidates below
                heads_o = moved-z
                cos = lambda a, b: float(torch.nn.functional.cosine_similarity(a.flatten().double(), b.flatten().double(), dim=0))
                base = observe(client, moved, t, sigma, f'step{step:02d}_O.jpg')
                again = observe(client, moved, t, sigma)
                rows = [compare(base, again, 0., 'repeat', moved, moved)]
                direction = g/max(rms, 1e-30)
                elements = float(m.expand_as(g).sum())
                for eta in ETAS:
                    x = torch.where(m.bool(), moved-eta*direction, moved)
                    cand = observe(client, x, t, sigma, f'step{step:02d}_nrdf{int(eta*1000):03d}.jpg')
                    rows.append(dict(compare(base, cand, eta, 'nrdf', moved, x), linear_dd=-eta*rms*elements))
                rng = torch.Generator(device='cuda').manual_seed(7+step)
                rand = torch.randn(moved.shape, device='cuda', generator=rng)*m
                for kind, v in (('random', rand), ('more_O', heads_o)):
                    v = v/mask_rms(v, m)
                    x = torch.where(m.bool(), moved+.02*v, moved)
                    rows.append(compare(base, observe(client, x, t, sigma, f'step{step:02d}_{kind}.jpg'), .02, kind, moved, x))
                records.append(dict(step=step, o_rms=float(mask_rms(heads_o, m)), d0=base['d'], d0_adapter=at['d'],
                    d_pre=pre['d'], prob0=base['prob'], L_q0=base['L_q'], g_rms=rms, g_pre_rms=rms_pre,
                    cos_nrdf_O=cos(heads_o, -g), cos_pre_O=cos(heads_o, -g_pre), cos_pre_post=cos(g_pre, g),
                    to_P_deg=angles(base['xyz'], pose['joints3d_m'], chains), rows=rows,
                    seconds=time.perf_counter()-clock))
                r.write_json(dest/'records.json', records)
                print('PROBE', tag, seed, step, 'd', round(base['d'], 4), [round(q['d'], 4) for q in rows],
                      'turn', [round(max(q['bone_turn_deg']), 2) for q in rows], flush=True)
            known = ~m.bool().expand_as(z)
            assert torch.equal(moved[known], z[known])
            z = sch.step(eps, t, moved).prev_sample
    r.write_json(dest/'complete.json', dict(case=name, seed=seed, rotations=rotations, chains=chains,
        mask_cells=int((weight > 0).sum()), conditioning_sha256={k: r.tensor_sha(v) for k, v in common.items()},
        records=records, wall_seconds=time.perf_counter()-started,
        peak_reserved_gb=torch.cuda.max_memory_reserved()/1e9))
    print('OK', tag, seed, round(time.perf_counter()-started), 's', flush=True)


def patch(state):
    depth_losses, guidance = r.swap.band_losses, r.swap.guidance

    def step_guide(*args):
        state['mult'] = None
        return guidance(*args)

    # identical to limb_mask_o.py
    def fixed_loss(maps, support, goal):
        depth = depth_losses(maps, support, goal)[0]
        logits = maps[0, 1].float()
        if state['mult'] is None:
            p = logits.detach().sigmoid()
            state['mult'] = torch.where(state['zone'], 1+2*((.8-p)/.8).clamp(min=0.), torch.ones_like(p))
        return depth, (torch.nn.functional.softplus(-logits)*state['weight']*state['mult']).sum()

    r.swap.guidance, r.swap.band_losses = step_guide, fixed_loss


def main(rank):
    from diffusers import EulerDiscreteScheduler
    r.EulerScheduler = EulerDiscreteScheduler
    r.swap.MAP_STEPS = ()
    work = OUT/'work'/f'{rank}_{int(time.time())}'
    work.mkdir(parents=True)
    state = {}
    patch(state)
    noises = r.fields(r.root/'noise.npz')
    models = r.load(work)
    for name, seed in JOBS[rank]:
        print('START', name, seed, flush=True)
        run(models, name, seed, noises, state, work)
        models[2][1].clear()
    (OUT/f'done_{rank}').touch()


if __name__ == '__main__':
    main(int(sys.argv[1]))