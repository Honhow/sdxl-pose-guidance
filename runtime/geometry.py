"""Independent quaternion, skeletal FK and image-projection math. No model imports."""
import numpy as np

PARENTS=np.array([-1,0,0,0,1,2,3,4,5,6,7,8,9,9,9,12,13,14,16,17,18,19,20,21])
LINKS=[(int(p),j) for j,p in enumerate(PARENTS) if p>=0]
# (SMPL joint index, OpenPose18 joint index); no face/neck proxy correspondences.
LANDMARKS=[(16,5),(18,6),(20,7),(17,2),(19,3),(21,4),
           (1,11),(4,12),(7,13),(2,8),(5,9),(8,10)]
SWAP={2:5,3:6,4:7,5:2,6:3,7:4}

def unit(q):
    q=np.asarray(q,np.float64);n=np.linalg.norm(q,axis=-1,keepdims=True)
    if not np.isfinite(q).all() or (n<1e-9).any():raise ValueError('Invalid quaternion')
    return q/n

def qmat(q):
    q=unit(q);w,x,y,z=np.moveaxis(q,-1,0)
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),
                     2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),
                     2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],axis=-1).reshape(q.shape[:-1]+(3,3))

def mquat(m):
    a=np.asarray(m,np.float64);out=[]
    if a.shape[-2:]!=(3,3):raise ValueError('Expected rotation matrices')
    eye=np.eye(3)
    if np.max(np.abs(a@np.swapaxes(a,-1,-2)-eye))>2e-3 or np.max(np.abs(np.linalg.det(a)-1))>2e-3:
        raise ValueError('Non-orthonormal rotations')
    for r in a.reshape(-1,3,3):
        trace=np.trace(r)
        if trace>0:
            s=2*np.sqrt(trace+1);q=[s/4,(r[2,1]-r[1,2])/s,(r[0,2]-r[2,0])/s,(r[1,0]-r[0,1])/s]
        else:
            k=int(np.argmax(np.diag(r)))
            if k==0:
                s=2*np.sqrt(max(0,1+r[0,0]-r[1,1]-r[2,2]));q=[(r[2,1]-r[1,2])/s,s/4,(r[0,1]+r[1,0])/s,(r[0,2]+r[2,0])/s]
            elif k==1:
                s=2*np.sqrt(max(0,1+r[1,1]-r[0,0]-r[2,2]));q=[(r[0,2]-r[2,0])/s,(r[0,1]+r[1,0])/s,s/4,(r[1,2]+r[2,1])/s]
            else:
                s=2*np.sqrt(max(0,1+r[2,2]-r[0,0]-r[1,1]));q=[(r[1,0]-r[0,1])/s,(r[0,2]+r[2,0])/s,(r[1,2]+r[2,1])/s,s/4]
        out.append(q)
    q=unit(np.array(out).reshape(a.shape[:-2]+(4,)))
    return np.where(q[...,:1]<0,-q,q)

def axis_angle(q):
    q=unit(q);q=np.where(q[...,:1]<0,-q,q)
    n=np.linalg.norm(q[...,1:],axis=-1,keepdims=True)
    angle=2*np.arctan2(n,q[...,:1])
    return q[...,1:]*np.divide(angle,n,out=np.full_like(n,2.),where=n>1e-10)

def qangles(a,b):
    a,b=unit(a),unit(b);x=np.linalg.norm(a-b,axis=-1);y=np.linalg.norm(a+b,axis=-1)
    return np.degrees(4*np.arctan2(np.minimum(x,y),np.maximum(x,y)))

def fk(rest,rotations,parents=PARENTS):
    rest=np.asarray(rest,np.float64);r=np.asarray(rotations,np.float64)
    if rest.shape!=(24,3) or r.shape!=(24,3,3) or not np.isfinite(rest).all():raise ValueError('Invalid skeletal FK inputs')
    p=np.asarray(parents,np.int64)
    if not np.array_equal(p,PARENTS):raise ValueError('Unexpected SMPL kinematic tree')
    joints=np.empty_like(rest);global_r=np.empty_like(r)
    joints[0]=rest[0];global_r[0]=r[0]
    for j in range(1,24):
        parent=p[j];joints[j]=joints[parent]+global_r[parent]@(rest[j]-rest[parent])
        global_r[j]=global_r[parent]@r[j]
    return joints-joints[:1]

