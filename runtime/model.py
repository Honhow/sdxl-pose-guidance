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

def load_head(path,pipe):
    # Only the official/locally trained trusted readout checkpoint is allowed here.
    saved=torch.load(path,map_location="cpu",weights_only=False)
    config=saved["config"]; state=saved["aggregation_network"]
    dims=list(map(int,config["dims"]))
    raw_idxs=config.get("idxs",None)
    idxs=None if raw_idxs is None else list(map(int,raw_idxs))
    hooks=Features(pipe.unet,idxs)
    actual=[c for j,c in hooks.layers]
    if dims!=actual: hooks.close(); raise RuntimeError(f"Head/SDXL feature mismatch: {dims} vs {actual}")
    kwargs=dict(config.get("aggregation_kwargs",{}))
    if not kwargs.get("use_output_head",False) or kwargs.get("output_head_channels",3)!=3:
        hooks.close(); raise RuntimeError("Expected three-channel Spatial output head")
    allowed=set(inspect.signature(AggregationNetwork.__init__).parameters)-{"self","feature_dims","device","projection_dim","save_timestep","num_timesteps"}
    if set(kwargs)-allowed: raise RuntimeError("Unknown official aggregator settings")
    if len(config["save_timestep"])!=1: raise RuntimeError("Expected a single-timestep readout")
    head=AggregationNetwork(feature_dims=dims,device="cuda:0",projection_dim=config["projection_dim"],
                            save_timestep=config["save_timestep"],num_timesteps=config["num_timesteps"],**kwargs)
    head.load_state_dict(state,strict=True); head.float().eval().requires_grad_(False)
    return head,hooks,dict(feature_dims=dims,idxs=idxs,checkpoint_sha256=digest(path),
                           use_emb=bool(config.get("use_emb",True)),head_origin="official base-SDXL head transferred to SDXL Inpainting")

def forward(pipe,z,t,m,masked,context,extra,hooks=None,head=None,grid=128,use_emb=True):
    if hooks is not None:hooks.clear()
    scaled=pipe.scheduler.scale_model_input(torch.cat((z,z)),t)
    x=torch.cat((scaled,m,masked),dim=1)
    assert x.shape[1]==9
    x=x.to(pipe.unet.dtype)
    # Each branch has its own frozen conditioning. Sequential calls reduce peak activations.
    raw_parts=[];readouts=[]
    branches=(0,1) if head is not None else (None,)
    for branch in branches:
        if hooks is not None:hooks.clear()
        sample=x if branch is None else x[branch:branch+1]
        ctx=context if branch is None else context[branch:branch+1]
        cond=extra if branch is None else {k:v[branch:branch+1] for k,v in extra.items()}
        raw_parts.append(pipe._colour_unet_original_forward(sample,t,encoder_hidden_states=ctx,added_cond_kwargs=cond,return_dict=False)[0])
        if head is not None:
            time=pipe.unet.time_proj(t.expand(1)).to(pipe.unet.dtype)
            emb=pipe.unet.time_embedding(time,None) if use_emb else None
            readouts.append(head(hooks.tensor((grid,grid)).float(),emb))
    raw=torch.cat(raw_parts) if head is not None else raw_parts[0]
    u,c=raw.chunk(2);eps=(u+7.5*(c-u)).float()
    if head is None:return eps,None
    rhat=torch.cat(readouts)
    if rhat.shape!=(2,3,grid,grid) or not torch.isfinite(rhat).all():raise RuntimeError("Invalid SDXL Spatial output")
    return eps,rhat

def spatial_loss(rhat,target):
    # Identical fixed RGB skeleton target for the two classifier-free branches.
    return (rhat.float()-target.detach()).square().mean((1,2,3)).sum()
