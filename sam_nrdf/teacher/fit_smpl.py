"""SMPL rotations / shape for the MEGA meshes (same topology): argv smpl.pkl verts.npz out.npz"""
import pickle, sys
import numpy as np, torch
class U(pickle.Unpickler):
    def find_class(s, m, n):
        try: return super().find_class(m, n)
        except Exception: return type(n, (), {'__init__': lambda s, *a, **k: None, '__setstate__': lambda s, d: s.__dict__.update(d) if isinstance(d, dict) else None})
raw = U(open(sys.argv[1], 'rb'), encoding='latin1').load()
A = lambda x: torch.tensor(np.asarray(getattr(x, 'x', x), dtype=np.float32)).cuda()
T, S, Q, W, J = A(raw['v_template']), A(raw['shapedirs'])[:, :, :10], A(raw['posedirs']), A(raw['weights']), A(raw['J_regressor'].todense())
par = [int(v) for v in np.asarray(raw['kintree_table'])[0]]; par[0] = -1
from scipy.spatial.transform import Rotation as Rot
def rod(r):
    a = torch.sqrt((r*r).sum(-1)+1e-12)[..., None, None]; k = r/a[..., 0]; z = torch.zeros_like(k[..., 0])
    K = torch.stack((z, -k[..., 2], k[..., 1], k[..., 2], z, -k[..., 0], -k[..., 1], k[..., 0], z), -1).reshape(*r.shape[:-1], 3, 3)
    return torch.eye(3).cuda()+torch.sin(a)*K+(1-torch.cos(a))*K@K
def lbs(rv, b):
    R = rod(rv); v = T+torch.einsum('vcd,nd->nvc', S, b); j = torch.einsum('jv,nvc->njc', J, v)
    v = v+torch.einsum('vcd,nd->nvc', Q, (R[:, 1:]-torch.eye(3).cuda()).flatten(1))
    G, t = [R[:, 0]], [j[:, 0]]
    for i in range(1, 24):
        p = par[i]; t.append(t[p]+(G[p]@(j[:, i]-j[:, p])[..., None])[..., 0]); G.append(G[p]@R[:, i])
    G, t = torch.stack(G, 1), torch.stack(t, 1); off = t-torch.einsum('njab,njb->nja', G, j)
    return torch.einsum('vj,njab,nvb->nva', W, G, v)+torch.einsum('vj,nja->nva', W, off), t, j
D = np.load(sys.argv[2]); names = D.files; V = torch.tensor(np.stack([D[n] for n in names])).cuda(); c = V.mean(1, keepdim=True); Y = V-c
x0 = torch.einsum('jv,nvc->njc', J, Y)
def solve(init):
    n = len(Y); rv = torch.zeros(n, 24, 3).cuda(); rv[:, 0] = init; b = torch.zeros(n, 10).cuda(); t = torch.zeros(n, 1, 3).cuda()
    with torch.no_grad(): t = (-lbs(rv, b)[0].mean(1, keepdim=True)).clone()
    P = [p.requires_grad_() for p in (rv, b, t)]; opt = torch.optim.Adam([dict(params=[P[0]], lr=.03), dict(params=[P[1]], lr=.03), dict(params=[P[2]], lr=.01)])
    sch = torch.optim.lr_scheduler.MultiStepLR(opt, [900, 1400], .2)
    for k in range(1800):
        v, x, _ = lbs(P[0], P[1]); e = ((v+P[2]-Y)**2).sum(-1).mean(1); loss = (e+1e-6*(P[1]**2).sum(1)+1e-7*(P[0]**2).sum((1, 2))).sum(); opt.zero_grad(); loss.backward(); opt.step(); sch.step()
    with torch.no_grad(): v, x, j = lbs(P[0], P[1]); return (v+P[2]-Y).norm(dim=-1).mean(1), P[0].detach(), P[1].detach(), (x+P[2]+c).detach(), j.detach()
x0 = torch.einsum('jv,nvc->njc', J, Y); r0 = torch.einsum('jv,vc->jc', J, T); sel = [0, 1, 2, 12, 16, 17]
A0 = r0[sel]-r0[sel].mean(0); init = []
for n in range(len(Y)):
    B = x0[n, sel]-x0[n, sel].mean(0); u_, _, vt = torch.linalg.svd(A0.T@B); d = torch.diag(torch.tensor([1., 1., float(torch.sign(torch.det(vt.T@u_.T)))]).cuda()); init.append(Rot.from_matrix((vt.T@d@u_.T).cpu().numpy()).as_rotvec())
err, rv, b, x, j = solve(torch.tensor(np.stack(init), dtype=torch.float32).cuda())
xm = torch.einsum('jv,nvc->njc', J, V); je = (x-xm).norm(dim=-1)*1000; uv = lambda z: z[..., :2]/z[..., 2:]*1448.1547; px = (uv(x)-uv(xm)).norm(dim=-1)
print('mesh mm median/max', float(err.median()*1000), float(err.max()*1000), 'joint mm median/max', float(je.median()), float(je.max()), 'joint px median/max', float(px.median()), float(px.max()))
b_ = px[:, :22]; print('body joints px p95/max', float(b_.flatten().kthvalue(int(.95*b_.numel()))[0]), float(b_.max()), 'images with a body joint >15px', [(names[i], round(float(b_[i].max()), 0), int(b_[i].argmax())) for i in range(len(names)) if b_[i].max() > 15])
fv = lbs(rv, b)[0]; fx = lbs(rv, b)[1]; print('regressor on the fitted mesh minus its own kinematic joints, mm, p50/p95/max', [round(float(v), 1) for v in torch.quantile((torch.einsum('jv,nvc->njc', J, fv)-fx)[:, :22].norm(dim=-1).flatten()*1000, torch.tensor([.5, .95, 1.]).cuda())])
print('worst', [(names[i], round(float(err[i])*1000, 1)) for i in err.argsort(descending=True)[:6]])
q = np.roll(Rot.from_rotvec(rv.cpu().numpy().reshape(-1, 3)).as_quat(), 1, -1).reshape(-1, 24, 4).astype('float32')
np.savez(sys.argv[3], names=names, q24=q, beta=b.cpu().numpy(), joints=x.cpu().numpy(), rest=j.cpu().numpy(), mesh_mm=err.cpu().numpy()*1000, joint_px=px.cpu().numpy())