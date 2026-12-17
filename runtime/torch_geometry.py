"""Small explicit differentiable rotation/FK functions, no learned estimator."""
import torch
import torch.nn.functional as F
from geometry import PARENTS
def qmat(q):
    q=F.normalize(q,dim=-1);w,x,y,z=q.unbind(-1)
    return torch.stack((1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),
        2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)),-1).reshape(q.shape[:-1]+(3,3))
def mquat(m):
    # Branch-selected stable matrix-to-wxyz conversion. Clamps avoid NaN gradients
    # in unused square-root branches; branch validity is tested by FD on server.
    a,b,c=m[...,0,0],m[...,1,1],m[...,2,2]
    sq=torch.stack((1+a+b+c,1+a-b-c,1-a+b-c,1-a-b+c),-1).clamp_min(1e-12).sqrt()
    choices=torch.stack((torch.stack((sq[...,0]**2,m[...,2,1]-m[...,1,2],m[...,0,2]-m[...,2,0],m[...,1,0]-m[...,0,1]),-1),
        torch.stack((m[...,2,1]-m[...,1,2],sq[...,1]**2,m[...,0,1]+m[...,1,0],m[...,0,2]+m[...,2,0]),-1),
        torch.stack((m[...,0,2]-m[...,2,0],m[...,0,1]+m[...,1,0],sq[...,2]**2,m[...,1,2]+m[...,2,1]),-1),
        torch.stack((m[...,1,0]-m[...,0,1],m[...,0,2]+m[...,2,0],m[...,1,2]+m[...,2,1],sq[...,3]**2),-1)),-2)
    choices=choices/(2*sq[...,None].clamp_min(1e-8));idx=sq.argmax(-1)
    q=choices.gather(-2,idx[...,None,None].expand(idx.shape+(1,4))).squeeze(-2)
    q=F.normalize(q,dim=-1);return torch.where(q[...,:1]<0,-q,q)
def fk(rest,r):
    jj=[rest[0]];rr=[r[0]]
    for j in range(1,24):
        p=int(PARENTS[j]);jj.append(jj[p]+rr[p]@(rest[j]-rest[p]));rr.append(rr[p]@r[j])
    joints=torch.stack(jj);return joints-joints[:1]
def project(joints,root,focal,principal):
    xyz=joints+root
    if not bool(torch.isfinite(xyz).all()) or bool((xyz[:,2]<=1e-4).any()):raise RuntimeError('Invalid/nonpositive projection depth')
    return xyz[:,:2]/xyz[:,2:]*focal+principal
def track(q,target):
    q=F.normalize(q,dim=-1);target=target.detach()
    return torch.minimum((q-target).square().sum(-1),(q+target).square().sum(-1)).mean()

def direct_prior_pose(q, fixed, rotations):
    hidden = torch.zeros_like(q[:, :1], dtype=torch.bool)
    hidden[rotations] = True
    return torch.where(hidden, q, fixed.detach()).unsqueeze(0)
