from pathlib import Path
from types import SimpleNamespace
import json,torch
from spatial_update import global_loss,mask_rms,rms_candidate,step_size_at,install
torch.manual_seed(13)
r=torch.randn(2,3,3,4,requires_grad=True);target=torch.randn(1,3,3,4)
old=(r.float()-target.detach()).square().mean((1,2,3)).sum();new=global_loss(r,target)
assert torch.equal(old,new)
assert torch.equal(torch.autograd.grad(old,r,retain_graph=True)[0],torch.autograd.grad(new,r)[0])
mask=torch.zeros(1,1,3,4);mask[:,:,:,:2]=1
origin=torch.randn(1,4,3,4);gradient=torch.randn_like(origin);known=~mask.bool().expand_as(origin)
tables={}
for mode in ('reciprocal','exponential','exponential_zero'):
 curve=[step_size_at(mode,s) for s in range(1,51)]
 assert curve[0]==1 and abs(curve[-1]-(0. if mode=='exponential_zero' else .02))<1e-12
 assert all(a>b for a,b in zip(curve,curve[1:]))
 table=[]
 for step in range(5,51,5):
  eta=step_size_at(mode,step);after,_=rms_candidate(origin,gradient,mask,eta)
  assert torch.equal(after[known].view(torch.uint8),origin[known].view(torch.uint8))
  assert abs(float(mask_rms(after-origin,mask))-eta)<1e-6
  table.append(dict(sampling_step=step,eta=eta))
 tables[mode]=table
assert abs(step_size_at('reciprocal',5)-.2)<1e-12
assert abs(step_size_at('exponential',5)-.02**(4/49))<1e-12
class Controller:
 def __init__(self):
  self.common={'mask':mask};self.pipe=SimpleNamespace(scheduler=SimpleNamespace(step_index=4))
  self.spatial_optimizer='rms';self.spatial_step_size=1.;self.spatial_schedule='reciprocal'
 def evaluate(self,value,t,sigma):return None,torch.cat((value[:,:3].sin(),value[:,:3].sin()),0),None
 def spatial_step(self,*args):raise AssertionError('Original optimizer must not run')
install(Controller);probe=Controller()
_,info=probe.spatial_step(torch.zeros_like(origin),torch.tensor(951.),None,torch.ones(1,3,3,4))
assert info['sampling_step']==5 and info['spatial_step_size']==.2
assert abs(info['spatial_actual_update_rms']-.2)<1e-6 and not info['backtracking']
probe.spatial_schedule='exponential_zero';probe.pipe.scheduler.step_index=49
origin2=torch.zeros_like(origin)
result,info=probe.spatial_step(origin2,torch.tensor(501.),None,torch.ones(1,3,3,4))
assert torch.equal(result,origin2) and info['spatial_step_size']==0 and not info['step_applied']
record=dict(exponential_zero_exact_endpoint=True,passed=True,original_loss_and_gradient_unchanged=True,denoising_step_not_update_count=True,
 schedule_endpoints_correct=True,strictly_decreasing_from_step_1=True,known_latent_bytes_unchanged=True,
 actual_rms_matches_each_scheduled_step=True,first_active_step_is_5=True,integrated_scheduler_index_mapping_passed=True,
 no_backtracking=True,applied_steps=tables)
Path(__file__).with_name('spatial_update_checks.json').write_text(json.dumps(record,indent=2));print(json.dumps(record))
