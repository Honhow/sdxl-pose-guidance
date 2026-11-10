"""Exact fixed OpenCV bilinear operator, represented as four torch gathers.

Parity-coded coordinate probes recover the actual OpenCV corner weights and
integer indices, including border handling. This is a linear-operator VJP,
not a straight-through estimator or grid_sample approximation.
"""
import numpy as np
def native_operator(transform,rgb,bbox):
    import cv2
    from hybrik.utils.transforms import get_affine_transform
    native,adjusted,center=transform.test_transform((rgb*255).astype(np.float32),list(bbox))
    bb=np.asarray(adjusted,np.float64);c=(bb[:2]+bb[2:])/2;s=bb[2:]-bb[:2]
    oh,ow=map(int,native.shape[1:]);M=get_affine_transform(c,s,0,[ow,oh])
    h,w=rgb.shape[:2];yy,xx=np.mgrid[:h,:w];indices=[];weights=[]
    for iy in (0,1):
        for ix in (0,1):
            mask=((xx%2==ix)&(yy%2==iy)).astype(np.float32)
            coded=np.stack((mask,mask*xx,mask*yy),-1).astype(np.float32)
            v=cv2.warpAffine(coded,M,(ow,oh),flags=cv2.INTER_LINEAR)
            weight=v[:,:,0];nz=weight>0
            x=np.zeros_like(xx[:oh,:ow],dtype=np.int64);y=np.zeros_like(x)
            x[nz]=np.rint(v[:,:,1][nz]/weight[nz]).astype(np.int64)
            y[nz]=np.rint(v[:,:,2][nz]/weight[nz]).astype(np.int64)
            if ((x[nz]<0)|(x[nz]>=w)|(y[nz]<0)|(y[nz]>=h)).any():raise RuntimeError('Invalid native crop corner')
            indices.append((y*w+x).reshape(-1));weights.append(weight.reshape(-1))
    return dict(indices=np.stack(indices),weights=np.stack(weights),shape=(oh,ow),
        adjusted_bbox=bb,principal=np.asarray(center,np.float32),native=native.numpy())
def apply(rgb,operator):
    import torch
    flat=rgb.reshape(3,-1)
    idx=torch.as_tensor(operator['indices'],device=rgb.device,dtype=torch.long)
    wt=torch.as_tensor(operator['weights'],device=rgb.device,dtype=rgb.dtype)
    warped=(flat[:,idx]*wt[None]).sum(1).reshape(3,*operator['shape'])
    mean=rgb.new_tensor([.406,.457,.480])[:,None,None];std=rgb.new_tensor([.225,.224,.229])[:,None,None]
    return (warped-mean)/std
