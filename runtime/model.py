"""Active helpers copied from tested v6; new case entry point is case_run.py."""

from pathlib import Path

import inspect

import torch

import torch.nn.functional as F

from common import digest, read_json

from aggregation_network import AggregationNetwork

class Features:
    def __init__(self,unet,idxs=None):
        self.values={}; self.handles=[]; self.layers=[]
        modules=[r for block in unet.up_blocks for r in block.resnets]
        idxs=list(range(len(modules))) if idxs is None else list(idxs)
        for j in idxs:
            m=modules[j]; self.layers.append((j,m.conv2.out_channels))
            self.handles.append(m.conv2.register_forward_hook(self._save(j)))
    def _save(self,j):
        def capture(m,inputs,out): self.values[j]=out
        return capture
    def tensor(self,size):
        if set(self.values)!={j for j,c in self.layers}: raise RuntimeError("Incomplete feature capture")
        return torch.cat([F.interpolate(self.values[j],size=size,mode="bilinear",align_corners=False)
                          for j,c in self.layers],dim=1)
    def clear(self): self.values.clear()
    def close(self):
        for h in self.handles:h.remove()
        self.clear()

def load_head(path,pipe,*,shared_hooks=None,depth=False,keypoint=False):
    # Only the official/locally trained trusted readout checkpoint is allowed here.
    saved=torch.load(path,map_location="cpu",weights_only=False)
    config=saved["config"]; state=saved["aggregation_network"]
    dims=list(map(int,config["dims"]))
    raw_idxs=config.get("idxs",None)
    idxs=None if raw_idxs is None else list(map(int,raw_idxs))
    indices=list(range(sum(len(block.resnets) for block in pipe.unet.up_blocks))) if idxs is None else idxs
    if keypoint and (shared_hooks is None or [j for j,_ in shared_hooks.layers]!=indices):
        raise RuntimeError("Keypoint checkpoint must use the same SDXL feature layers as RGB pose")
    hooks=shared_hooks if shared_hooks is not None and [j for j,_ in shared_hooks.layers]==indices else Features(pipe.unet,idxs)
    actual=[c for j,c in hooks.layers]
    if dims!=actual: hooks.close(); raise RuntimeError(f"Head/SDXL feature mismatch: {dims} vs {actual}")
    kwargs=dict(config.get("aggregation_kwargs",{}))
    if keypoint:
        if (not kwargs.get("use_output_head",False) or kwargs.get("output_head_channels")!=18
                or kwargs.get("output_head_act",True)):
            raise RuntimeError("Expected the official 18-channel keypoint head without output activation")
    elif not kwargs.get("use_output_head",False) or kwargs.get("output_head_channels",3)!=3:
        hooks.close(); raise RuntimeError("Expected three-channel Spatial output head")
    allowed=set(inspect.signature(AggregationNetwork.__init__).parameters)-{"self","feature_dims","device","projection_dim","save_timestep","num_timesteps"}
    if set(kwargs)-allowed: raise RuntimeError("Unknown official aggregator settings")
    if len(config["save_timestep"])!=1: raise RuntimeError("Expected a single-timestep readout")
    head=AggregationNetwork(feature_dims=dims,device="cuda:0",projection_dim=config["projection_dim"],
                            save_timestep=config["save_timestep"],num_timesteps=config["num_timesteps"],**kwargs)
    head.load_state_dict(state,strict=True); head.float().eval().requires_grad_(False)
    spec=dict(feature_dims=dims,idxs=idxs,checkpoint_sha256=digest(path),
              use_emb=bool(config.get("use_emb",True)),head_origin="official base-SDXL head transferred to SDXL Inpainting")
    if depth:
        dataset=config.get("dataset_args",{})
        if dataset.get("control_type","depth")!="depth" or list(dataset.get("control_range",(-1.,1.)))!=[-1.,1.]:
            raise ValueError("Expected the official MiDaS RGB depth checkpoint with control range [-1, 1]")
        spec["control_range"]=[-1.,1.]
    if keypoint:
        spec.update(output_head_channels=18,output_head_act=False,channel_order='OpenPose18')
    return head,hooks,spec

