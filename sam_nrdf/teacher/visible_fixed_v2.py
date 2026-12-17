"""Offline only, CPU. Can deterministic constraints / IK improve teacher P on the 100 masked COCO images?
Annotations at VISIBLE joints act as a perfect 2D detector (upper bound); hidden annotations are used only for scoring."""
import json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.optimize import least_squares
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial.transform import Rotation as Rot
sys.stdout.reconfigure(encoding='utf-8')
(Path(__file__).parent/'ik_poses_v2').mkdir(exist_ok=True)
X = Path(os.environ.get('POSEGUIDANCE_DATA', '.')); B = X/'20261215_confidence/coco100n20_20261215_144137_ws2'
T = json.loads((X/'20261216_nrdf_teacher_step/truth.json').read_text(encoding='utf-8'))
PAR = [-1,0,0,0,1,2,3,4,5,6,7,8,9,9,9,12,13,14,16,17,18,19,20,21]
OP = {2:17,3:19,4:21,5:16,6:18,7:20,8:2,9:5,10:8,11:1,12:4,13:7}
J = {17:((1,0,0),(0,0,1)),18:((-1,0,0),(0,0,1)),3:((0,-1,0),(0,0,-1)),4:((0,-1,0),(0,0,-1))}
J = {k:(np.array(a,float),np.array(b,float)) for k,(a,b) in J.items()}
R_ = lambda q: Rot.from_quat(np.roll(q,-1,-1)).as_matrix()
ang = lambda u,v: float(np.degrees(np.arccos(np.clip(u@v/np.linalg.norm(u)/np.linalg.norm(v),-1,1))))
def fk(R, rest, root):
    G=[R[0]]; x=[root]
    for j in range(1,22): p=PAR[j]; x.append(x[p]+G[p]@rest[j]); G.append(G[p]@R[j])
    return np.array(x)
def flex(R):
    out={}
    for k,(b,f) in J.items(): d=R[k+1]@b; out[k]=np.degrees(np.arctan2(d@f,d@b))
    return out
rows=[]; stat=[]; draw={}
for n,t in T.items():
    P=dict(np.load(B/'poses'/n/'P.npz')); hole=np.asarray(Image.open(B/'runtime_inputs'/n/'mask.png').convert('L'))>127
    dist=distance_transform_edt(~hole)
    R0=R_(P['q24'][:22]); x0=P['joints3d_m'][:22]; G=[R0[0]]
    rest=np.zeros((22,3))
    for j in range(1,22): rest[j]=G[PAR[j]].T@(x0[j]-x0[PAR[j]]); G.append(G[PAR[j]]@R0[j])
    uv=lambda x:(x[:,:2]/x[:,2:])*P['focal']+P['principal']
    off=x0[0] if x0[0,2]>1 else P['root']; 
    assert np.abs(uv(fk(R0,rest,off))-P['uvtarget'][:22]).max()<1.5,n
    inside=lambda q: 0<=q[0]<1024 and 0<=q[1]<1024 and hole[int(q[1]),int(q[0])]
    d_at=lambda q: float(map_coordinates(dist,[[np.clip(q[1],0,1023)],[np.clip(q[0],0,1023)]],order=1)[0])+max(0,-q[0],q[0]-1023,-q[1],q[1]-1023)
    anch=[(OP[k],np.array(p)) for k,p in enumerate(t['xy']) if p is not None and k in OP and not inside(p)]
    target=sorted({OP[k] for b in t['primary'] for k in b if k in OP and inside(t['xy'][k])})   # hidden by construction of the benchmark
    def err(x):
        u=uv(x); return np.mean([ang(u[OP[b]]-u[OP[a]],np.subtract(t['xy'][b],t['xy'][a])) for a,b in t['primary']])
    u0=P['uvtarget'][:22]
    vis=[float(np.linalg.norm(u0[j]-a)) for j,a in anch if j not in (1,2)]
    size=np.ptp(u0,axis=0); diag=float(np.hypot(*size))
    ends=[c for c in target if c in (4,5,18,19)]; child={4:7,5:8,18:20,19:21}
    two=[c for c in ends if any(j==child[c] for j,_ in anch)]
    r=dict(case=n,limb=t['limb'],P=err(x0 if x0[0,2]>1 else fk(R0,rest,off)),vis=vis,diag=diag,out=max([d_at(u0[j]) for j in target],default=0),
           hidden_joints=len(target),both_ends_visible=bool(two),over=max([-v for k,v in flex(R0).items() if (k+1 in target or {4:7,5:8,18:20,19:21}[k+1] in target)],default=0))
    keep=[j for j in range(22) if j not in target and not inside(u0[j]) and 0<=u0[j][0]<1024 and 0<=u0[j][1]<1024]
    sg=[30,10,5]
    def solve(use_anchor,use_rule):
        def build(v):
            D=Rot.from_rotvec(v[:66].reshape(22,3)).as_matrix(); return D@R0, off+v[66:69]
        def res(v):
            R,ro=build(v); u=uv(fk(R,rest,ro)); w=[v[:66]/np.radians(20),v[66:69]/.2]
            if use_anchor:
                for j,a in anch:
                    e=(u[j]-a)/(30 if j in (1,2) else 10); m=np.linalg.norm(e); w.append(e*np.sqrt(2*(np.sqrt(1+m*m/9)-1)*9)/max(m,1e-9))
            if use_rule:
                w.append(np.array([d_at(u[j])/sg[1] for j in target])); w.append(np.array([max(0,-a-9.5)/sg[2] for a in flex(R).values()]))
            w.append(((u[keep]-u0[keep])/sg[0]).ravel())   # visible joints of P stay (smooth, tightened in stages)
            return np.concatenate(w)
        def jac(v):
            f=res(v); return np.column_stack([(res(v+1e-3*e)-f)/1e-3 for e in np.eye(69)])
        best=None
        for start in range(3):      # zero, and two random restarts of the hidden chain
            v=np.zeros(69)
            if start: v[:66]=np.random.default_rng(start).normal(0,.25,66)*np.isin(np.repeat(np.arange(22),3),[q for j in target for q in (j,PAR[j])])
            for sg[:] in ((30,10,5),(10,5,2),(3,2,1)): s=least_squares(res,v,jac=jac,max_nfev=80); v=s.x
            if best is None or s.cost<best.cost: best=s
        s=best;R,ro=build(s.x); u=uv(fk(R,rest,ro))
        stat.append((max([d_at(u[j]) for j in target],default=0),float(np.median([np.linalg.norm(u[j]-a) for j,a in anch if j not in (1,2)] or [0])),s.status))
        x=fk(R,rest,ro); over=max([-v for k,v in flex(R).items() if (k+1 in target or {4:7,5:8,18:20,19:21}[k+1] in target)],default=0)
        r.update(drift=max([float(np.linalg.norm(u[j]-u0[j])) for j in keep],default=0),out_after=stat[-1][0],over_after=float(over),status=int(s.status),n_keep=len(keep),
                 turn=float(np.degrees(np.linalg.norm(s.x[:66].reshape(22,3),axis=1)).max()),move=max(float(np.linalg.norm(u[j]-u0[j])) for j in target))
        r['ok']=bool(r['drift']<=6 and r['out_after']<=10 and over<=11 and (x[:,2]>0).all()); r['solved']=err(x)
        np.savez(Path(__file__).parent/'ik_poses_v2'/f'{n}.npz',R=R,xyz=x,uv=u)
        draw[n]=(u0,u,t,r); return r['solved'] if r['ok'] else r['P']
    if r['over']<=10 and r['out']<=10: continue
    r['rule']=solve(0,1); rows.append(r)
    print(n,{k:(round(v,1) if isinstance(v,float) else v) for k,v in r.items() if k!='vis'},flush=True)
