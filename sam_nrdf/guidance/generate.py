"""O versus O -> NRDF (N2), same process and GPU for both. cwd = coco100n20 batch. usage: generate.py rank"""
from pathlib import Path
import hashlib
import sys
import time

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
import calibrate as c
import numpy as np
import torch
from PIL import Image
r = c.r
c.OUT = OUT
CASES = ['ann_430225/lower_right_region', 'ann_477320/arm', 'case_044_full', *r.read_json(OUT/'picked.json')]
SEEDS = (100, 101)
LABELS = ('O', 'N2')
RHO, CAP, HALVINGS = .5, .02, 4
VISIBLE_PX, BODY_DROP = 6., .02


def run(models, name, seeds, noises, state, work):
    tag = name.replace('/', '_')
    todo = [(s, k) for s in seeds for k in LABELS if not (OUT/'runs'/tag/f'{k}_seed{s}'/'complete.json').exists()]
    if not todo:
        return
    row, source, mask, rgb_target, bands, common, pose, target_path = c.load_case(name, models)
    missing = np.asarray(mask) > 127
    weight, zone, _ = c.regions('O', bands.bones, np.asarray(bands.missing).astype(bool), pose)
    state['weight'], state['zone'] = (torch.from_numpy(a).cuda() for a in (weight, zone))
    rotations = c.frozen_rotation_joints(pose['uvtarget'], missing, fallback=False)
    edges = {tuple(b) for b in bands.bones}
    chains = [v for k, v in c.OP_CHAIN.items() if (k[1], k[2]) in edges]
    if not chains:      # single occluded bone: only used for angle logging
        smpl = {2: 17, 3: 19, 4: 21, 5: 16, 6: 18, 7: 20, 8: 2, 9: 5, 10: 8, 11: 1, 12: 4, 13: 7}
        chains = [(smpl[a], smpl[b]) for a, b in edges if a in smpl and b in smpl]
    assert rotations and chains
    options = dict(target=str(target_path), rotation_indices=rotations, prior_weight=0.,
                   qtarget_sha256=hashlib.sha256(pose['qtarget'].tobytes()).hexdigest())
    pipe, config, heads = models[:3]
    m = common['mask'][:1]
    hole = m.bool()
    available = torch.from_numpy(np.array(source)).permute(2, 0, 1)[None].cuda().float()/255
    pixelmask = torch.from_numpy(missing)[None, None].cuda().float()
    xy = np.clip(np.rint(pose['uvtarget']).astype(int), 0, 1023)
    visible = ~missing[xy[:, 1], xy[:, 0]]

    def observe(client, x, t, sigma):
        with torch.no_grad():
            eps, skeleton, maps = r.swap.y1.evaluator(pipe, common, heads, t, True)(x)
            picture = c.differentiable_rgb(pipe, x-sigma*eps, available, pixelmask)
            arrays, info, _ = client.call('track', picture, backward=False, adapter=False, **options)
        heads[1].clear()
        return dict(eps=eps, pose=skeleton[0] if skeleton.dim() == 4 else skeleton, d=info['d'],
                    prob=float((maps[0, 1].float().sigmoid()*state['weight']).sum()), uv=arrays['uv'], xyz=arrays['xyz'])

    def nrdf_step(client, z, moved, eps, skeleton, t, sigma):
        o = moved-z
        o_rms = float(c.mask_rms(o, m))
        with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
            x = moved.detach().clone().requires_grad_(True)
            e, _, _ = r.swap.y1.evaluator(pipe, common, heads, t, True)(x)
            picture = c.differentiable_rgb(pipe, x-sigma*e, available, pixelmask)
            arrays, _, _ = client.call('track', picture, backward=True, adapter=True, **options)
            g, = torch.autograd.grad(picture, x, grad_outputs=torch.from_numpy(arrays['prior_rgb_gradient']).to(picture)[None])
        heads[1].clear()
        g = g*m
        rms = float(c.mask_rms(g, m))
        base = observe(client, moved, t, sigma)
        log = dict(o_rms=o_rms, gradient_rms=rms, d_before=base['d'], body_before=base['prob'], trials=[], accepted=False,
                   cos_nrdf_O=float(torch.nn.functional.cosine_similarity(o.flatten().double(), -g.flatten().double(), dim=0)),
                   bone_to_teacher_deg=c.angles(base['xyz'], pose['joints3d_m'], chains))
        if not (np.isfinite(rms) and rms > 0):
            return moved, eps, skeleton, dict(log, reason='gradient')
        eta = min(CAP, RHO*o_rms)
        for _ in range(HALVINGS+1):
            x = torch.where(hole, moved-eta*g/rms, moved)
            q = observe(client, x, t, sigma)
            drift = float(np.linalg.norm(q['uv']-base['uv'], axis=-1)[visible].max())
            fails = [k for k, bad in (('finite', not (np.isfinite(q['d']) and bool(torch.isfinite(q['eps']).all()))),
                     ('d', not q['d'] < base['d']), ('visible', drift > VISIBLE_PX), ('body', q['prob'] < base['prob']-BODY_DROP)) if bad]
            log['trials'].append(dict(eta=eta, d=q['d'], body=q['prob'], visible_drift_px=drift,
                bone_turn_deg=c.angles(base['xyz'], q['xyz'], chains), rejected_by=fails))
            if not fails:
                return x, q['eps'], q['pose'], dict(log, accepted=True, eta=eta, d_after=q['d'])
            eta /= 2
        return moved, eps, skeleton, log

    def extra_o(z, moved, eps, skeleton, t, sigma, seed, i):
        """Equal-budget control: repeat this step's O direction with the RMS that N2 actually used here."""
        n2 = r.read_json(OUT/'runs'/tag/f'N2_seed{seed}'/'observations'/f'step_{i:03d}.json')['nrdf']
        eta = n2['eta'] if n2['accepted'] else 0.
        o = moved-z
        o_rms = float(c.mask_rms(o, m))
        if not eta:
            return moved, eps, skeleton, dict(eta=0., o_rms=o_rms)
        x = torch.where(hole, moved+eta*o/o_rms, moved)
        with torch.no_grad():
            e, s, _ = r.swap.y1.evaluator(pipe, common, heads, t, True)(x)
        heads[1].clear()
        assert torch.isfinite(e).all()
        return x, e, s[0] if s.dim() == 4 else s, dict(eta=eta, o_rms=o_rms, applied_rms=float(c.mask_rms(x-moved, m)))

    service = work/tag
    service.mkdir(parents=True, exist_ok=True)
    with c.package_client(c.package(name, row), service, r.read_json(c.S3/'host.json')) as client, torch.no_grad():
        for seed, label in todo:
            print('START', tag, seed, label, flush=True)
            dest = OUT/'runs'/tag/f'{label}_seed{seed}'
            obs = dest/'observations'
            obs.mkdir(parents=True, exist_ok=True)
            pipe.scheduler = sch = r.EulerScheduler.from_config(config)
            sch.set_timesteps(20, device='cuda')
            z = noises[seed].clone()*sch.init_noise_sigma
            recipe = r.trial(20, False)
            slow = r.swap.bind_step(recipe, pipe, common, heads, rgb_target.cuda(), bands, obs)
            gif, start = [], time.perf_counter()
            for i, t in enumerate(sch.timesteps):
                step = i+1
                sch.scale_model_input(z, t)
                sigma = sch.sigmas[sch.step_index].to(z)
                moved, info, eps, skeleton = r.update(recipe, pipe, common, heads, slow, z, t, sigma, step)
                heads[1].clear()
                if label == 'N2' and step in recipe.steps_active:
                    moved, eps, skeleton, info['nrdf'] = nrdf_step(client, z, moved, eps, skeleton, t, sigma)
                if label == 'C' and step in recipe.steps_active:
                    moved, eps, skeleton, info['extra_o'] = extra_o(z, moved, eps, skeleton, t, sigma, seed, i)
                assert torch.equal(moved[~hole.expand_as(z)], z[~hole.expand_as(z)])
                view = Image.new('RGB', (768, 384))
                if step < 20:
                    preview, _ = c.render(pipe, moved-sigma*eps)
                    view.paste(Image.composite(preview, source, mask).resize((384, 384)))
                px = ((skeleton.float()+.5).clamp(0, 1).permute(1, 2, 0)*255).round().byte().cpu().numpy()
                view.paste(Image.fromarray(px).resize((384, 384)), (384, 0))
                gif.append(view)
                z = sch.step(eps, t, moved).prev_sample
                if step in recipe.steps_active:
                    r.write_json(obs/f'step_{i:03d}.json', dict(index=i, step=step, timestep=float(t), **info))
            raw, _ = c.render(pipe, z)
            files = r.finish(dest, source, mask, raw, gif)
            final = torch.from_numpy(np.array(Image.open(dest/'final_composited.png').convert('RGB'))).permute(2, 0, 1)[None].cuda().float()/255
            client.call('track', final, backward=True, adapter=True, **options)   # sets the visible rotations of this image
            arrays, read, _ = client.call('track', final, backward=False, adapter=False, **options)
            np.savez(dest/'hybrik_final.npz', uv=arrays['uv'], xyz=arrays['xyz'], q=arrays['q'])
            seconds = time.perf_counter()-start
            r.write_json(dest/'complete.json', dict(case=name, seed=seed, label=label, steps=20, rho=RHO, cap=CAP, halvings=HALVINGS,
                noise_sha256=r.tensor_sha(noises[seed]), conditioning_sha256={k: r.tensor_sha(v) for k, v in common.items()},
                P_sha256=r.digest(target_path), head_sha256=models[3], rotations=rotations, final_d=read['d'],
                final_to_teacher_deg=c.angles(arrays['xyz'], pose['joints3d_m'], chains), files=files, wall_seconds=seconds,
                peak_reserved_gb=torch.cuda.max_memory_reserved()/1e9))
            print('OK', tag, seed, label, round(seconds), 's final d', round(read['d'], 4), flush=True)


def main(rank):
    from diffusers import EulerDiscreteScheduler
    r.EulerScheduler = EulerDiscreteScheduler
    r.swap.MAP_STEPS = (2, 6, 10)
    work = OUT/'work'/f'{rank}_{int(time.time())}'
    work.mkdir(parents=True)
    state = {}
    c.patch(state)
    noises = r.fields(r.root/'noise.npz')
    models = r.load(work)
    for name in CASES[rank::2]:
        run(models, name, SEEDS, noises, state, work)
        models[2][1].clear()
    (OUT/f'done_{rank}').touch()


if __name__ == '__main__':
    main(int(sys.argv[1]))