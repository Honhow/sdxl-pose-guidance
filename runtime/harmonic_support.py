"""Harmonic RGB border correction for inspection images."""

import numpy as np


def dst(a,axis):
    n=a.shape[axis];shape=list(a.shape);shape[axis]=2*(n+1)
    ext=np.zeros(shape,dtype=np.float64)
    take=[slice(None)]*a.ndim;take[axis]=slice(1,n+1);ext[tuple(take)]=a
    take[axis]=slice(n+2,None);ext[tuple(take)]=-np.flip(a,axis=axis)
    f=-np.fft.fft(ext,axis=axis).imag;take[axis]=slice(1,n+1)
    return f[tuple(take)]


def harmonic(top,bottom,left,right):
    h=left.shape[0];w=top.shape[0]
    rhs=np.zeros((h,w,3),dtype=np.float64)
    rhs[0]+=top;rhs[-1]+=bottom;rhs[:,0]+=left;rhs[:,-1]+=right
    eigen=4-2*np.cos(np.pi*np.arange(1,h+1)/(h+1))[:,None]-2*np.cos(np.pi*np.arange(1,w+1)/(w+1))[None,:]
    answer=dst(dst(dst(dst(rhs,0),1)/eigen[...,None],0),1)/(4*(h+1)*(w+1))
    return answer
