"""Fixed-teacher body mask. usage: limb_mask.py abl|multi|check rank count (cwd = coco100n20 batch)"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw

out = Path(__file__).resolve().parent
CHAINS = [(2,3,4,21,23),(5,6,7,20,22),(8,9,10,8,11),(11,12,13,7,10)]   # openpose a,b,c ; SMPL end, tip
STEPS = 10


def grid(a, missing):
    return (a & missing).reshape(128,8,128,8).any((1,3))


def line(p, q, width, missing):
    im = Image.new('1',(1024,1024))
    ImageDraw.Draw(im).line([tuple(p),tuple(q)], fill=1, width=int(round(width)))
    return grid(np.asarray(im), missing)


def regions(label, bones, missing, pose):
    """Return (weights summing to one, boost zone, extension cells beyond the limb end)."""
    xy = pose['openpose18_px'].astype(float)
    uv = pose['uvtarget'].astype(float)
    X = pose['joints3d_m'].astype(float)
    support = np.zeros((128,128), bool)
    for a,b in bones:
        support |= line(xy[a], xy[b], 24, missing)
    Y,Xg = np.mgrid[:1024,:1024]
    zone = np.zeros_like(support)
    tip = np.zeros_like(support)
    edges = {tuple(b) for b in bones}
    chains = [c for c in CHAINS if (c[1],c[2]) in edges]
    if label != 'E':
        for a,b,c,end,far in chains:
            arm = a < 8
            w1 = w2 = wh = 24 if label=='N' else 64
            fore = np.linalg.norm(xy[c]-xy[b])
            length = .4*fore
            if label=='N':
                wh = 64                       # same palm as J/L, narrow arm
            if label=='O':
                p = uv-uv.mean(0); q = X[:,:2]-X[:,:2].mean(0)
                scale = (p*q).sum()/(q*q).sum()
                w1, w2, wh = (k*scale for k in ((.11,.085,.09) if arm else (.16,.11,.09)))
                # hand follows the forearm, foot follows ankle -> SMPL foot joint
                near, far3 = ({21:19,20:18}[end],end) if arm else (end,far)
                seen = fore if arm else np.linalg.norm(uv[far]-uv[end])
                bone = np.linalg.norm(X[far3]-X[near])
                length = max(wh/2, (.18 if arm else .20)*scale*min(1., seen/(bone*scale)))
            if arm:
                v = xy[c]-xy[b]
            else:
                v = uv[far]-uv[end]
            v = v/np.linalg.norm(v)
            u = (Xg-xy[c,0])*v[0]+(Y-xy[c,1])*v[1]
            h = -(Xg-xy[c,0])*v[1]+(Y-xy[c,1])*v[0]
            area = line(xy[a],xy[b],w1,missing) | line(xy[b],xy[c],w2,missing)
            if label != 'N':
                r = (w1+w2)/4
                area |= grid((Xg-xy[b,0])**2+(Y-xy[b,1])**2 <= r**2, missing)
            # a foot only points forward; no mask behind the heel
            palm = grid(((u/length)**2+(h/(wh/2))**2 <= 1) & (u >= (-length if arm else -wh/2)), missing)
            tip |= palm & grid(u>=0, missing)
            if label != 'M':
                area |= palm
            support |= area
            zone |= area
    if label not in ('L','O'):
        zone[:] = False
    weight = support.astype(np.float32)
    return weight/weight.sum(), zone, tip


def main(mode, rank, count):
    sys.path.insert(0, str(Path.cwd()))
    import json, os, torch
    import run_coco100 as r
    r.isolate()
    r.swap.MAP_STEPS = tuple(range(1,11)) if mode=='abl' else (2,6,10)
    ready = {q['id']:q for q in r.read_json('ready.json')}
    jobs = ([dict(id='case_044_full',seed=100,labels=['M','N','O'])] if mode=='abl'
            else [dict(j,labels=['O'] if mode=='multiO' else ['E','L']) for j in r.read_json(out/'pairs.json')])[rank::count]
    runs = out/'runs'
    work = out/'tmp'/f'{mode}{rank}'
    work.mkdir(parents=True, exist_ok=True)
    state = {}
    depth_losses = r.swap.band_losses
    guidance = r.swap.guidance

    def step_guide(recipe, origin, mask, step, evaluate, target, bands, observations):
        state['mult'] = None
        res = guidance(recipe, origin, mask, step, evaluate, target, bands, observations)
        assert state['mult'] is not None and not state['mult'].requires_grad
        if step in r.swap.MAP_STEPS:
            np.save(observations/f'boost_{step:03d}.npy', state['mult'].cpu().numpy())
        return res

    def fixed_loss(maps, support, goal):
        depth = depth_losses(maps, support, goal)[0]
        logits = maps[0,1].float()
        if state['mult'] is None:
            p = logits.detach().sigmoid()
            state['mult'] = torch.where(state['zone'], 1+2*((.8-p)/.8).clamp(min=0.), torch.ones_like(p))
        return depth, (torch.nn.functional.softplus(-logits)*state['weight']*state['mult']).sum()

    r.swap.guidance = step_guide
    r.swap.band_losses = fixed_loss
    r.run_dir = lambda root,row,seed,label: runs/row['id']/f'{label}_seed{seed}'
    noises = r.fields(r.root/'noise.npz')
    models = r.load(work)
    keys = ('initial_sha256','noise_sha256','conditioning_sha256','input_sha256','mask_sha256',
            'P_sha256','fixed_target_sha256','timesteps','head_sha256')
    for job in jobs:
        row, seed = ready[job['id']], job['seed']
        todo = [k for k in job['labels'] if not (r.run_dir(None,row,seed,k)/'verified.json').exists()]
        if not todo:
            continue
        base = r.root.parent/'coco40_20261215_121025_ws2' if r.reused(20,row,seed) else r.root
        ref = r.read_json(base/'outputs'/row['id']/f'BD_S3_w025_N20_oc_seed{seed}'/'complete.json')
        source, mask = r.inputs(r.root, row)
        rgb, bands = r.target(r.root/'poses'/row['id'], row, mask)
        common = r.condition(models[0], source, mask, models[-1])
        with np.load(r.root/'poses'/row['id']/'P.npz') as z:
            pose = {k:z[k] for k in ('openpose18_px','uvtarget','joints3d_m')}
        for label in todo:
            weight, zone, tip = regions(label, bands.bones, np.asarray(bands.missing).astype(bool), pose)
            if row['id']=='case_044_full' and label in 'EL':
                old = {'E':'def044_seed100','L':'jkl044_seed100'}[label]
                assert np.array_equal(weight, np.load(r.root/old/'runs'/label/'mask_weights.npy')), label
            state['weight'] = torch.from_numpy(weight).cuda()
            state['zone'] = torch.from_numpy(zone).cuda()
            folder = r.run_dir(None,row,seed,label)
            folder.mkdir(parents=True, exist_ok=True)
            for name,a in [('mask_weights',weight),('zone',zone),('palm',tip)]:
                np.save(folder/f'{name}.npy', a)
            print('START',row['id'],seed,label,int((weight>0).sum()),int(zone.sum()),flush=True)
            r.generate(models,row,seed,label,source,mask,common,rgb,bands,noises[seed],20)
            models[2][1].clear()
            report = r.read_json(folder/'complete.json')
            same = [k for k in keys if k in ref]
            assert {'noise_sha256','conditioning_sha256','P_sha256'} <= set(same)
            for k in same:
                assert report[k]==ref[k], k
            rec = [r.read_json(folder/'observations'/f'step_{i:03}.json') for i in range(STEPS)]
            assert all(v['mask_active'] and v['depth_active'] and v['mask_weight']==.25 for v in rec)
            for name in ('mask_weights','zone','palm'):
                report['files'][name+'.npy'] = r.digest(folder/(name+'.npy'))
            report['recipe'].update(mask_source='fixed P', mask_variant=label, mask_cells=int((weight>0).sum()))
            r.write_json(folder/'verified.json', report)
            print('OK',row['id'],seed,label,round(report['wall_seconds'],1),flush=True)
    (out/f'done_{mode}_{rank}').touch()


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
