"""SAM 3D Body (as SMPL) teacher -> (a) K1 geometric correction v2, (b) hg NRDF (production step rule). cwd = coco100n20 batch on ws2; writes next to this file."""
import sys, json
from pathlib import Path
OUT = Path(__file__).resolve().parent; E = OUT.parent; STEP = E/'nrdf_teacher_step_20261216'
for p in (E/'dual_stage_gen100_s101_20261216', Path.cwd()/'limb_mask_20261216'): sys.path.append(str(p))
import numpy as np, torch
src = (STEP/'run.py').read_text().split('def truth_gradient')[0]          # Fit + service, unchanged
sys.argv = ['run', str(STEP), 'old']; exec(compile(src, 'run.py', 'exec'))
from scipy.optimize import least_squares
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial.transform import Rotation as Rot
from coco100 import selected_bones, digest
from body_depth import BoneBands
from teacher_consensus import render_pose, SIZE
from limb_mask_o import regions
from engine import frozen_rotation_joints
k1src = (OUT/'visible_fixed_v2.py').read_text(encoding='utf-8')
ns = dict(np=np, least_squares=least_squares, distance_transform_edt=distance_transform_edt, map_coordinates=map_coordinates, Rot=Rot)
exec(compile(k1src[k1src.index('PAR = '):k1src.index('rows=[]')], 'k1', 'exec'), ns)
body = k1src[k1src.index('    R0=R_('):k1src.index("        np.savez(Path(__file__)")]
code = 'def k1(P,hole,t):\n    dist=distance_transform_edt(~hole); stat=[]; n="x"\n'+body+"        r['_x']=(R,x)\n        return r['solved']\n    if r['over']<=10 and r['out']<=10: return r\n    solve(0,1); return r\n"
exec(compile(code, 'k1', 'exec'), ns); k1 = ns['k1']
Z = np.load(OUT/'smpl_fit.npz'); fit = {str(n): i for i, n in enumerate(Z['names'])}; F0 = 1448.1547; L = {i: j for j, i in LANDMARKS}
rows = read_json(root/'ready.json'); HARD = (44,49,55,72,73,74,79,81,82,85,88,93,94,95,98,99); rep = {'S': [], 'K1': [], 'hg': []}; ready = {'S': [], 'K1': [], 'hg': []}; dev = service.device
ns_q = lambda R: np.roll(Rot.from_matrix(R).as_quat(), 1, -1)
glob = lambda Rs: [G for G in [[]] for j in range(len(Rs)) if G.append(Rs[j] if j == 0 else G[ns['PAR'][j]]@Rs[j]) or j == len(Rs)-1][0]
def pack(kind, row, mask, hole, q, xyz, op, base, extra):
    name = row['id']; q, xyz, op = (np.asarray(v, np.float32) for v in (q, xyz, op)); uv = (xyz[:, :2]/xyz[:, 2:]*F0+512).astype('float32')
    assert (xyz[:, 2] > 0).all() and all(np.isfinite(v).all() for v in (q, xyz, op)); depth = (xyz[:, 2]-xyz[0, 2])*F0/xyz[0, 2]/SIZE
    pose = dict(beta=base['beta'], root=xyz[0], focal=np.float32([F0, F0]), principal=np.float32([512, 512]), q24=q, qtarget=q[1:22], uvtarget=uv,
                points=np.column_stack((uv/SIZE, depth)).astype('float32'), hidden=hidden_children(uv, hole), joints3d_m=xyz, openpose18_px=op)
    d = OUT/'teachers'/kind/name; d.mkdir(parents=True, exist_ok=True); np.savez_compressed(d/'P.npz', **pose); Image.fromarray(np.rint(render_pose(op)*255).astype('uint8')).save(d/'P.png')
    bones = [list(b) for b in (row['bones'] if int(name[5:8]) <= 40 else selected_bones(mask, op))]; assert bones, name
    b = BoneBands(mask, bones, op, xyz); w = regions('O', b.bones, np.asarray(b.missing).astype(bool), pose)[0]; assert np.isfinite(w).all(), (name, kind); np.save(OUT/'teachers'/f'{name}_{kind}_region.npy', w)
    write_json(d/'complete.json', dict(case=name, teacher='raw', source_sha256=read_json(root/'poses'/name/'complete.json')['source_sha256'], P_sha256=digest(d/'P.npz'), P_rgb_sha256=digest(d/'P.png'), note='SAM3D + '+kind))
    rep[kind].append(dict(case=name, teacher=kind, bones=bones, cells=int((w > 0).sum()), rotation_indices=[int(v) for v in frozen_rotation_joints(uv, hole, fallback=False)], npz_sha256=digest(d/'P.npz'), png_sha256=digest(d/'P.png'), uv=uv.tolist(), **extra)); ready[kind].append(dict(row, bones=bones))
