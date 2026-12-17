"""Offline NRDF teacher study. cwd = coco100 batch (read only). argv: OUT old|new"""
import sys, math, traceback
from pathlib import Path
import numpy as np, torch
from PIL import Image
from prepare_coco100 import make_service, root
from common import read_json, write_json
from coco100 import inputs
from geometry import LANDMARKS
from native_crop import native_operator
from t4_geometry import visible_points
from teacher_consensus import hidden_children
from geometry import PARENTS
from torch_geometry import fk, project, qmat
from nrdf_math import egrad2rgrad, exp_map, quaternion_hamilton_product as ham
from plan import TEACHER_STEPS, TEACHER_ETA, VISIBLE_WEIGHT, VISIBLE_SLACK_PX, VISIBLE_SCALE_PX
import hybrik_service

out = Path(sys.argv[1]); which = sys.argv[2]
service = make_service(); torch._C._set_graph_executor_optimize(False)
truth = read_json(out/'truth.json')
OPS = {o: s for s, o in LANDMARKS}


def tangent(q, g):
    return g-(g*q).sum(-1, keepdim=True)*q


def exact(q, g):   # body-frame vector of the true tangent gradient
    c = q*q.new_tensor([1, -1, -1, -1])
    r = ham(c, tangent(q, g)); r = r.clone(); r[:, 0] = 0
    return r


def official(q, g):
    return egrad2rgrad(g[None], q[None], norm=False)[0]


class Fit:
    """Same objective, step rule and line search as Service.fit_target; only eta / normalisation vary."""
    def __init__(self, g, free):
        self.g = g; self.q0 = g['q24'][1:22].clone(); self.free = torch.as_tensor(free, device=self.q0.device, dtype=torch.long)
        idx, anc = [], []
        for sj, op in LANDMARKS:
            p = service.original_points[op]
            if p is None: continue
            x, y = np.clip(np.asarray(p, int), 0, 1023)
            if not service.mask[y, x]: idx.append(sj); anc.append(p)
        self.idx = torch.as_tensor(idx, device=self.q0.device, dtype=torch.long)
        self.anc = torch.as_tensor(np.asarray(anc, np.float32).reshape(-1, 2), device=self.q0.device)
        self.tol = torch.linalg.vector_norm(g['points'][self.idx]-self.anc, dim=-1)+VISIBLE_SLACK_PX
        self.start_px = self.uv(self.q0)

    def body(self, q): return torch.cat((self.g['q24'][:1], q, self.g['q24'][22:]))
    def xyz(self, q): return fk(self.g['rest'], qmat(self.body(q)))
    def uv(self, q): return project(self.xyz(q), self.g['root'], self.g['focal'], self.g['principal'])

    def objective(self, q):
        uv = self.uv(q); e = torch.linalg.vector_norm(uv[self.idx]-self.anc, dim=-1)
        vis = (torch.relu(e-self.tol)/VISIBLE_SCALE_PX).square().sum()/max(len(self.idx), 1)
        raw = service.nrdf(q[None]).mean()
        return raw+VISIBLE_WEIGHT*vis, raw, vis

    def grad(self, q):
        p = q.detach().requires_grad_(True); loss, raw, vis = self.objective(p)
        return torch.autograd.grad(loss, p)[0], loss.detach(), raw.detach(), vis.detach()

    def direction(self, q, g, mode, exactmap=False):
        """Full 21x4 array of the descent vector before the eta*dist factor."""
        free = self.free; r = torch.zeros_like(q)
        if not exactmap and mode != 'r6':     # byte-identical path to the service
            sel = torch.arange(21, device=q.device) if mode == '1g' else free
            r[sel] = egrad2rgrad(g[None, sel], q[None, sel], norm=True, norm_mode='global')[0]
            return r
        full = torch.linalg.vector_norm(tangent(q, g)) if mode in ('1g', 'r6') else torch.linalg.vector_norm(tangent(q, g)[free])
        n = 21 if mode in ('1g', 'r6') else len(free)
        vec = (exact if exactmap else official)(q, g)/full.clamp_min(1e-12)*math.sqrt(n)
        if mode == '1g': return vec
        r[free] = vec[free]; return r

    def run(self, mode, mult=1., exactmap=False):
        q = self.q0.clone(); trace = []; total = 0.
        if mode != '1g' and not len(self.free): return q, trace
        for i in range(TEACHER_STEPS):
            g, loss, raw, vis = self.grad(q); r = self.direction(q, g, mode, exactmap); ok = False
            for k in range(12):
                eta = TEACHER_ETA*mult/2**k
                cand = self.q0.clone() if mode != '1g' else None
                new = exp_map(q[None], -float(eta)*raw.reshape(1, 1, 1)*r[None])[0].detach()
                if mode == '1g': cand = new
                else: cand[self.free] = new[self.free]
                with torch.no_grad(): a, d, v = self.objective(cand)
                if bool(a < loss) and bool(d <= raw+1e-8): ok = True; break
            trace.append(dict(i=i, accepted=ok, halvings=k, eta=eta, nrdf_before=float(raw), nrdf_after=float(d) if ok else float(raw), visible=float(v) if ok else float(vis)))
            if not ok: break
            q = cand; total += eta*float(raw); trace[-1].update(path=total, **self.stats(q))
        return q, trace

    def stats(self, q):
        with torch.no_grad():
            uv = self.uv(q); c = (q*self.q0).sum(-1).abs().clamp(max=1); rot = torch.rad2deg(2*torch.arccos(c))
            drift = torch.linalg.vector_norm(uv[self.idx]-self.start_px[self.idx], dim=-1)
            e = torch.linalg.vector_norm(uv[self.idx]-self.anc, dim=-1)
            op = service.openpose_points(dict(self.g, q24=self.body(q)), uv)
            return dict(op18=np.round(np.asarray(op, float), 3).tolist(), nrdf=float(service.nrdf(q[None]).mean()),
                rot_free_rms=float(rot[self.free].square().mean().sqrt()) if len(self.free) else 0., rot_all_rms=float(rot.square().mean().sqrt()),
                drift_max=float(drift.max()) if len(drift) else 0., drift_mean=float(drift.mean()) if len(drift) else 0.,
                over_tol=int((e > self.tol).sum()))

    def full(self, q):
        with torch.no_grad():
            return dict(self.stats(q), uv=np.round(self.uv(q).cpu().numpy(), 3).tolist(), xyz=(self.xyz(q)+self.g['root']).cpu().numpy().tolist(), q=q.cpu().numpy().tolist())