from PIL import ImageDraw
W=384; sheet=Image.new('RGB',(W*7,(W+22)*((len(draw)+6)//7)),'white'); D=ImageDraw.Draw(sheet)
for i,(n,(a,b,t,r)) in enumerate(draw.items()):
    im=Image.open(B/'runtime_inputs'/n/'available_rgb.png').convert('RGB'); m=np.asarray(Image.open(B/'runtime_inputs'/n/'mask.png').convert('L'))>127
    z=np.asarray(im).copy(); z[m]=110; im=Image.fromarray(z); g=ImageDraw.Draw(im)
    for u,c,w in ((a,(255,40,40),14),(b,(40,230,60),8)):
        for p,q in ((17,19),(19,21),(16,18),(18,20),(2,5),(5,8),(1,4),(4,7)): g.line([tuple(u[p]),tuple(u[q])],fill=c,width=w)
    for p,q in t['primary']: g.line([tuple(t['xy'][p]),tuple(t['xy'][q])],fill=(255,255,255),width=8)
    x,y=(i%7)*W,(i//7)*(W+22); sheet.paste(im.resize((W,W)),(x,y+22)); D.text((x+4,y+5),f"{n[5:8]} {r['P']:.0f} -> {r['rule']:.0f} deg  out {r['out']:.0f}>{r['out_after']:.0f} over {max(0,r['over']):.0f}>{max(0,r['over_after']):.0f} drift {r['drift']:.0f} {'OK' if r['ok'] else 'KEEP P'}",fill='black')
sheet.save(Path(__file__).parent/'rule_active_visible_fixed_v2.jpg',quality=88); print(len(draw),sheet.size)

(Path(__file__).parent/'rows_visible_fixed_v2.json').write_text(json.dumps(rows,default=float),encoding='utf-8')
print('case P solved used | out over drift | after move turn status ok')
for r in rows: print(r['case'][5:8],r['limb'],*(round(float(r[k]),1) for k in ('P','solved','rule','out','out_after','over','over_after','drift','move','turn')),r['n_keep'],r['status'],r['ok'])
ok=[r for r in rows if r['ok']]; dv=np.array([r['rule']-r['P'] for r in rows]+[0]*(100-len(rows)))
def ci(v): v=np.asarray(v,float); i=np.random.default_rng(0).integers(0,len(v),(10000,len(v))); return '%+.2f [%+.2f,%+.2f] better/worse>3: %d/%d >1: %d/%d'%(v.mean(),*np.percentile(v[i].mean(1),[2.5,97.5]),(v<-3).sum(),(v>3).sum(),(v<-1).sum(),(v>1).sum())
print('triggered',len(rows),'accepted',len(ok)); print('all 100, fallback to P:',ci(dv)); print('triggered:',ci(dv[:len(rows)])); print('accepted:',ci([r['rule']-r['P'] for r in ok])); print('triggered, no fallback:',ci([r['solved']-r['P'] for r in rows]))
for nme,f in (('only out',lambda r:r['over']<=10),('hyperext',lambda r:r['over']>10)): print(nme,sum(map(f,rows)),ci([r['rule']-r['P'] for r in rows if f(r)]))


