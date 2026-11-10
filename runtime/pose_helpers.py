"""Fixed-support metrics and deterministic, known-region pose association."""
import numpy as np

def normalized_points(points):
    out=[]
    for p in list(points)[:18]:
        if p is None:out.append(None);continue
        x,y=float(p["x"]),float(p["y"])
        out.append(dict(x=x,y=y) if np.isfinite([x,y]).all() and 0<=x<=1 and 0<=y<=1 else None)
    return (out+[None]*18)[:18]

def in_mask(p,mask):
    y=min(int(p["y"]*mask.shape[0]),mask.shape[0]-1)
    x=min(int(p["x"]*mask.shape[1]),mask.shape[1]-1)
    return bool(mask[y,x])

def choose_pose(candidates,mask,source_points=None):
    candidates=[normalized_points(p) for p in candidates]
    counts=[sum(p is not None for p in pts) for pts in candidates]
    valid=[i for i,n in enumerate(counts) if n>0]
    if not valid:return None,"no_detection"
    anchors=[] if source_points is None else [j for j,p in enumerate(source_points) if p is not None and not in_mask(p,mask)]
    if anchors:
        scores=[]
        for i in valid:
            pairs=[(source_points[j],candidates[i][j]) for j in anchors if candidates[i][j] is not None]
            if pairs:
                distance=np.mean([np.hypot(a["x"]-b["x"],a["y"]-b["y"]) for a,b in pairs])
                score=float(distance)+.25*(1-len(pairs)/len(anchors))
                scores.append((score,-len(pairs),-counts[i],i))
        if scores:return min(scores)[-1],"matched_known_region_anchors"
    return max(valid,key=lambda i:(counts[i],-i)),"most_visible_joints_unanchored"

def pose_comparison(source,actual,mask):
    wanted=[j for j,p in enumerate(source) if p is not None and in_mask(p,mask)]
    matches=[j for j in wanted if actual[j] is not None]
    distances=[float(np.hypot(source[j]["x"]-actual[j]["x"],source[j]["y"]-actual[j]["y"])) for j in matches]
    return dict(source_mask_joint_count=len(wanted), matched_mask_joint_count=len(matches),
                missing_mask_joint_indices=[j for j in wanted if actual[j] is None],
                matched_mask_joint_mean_image_diagonal_fraction=(float(np.mean(distances))/np.sqrt(2) if distances else None),
                note="OpenPose-to-OpenPose 2D pseudo-reference, matched joints only; missing joints are listed separately, not assigned zero error")

def regional(error,support):return float(error[support].mean()) if support.any() else None

def readout_metrics(raw,oracle,own,mask):
    raw=np.asarray(raw,np.float64);oracle=np.asarray(oracle,np.float64)
    if raw.shape!=(3,128,128) or oracle.shape!=raw.shape or not np.isfinite(raw).all():raise ValueError("Invalid pose map")
    mask=np.asarray(mask,bool)
    if mask.shape!=(128,128):raise ValueError("Invalid mask grid")
    # Raw values are in [-.5,.5] target coordinates; never clip for metrics.
    foreground=(oracle+.5).max(0)>10/255
    support=foreground&mask
    error=np.square(raw-oracle).mean(0)
    black_error=np.square(-.5-oracle).mean(0)
    erased=oracle.copy();erased[:,mask]=-.5
    erased_error=np.square(raw-erased).mean(0)
    result=dict(global_oracle_mse=float(error.mean()),mask_oracle_mse=regional(error,mask),
                mask_oracle_skeleton_mse=regional(error,support),mask_oracle_skeleton_pixels=int(support.sum()),
                black_readout_oracle_skeleton_mse=regional(black_error,support),
                erased_target_on_same_oracle_support_mse=regional(erased_error,support),
                oracle_vs_erased_target_margin=regional(erased_error-error,support),
                raw_min=float(raw.min()),raw_max=float(raw.max()),display_clip_fraction=float(((raw<-.5)|(raw>.5)).mean()),
                own_openpose_mask_skeleton_mse=None,own_openpose_mask_skeleton_pixels=0)
    if own is not None:
        own=np.asarray(own,np.float64)
        if own.shape!=raw.shape:raise ValueError("Own-pose target shape mismatch")
        own_support=((own+.5).max(0)>10/255)&mask
        result["own_openpose_mask_skeleton_mse"]=regional(np.square(raw-own).mean(0),own_support)
        result["own_openpose_mask_skeleton_pixels"]=int(own_support.sum())
    return result