for row in rows:
    name = row['id']; i = fit[name]; image, mask = inputs(root, row); hole = np.asarray(mask) > 127
    t = lambda a: torch.tensor(np.asarray(a, np.float32), device=dev)
    x0 = Z['joints'][i]; g = dict(q24=t(Z['q24'][i]), rest=t(Z['rest'][i]), root=t(x0[0]), focal=t([F0, F0]), principal=t([512, 512]), beta=t(Z['beta'][i]))
    g['points'] = project(fk(g['rest'], qmat(g['q24'])), g['root'], g['focal'], g['principal'])
    u0 = g['points'].cpu().numpy(); assert np.abs(u0-(x0[:, :2]/x0[:, 2:]*F0+512)).max() < 1, name
    op = np.asarray(service.openpose_points(g, g['points']), np.float32); service.mask = hole; service.original_points = visible_points(op, hole, dilation=8)
    hid = hidden_children(u0, hole); free = sorted({int(PARENTS[c])-1 for c in np.flatnonzero(hid) if 1 <= PARENTS[c] <= 21})
    pack('S', row, mask, hole, Z['q24'][i], x0, op, dict(beta=Z['beta'][i]), dict(free=free))
    if int(name[5:8]) not in HARD: continue
    f = Fit(g, free); q, tr = f.run('hg'); a = f.full(q); base = dict(beta=Z['beta'][i])
    q24 = np.concatenate((Z['q24'][i][:1], np.asarray(a['q'], np.float32), Z['q24'][i][22:]))
    pack('hg', row, mask, hole, q24, a['xyz'], a['op18'], base, dict(free=free, nrdf0=float(service.nrdf(f.q0[None]).mean()), nrdf=a['nrdf'], rot_rms=a['rot_all_rms'], drift=a['drift_max']))
    P = dict(q24=Z['q24'][i], joints3d_m=x0, uvtarget=u0, focal=np.array([F0, F0]), principal=np.array([512., 512.]), root=x0[0]); r = k1(P, hole, truth[name])
    if '_x' in r:
        R, x = r.pop('_x'); print('K1', name, {k: round(float(r[k]), 1) for k in ('P', 'solved', 'out', 'out_after', 'over', 'over_after', 'drift')}, r['ok'], flush=True)
        if r['ok']:
            old = [Rot.from_quat(np.roll(v, -1)).as_matrix() for v in Z['q24'][i]]; new = list(R)+old[22:]; A, B = glob(old), glob(new); xyz = x0.astype(float).copy(); xyz[:22] = x
            for j in (22, 23): p = ns['PAR'][j]; xyz[j] = xyz[p]+B[p]@A[p].T@(x0[j]-x0[p])
            uv = xyz[:, :2]/xyz[:, 2:]*F0+512; o2 = op.copy()
            for k in range(18):
                if k in L: o2[k] = uv[L[k]]
                elif k != 1: o2[k] = op[k]+uv[15]-u0[15]
            if 1 not in L: o2[1] = op[1]+(o2[2]+o2[5]-op[2]-op[5])/2
            qq = Z['q24'][i].copy(); qq[:22] = ns_q(R); pack('K1', row, mask, hole, qq, xyz, o2, base, {k: float(r[k]) for k in ('P', 'solved', 'out', 'over', 'drift')})
for k in rep: write_json(OUT/f'teachers_{k}.json', rep[k]); write_json(OUT/f'ready_{k}.json', ready[k]); print(k, len(rep[k]), 'no free rotation', [r['case'] for r in rep[k] if not r['rotation_indices']])
h = rep['hg']; print('hg nrdf', np.mean([r['nrdf0'] for r in h]).round(3), np.mean([r['nrdf'] for r in h]).round(3), 'rot rms median', np.median([r['rot_rms'] for r in h]).round(1)); print('DONE')