def forward(pipe,z,t,m,masked,context,extra,hooks=None,head=None,grid=128,use_emb=True,feature_sink=None,depth=None,unet_branches=None,*,keypoint=None):
    if keypoint is not None:
        keypoint_head,keypoint_hooks,keypoint_spec=keypoint
        if head is None or depth is None or keypoint_hooks is not hooks:
            raise ValueError('Keypoint recording requires RGB pose, depth, and shared feature hooks')
        keypoint_parts=[]
    if hooks is not None:hooks.clear()
    scaled=pipe.scheduler.scale_model_input(torch.cat((z,z)),t)
    x=torch.cat((scaled,m,masked),dim=1)
    assert x.shape[1]==9
    x=x.to(pipe.unet.dtype)
    # Each branch has its own frozen conditioning. Sequential calls reduce peak activations.
    raw_parts=[];readouts=[]
    depth_parts=[]
    if depth is not None:
        depth_head,depth_hooks,depth_spec=depth
        depth_hooks.clear()
    sequential=head is not None or feature_sink is not None or depth is not None
    branches=(0,1) if sequential else (None,)
    for branch in branches:
        if hooks is not None:hooks.clear()
        if depth is not None and depth_hooks is not hooks:depth_hooks.clear()
        sample=x if branch is None else x[branch:branch+1]
        ctx=context if branch is None else context[branch:branch+1]
        cond=extra if branch is None else {k:v[branch:branch+1] for k,v in extra.items()}
        raw_parts.append(pipe._colour_unet_original_forward(sample,t,encoder_hidden_states=ctx,added_cond_kwargs=cond,return_dict=False)[0])
        if unet_branches is not None:unet_branches.append(branch)
        if head is not None:
            time=pipe.unet.time_proj(t.expand(1)).to(pipe.unet.dtype)
            emb=pipe.unet.time_embedding(time,None) if use_emb else None
            features=hooks.tensor((grid,grid)).float()
            readouts.append(head(features,emb))
        if depth is not None:
            if depth_spec['use_emb']:
                time=pipe.unet.time_proj(t.expand(1)).to(pipe.unet.dtype)
                depth_emb=pipe.unet.time_embedding(time,None)
            else:depth_emb=None
            depth_features=features if head is not None and depth_hooks is hooks else depth_hooks.tensor((grid,grid)).float()
            depth_parts.append(depth_head(depth_features,depth_emb))
        if keypoint is not None:
            keypoint_emb=None
            if keypoint_spec['use_emb']:
                keypoint_emb=emb if use_emb else pipe.unet.time_embedding(time,None)
            keypoint_parts.append(keypoint_head(features,keypoint_emb))
        if branch == 1 and feature_sink is not None:
            feature_sink()
    raw=torch.cat(raw_parts) if sequential else raw_parts[0]
    u,c=raw.chunk(2);eps=(u+7.5*(c-u)).float()
    if depth is not None:
        output=torch.cat(depth_parts)
        if output.shape!=(2,3,grid,grid) or not torch.isfinite(output).all():raise RuntimeError("Invalid SDXL depth output")
        depth_hooks.clear()
        if head is None:return eps,None,output
    if head is None:return eps,None
    rhat=torch.cat(readouts)
    if rhat.shape!=(2,3,grid,grid) or not torch.isfinite(rhat).all():raise RuntimeError("Invalid SDXL Spatial output")
    if keypoint is not None:
        heatmaps=torch.cat(keypoint_parts)
        if heatmaps.shape!=(2,18,grid,grid) or not torch.isfinite(heatmaps).all():
            raise RuntimeError('Invalid SDXL keypoint heatmaps')
        return eps,rhat,output,heatmaps
    return (eps,rhat,output) if depth is not None else (eps,rhat)

def gaussian_blur(value,sigma):
    if not sigma:return value
    import math
    sigma=float(sigma)
    if not math.isfinite(sigma) or sigma<0:raise ValueError('Invalid Gaussian sigma')
    radius=int(math.ceil(3*sigma))
    x=torch.arange(-radius,radius+1,device=value.device,dtype=value.dtype)
    kernel=torch.exp(-x.square()/(2*sigma*sigma));kernel=kernel/kernel.sum()
    channels=value.shape[1]
    value=F.conv2d(F.pad(value,(radius,radius,0,0),mode='replicate'),
        kernel.view(1,1,1,-1).expand(channels,1,1,-1),groups=channels)
    return F.conv2d(F.pad(value,(0,0,radius,radius),mode='replicate'),
        kernel.view(1,1,-1,1).expand(channels,1,-1,1),groups=channels)

def spatial_loss(rhat,target,support=None,blur_sigma=0.):
    # Identical fixed RGB skeleton target for the two classifier-free branches.
    if blur_sigma:
        rhat=gaussian_blur(rhat.float(),blur_sigma)
        target=gaussian_blur(target.detach().float(),blur_sigma)
    error=(rhat.float()-target.detach()).square()
    if support is None:return error.mean((1,2,3)).sum()
    weight=support.expand_as(error)
    return ((error*weight).sum((1,2,3))/weight.sum((1,2,3)).clamp_min(1)).sum()


def fixed_rgb_target(path):
    """Decode the original T4 fixed raster into its exact float32 tensor."""
    import numpy as np
    from PIL import Image

    with Image.open(path) as image:
        pixels=np.asarray(image.convert('RGB'),np.float32)/255
    if pixels.shape!=(128,128,3):raise ValueError('Fixed target must be a 128-grid RGB raster')
    return torch.from_numpy(pixels.transpose(2,0,1)[None]-.5)

def spatial_region_masks(pixelmask,size=128):
    """Any source pixel touching a readout cell makes that entire cell hidden."""
    hidden=F.adaptive_max_pool2d(pixelmask.float(),(size,size))>0
    return ~hidden,hidden

def occluded_spatial_loss(rhat,target,hidden):
    """Same per-branch RGB mean as split Spatial, restricted to hidden cells."""
    target=target.detach()
    return spatial_loss(torch.where(hidden,rhat,target),target,hidden)

def split_spatial_loss(rhat,visible_target,hidden_target,outside,hidden_weight):
    """Independent RGB means per region, summed over the two CFG branches."""
    import math
    if not math.isfinite(hidden_weight) or hidden_weight<0:
        raise ValueError('Hidden Spatial weight must be finite and nonnegative')
    if outside.dtype!=torch.bool:raise ValueError('Spatial region mask must be boolean')
    visible=spatial_loss(rhat,visible_target,outside)
    hidden=spatial_loss(rhat,hidden_target,~outside)
    return visible+hidden_weight*hidden,visible,hidden