def truth_gradient(f, t):
    """Descent direction of the manual-keypoint error. Diagnostic only; never used by any method."""
    q = f.q0.detach().clone().requires_grad_(True); uv = f.uv(q); loss = 0
    for a, b in t['primary']:
        d = uv[OPS[b]]-uv[OPS[a]]; w = uv.new_tensor(np.subtract(t['xy'][b], t['xy'][a]))
        loss = loss+torch.atan2((d[0]*w[1]-d[1]*w[0]).abs(), (d*w).sum())/len(t['primary'])
    return torch.autograd.grad(loss, q)[0]


def cos(a, b):
    n = float(a.norm()*b.norm()); return float((a*b).sum())/n if n > 1e-12 else None


def case(row):
    name = row['id']; image, mask = inputs(root, row)
    rgb = np.asarray(image, np.float32)/255
    service.mask = np.asarray(mask) == 255; service.bbox = row['bbox']; service.crop = native_operator(service.transform, rgb, service.bbox)
    g, _, _ = service.read_geometry(torch.from_numpy(rgb.transpose(2, 0, 1)).cuda(), None)
    g = {k: g[k].detach().float() for k in ('q24', 'rest', 'root', 'focal', 'principal', 'beta')}
    uv0 = project(fk(g['rest'], qmat(g['q24'])), g['root'], g['focal'], g['principal']); g['points'] = uv0
    op = np.asarray(service.openpose_points(g, uv0), np.float32)
    with np.load(root/'poses'/name/'P.npz') as p: gap = float(np.abs(p['openpose18_px']-op).max())
    service.original_points = visible_points(op, service.mask, dilation=8)
    hidden = hidden_children(uv0.cpu().numpy(), service.mask)
    free = sorted({int(PARENTS[c])-1 for c in np.flatnonzero(hidden) if 1 <= PARENTS[c] <= 21})
    f = Fit(g, free); res = dict(id=name, free=free, P_gap_px=gap, visible_anchors=len(f.idx), methods={}, trace={})
    res['methods']['R0'] = f.full(f.q0)
    for key, mode, mult, ex in (('R1','1g',1,0),('R2','hg',1,0),('R3','hg',.5,0),('R4','hg',.25,0),('R5','hg',.1,0),('R6','r6',1,0),('X1','1g',1,1),('X2','hg',1,1)):
        q, tr = f.run(mode, mult, bool(ex)); res['methods'][key] = f.full(q); res['trace'][key] = tr
        if key in ('R1','R2','R3','R4','R5'):   # the untouched production code must give the same pose
            hybrik_service.TEACHER_ETA = TEACHER_ETA*mult
            arr, _ = service.fit_target(dict(g), None, {}, True, False, False, False, free_rotations=None if mode == '1g' else free, norm_mode='global')
            hybrik_service.TEACHER_ETA = TEACHER_ETA
            res.setdefault('service_gap', {})[key] = float(np.abs(arr['qtarget']-q.cpu().numpy()).max())
    # first-step direction
    gr, loss, raw, vis = f.grad(f.q0); t = tangent(f.q0, gr); fr = f.free
    tg = truth_gradient(f, truth[name]); td = exact(f.q0, tg)
    dirs = {'hg': f.direction(f.q0, gr, 'hg'), '1g': f.direction(f.q0, gr, '1g'), 'hg_exact': f.direction(f.q0, gr, 'hg', True)} if len(fr) else {}
    ge = exact(f.q0, gr); off = official(f.q0, gr)
    res['first'] = dict(k=len(fr), nrdf=float(raw), visible_term=float(vis), norm_all=float(t.norm()), norm_free=float(t[fr].norm()),
        r6_over_hg=math.sqrt(21/max(len(fr), 1))*float(t[fr].norm()/t.norm()),
        cos_update_vs_true_gradient_free=cos(off[fr], ge[fr]), cos_update_vs_true_gradient_all=cos(off, ge),
        cos_truth_hg=cos(off[fr], td[fr]), cos_truth_hg_exact=cos(ge[fr], td[fr]), cos_truth_1g=cos(off, td), cos_truth_1g_exact=cos(ge, td),
        truth_share_free=float(td[fr].norm()/td.norm()))
    S = sum(x['eta']*x['nrdf_before'] for x in res['trace']['R2'] if x['accepted']); res['first']['S'] = S
    line = []
    for dn, r in dirs.items():
        for kind, vals in (('fraction', (0, .01, .05, .1, .25, .5, 1)), ('degree', (1, 2, 5, 10, 20, 30))):
            for v in vals:
                s = v*S if kind == 'fraction' else math.radians(v)/2
                q = exp_map(f.q0[None], -s*r[None])[0]; q[r.norm(dim=-1) == 0] = f.q0[r.norm(dim=-1) == 0]
                line.append(dict(dir=dn, kind=kind, value=v, **f.stats(q)))
    res['line'] = line
    return res


(out/'cases').mkdir(exist_ok=True)
rows = [r for r in read_json(root/'ready.json') if (int(r['id'][5:8]) <= 40) == (which == 'old')]
for n, row in enumerate(rows):
    dest = out/'cases'/(row['id']+'.json')
    if dest.exists(): continue
    r = case(row); write_json(dest, r)
    print(n, row['id'], 'P', round(r['P_gap_px'], 5), 'svc', {k: round(v, 7) for k, v in r['service_gap'].items()}, 'k', len(r['free']), flush=True)
print('DONE', which, len(rows))