def project(joints,root_camera,focal,principal):
    xyz=np.asarray(joints,np.float64)+np.asarray(root_camera,np.float64).reshape(1,3)
    valid=np.isfinite(xyz).all(-1)&(xyz[:,2]>1e-4)
    out=np.full((len(xyz),2),np.nan)
    out[valid]=xyz[valid,:2]/xyz[valid,2:3]*np.asarray(focal)+np.asarray(principal)
    return out,valid

def roi_from_points(points,width,height):
    pts=np.array([[p['x']*width,p['y']*height] for p in points[:18] if p is not None],np.float64)
    if len(pts)<4:return None
    lo=pts.min(0);hi=pts.max(0);span=np.maximum(hi-lo,32);lo-=.15*span;hi+=.15*span
    lo=np.maximum(lo,0);hi=np.minimum(hi,[width,height])
    if min(hi-lo)<32:return None
    return np.r_[lo,hi].tolist()

def landmark_metrics(projected,points,mask,arm_swapped=False):
    h,w=mask.shape;groups={g:[] for g in ('all','known','mask','arms','arms_known','arms_mask')}
    wanted={g:0 for g in groups};missing=[]
    for smpl,op in LANDMARKS:
        idx=SWAP.get(op,op) if arm_swapped else op;p=points[idx]
        if p is None:missing.append(op);continue
        xy=np.array([p['x']*w,p['y']*h]);x=min(w-1,max(0,int(xy[0])));y=min(h-1,max(0,int(xy[1])))
        region='mask' if mask[y,x] else 'known';tags=['all',region]
        if op in SWAP:tags+=['arms','arms_'+region]
        for tag in tags:wanted[tag]+=1
        if not np.isfinite(projected[smpl]).all():missing.append(op);continue
        error=float(np.linalg.norm(projected[smpl]-xy))
        for tag in tags:groups[tag].append(error)
    result=dict(arm_label_hypothesis='swapped' if arm_swapped else 'raw',missing_or_invalid_openpose_indices=missing)
    for group,values in groups.items():
        result[group+'_available_reference_joints']=wanted[group];result[group+'_matched_joints']=len(values)
        result[group+'_mean_error_px']=float(np.mean(values)) if values else None
    result['reference']='Existing independent RGB OpenPose; no confidence values were saved; missing is not zero'
    return result

def self_test():
    rng=np.random.default_rng(282026);q=unit(rng.normal(size=(24,4)))
    assert np.max(np.abs(qmat(q)-qmat(-q)))==0
    assert np.max(np.abs(qmat(mquat(qmat(q)))-qmat(q)))<1e-12
    rest=np.cumsum(rng.normal(size=(24,3))*.1,axis=0)
    js=fk(rest,qmat(q));r=qmat(q)
    for parent,j in LINKS:assert abs(np.linalg.norm(js[j]-js[parent])-np.linalg.norm(rest[j]-rest[parent]))<1e-12
    qq=q.copy();qq[0]=[1,0,0,0];jj=fk(rest,qmat(qq))
    assert not np.allclose(js,jj) # Same21 local rotations do not determine global pose.
    pts,valid=project(np.array([[0.,0.,0.],[1.,2.,0.]]),[0,0,2],[500,500],[100,200])
    np.testing.assert_allclose(pts,[[100,200],[350,700]])
    bad,ok=project(np.zeros((1,3)),[0,0,-1],[500,500],[0,0]);assert not ok[0] and np.isnan(bad).all()
    m=landmark_metrics(np.zeros((24,2)),[None]*18,np.zeros((10,10),bool));assert m['all_mean_error_px'] is None
    # Camera / cropped-UVD negative control, and equal-rotation sign controls.
    bbox=np.array([100.,50.,500.,450.]);principal=np.array([320.,240.]);f=1000/256*(bbox[2:]-bbox[:2]);uv=rng.uniform(-.4,.4,(24,2));depth=rng.uniform(2,4,(24,1))
    image=(uv+.5)*(bbox[2:]-bbox[:2])+bbox[:2];xyz=np.c_[(image-principal)/f*depth,depth]
    projected,_=project(xyz,[0,0,0],f,principal);np.testing.assert_allclose(projected,image,atol=1e-10)
    assert np.max(qangles(q,-q))<1e-10
    return dict(quaternion_sign_roundtrip=True,independent_fk_bone_lengths=True,
                global_orientation_counterexample=True,camera_crop_roundtrip=True,
                nonpositive_depth_rejected=True,missing_reference_not_zero=True)
