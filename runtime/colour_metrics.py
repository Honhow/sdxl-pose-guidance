"""Descriptive colour only; generic masked area and visible boundary ring."""
import hashlib
import numpy as np
from PIL import Image,ImageFilter
_cache={}
def actual_steps(arm):return min(int(arm['steps']*arm['strength']),arm['steps'])
def measure(image,source,mask):
    image=np.asarray(image);source=np.asarray(source);mask=np.asarray(mask,bool)
    if image.shape!=(1024,1024,3) or source.shape!=image.shape or mask.shape!=image.shape[:2] or not mask.any():raise ValueError('Invalid colour inputs')
    key=hashlib.sha256(mask.tobytes()).hexdigest()
    if key not in _cache:
        enlarged=np.asarray(Image.fromarray(mask.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(33)))>0
        _cache[key]=enlarged&~mask
    ring=_cache[key]
    avg=image[mask].astype(float).mean(0)
    ref=source[ring].astype(float).mean(0) if ring.any() else source[~mask].astype(float).mean(0)
    return dict(mask_mean_r=float(avg[0]),mask_mean_g=float(avg[1]),mask_mean_b=float(avg[2]),
        mask_r_minus_b=float(avg[0]-avg[2]),visible_ring_r_minus_b=float(ref[0]-ref[2]),
        mask_vs_visible_ring_warm_difference=float(avg[0]-avg[2]-ref[0]+ref[2]),
        ground_r_minus_b=float(avg[0]-avg[2]))  # Legacy log key; support is the full mask, not a ground-surface estimate.
