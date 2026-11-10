"""Native Spatial updates and explicit HybrIK RGB-VJP feedback; no 3D student."""
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from common import write_json,write_csv
from plan import LR,LINE_SCALES
from model import forward,spatial_loss

def differentiable_rgb(pipe,x0,available,pixelmask):
    sf=float(pipe.vae.config.scaling_factor)
    if getattr(pipe.vae.config,'latents_mean',None) is not None and getattr(pipe.vae.config,'latents_std',None) is not None:
        mu=x0.new_tensor(pipe.vae.config.latents_mean).view(1,4,1,1);sd=x0.new_tensor(pipe.vae.config.latents_std).view(1,4,1,1)
        x0=x0*sd/sf+mu
    else:x0=x0/sf
    rgb=(pipe.vae.decode(x0.float(),return_dict=False)[0].float()/2+.5).clamp(0,1)
    return rgb*pixelmask+available*(1-pixelmask)
def adam(origin,gradient,mask,lr=LR):
    value=origin.detach().clone().requires_grad_(True)
    optimizer=torch.optim.AdamW([value],lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=0)
    value.grad=gradient.detach()*mask
    with torch.no_grad():optimizer.step()
    result=torch.where(mask.bool(),value.detach(),origin.detach());known=~mask.bool().expand_as(origin)
    if not torch.equal(result[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Known latent bytes changed')
    return result
def mask_rms(value,mask):return (value.square().sum()/mask.expand_as(value).sum().clamp_min(1)).sqrt()

class Controller:
    def __init__(self,pipe,head,hooks,spec,common,available,pixelmask,target,client,method,folder):
        self.pipe,self.head,self.hooks,self.spec=pipe,head,hooks,spec
        self.common,self.available,self.pixelmask=common,available,pixelmask
        self.target,self.client,self.method=target,client,method
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        (self.folder/'spatial_readout').mkdir(exist_ok=True);(self.folder/'guidance_target').mkdir(exist_ok=True)
        self.rows=[];self.targets=[]
    def evaluate(self,value,t,sigma,need_rgb=False):
        self.hooks.clear()
        eps,r=forward(self.pipe,value,t,self.common['mask'],self.common['masked_image_latent'],
            self.common['context'],{k:self.common[k] for k in ('text_embeds','time_ids')},self.hooks,self.head,use_emb=self.spec['use_emb'])
        rgb=differentiable_rgb(self.pipe,value-sigma*eps,self.available,self.pixelmask) if need_rgb else None
        return eps,r,rgb
    def spatial_step(self,origin,t,sigma,target):
        with torch.enable_grad(),torch.autograd.graph.save_on_cpu(pin_memory=True):
            value=origin.detach().clone().requires_grad_(True);_,r,_=self.evaluate(value,t,sigma)
            loss=spatial_loss(r,target);g=torch.autograd.grad(loss,value)[0]
        if not bool(torch.isfinite(g).all()):raise RuntimeError('Nonfinite Spatial gradient')
        result=adam(origin,g,self.common['mask'][:1])
        with torch.no_grad():_,rr,_=self.evaluate(result,t,sigma)
        return result,dict(spatial_before=float(loss.detach()),spatial_after=float(spatial_loss(rr,target)),spatial_lr=LR,
            spatial_gradient_norm=float(g.norm()),spatial_displacement_norm=float((result-origin).norm()))
    def target_for(self,value,t,sigma,nrdf,keep=False):
        with torch.no_grad():_,_,rgb=self.evaluate(value,t,sigma,True)
        arrays,info,path=self.client.call('target',rgb,nrdf=nrdf,keep=keep)
        target=torch.from_numpy(arrays['target_raster'].transpose(2,0,1)[None]-.5).to(value)
        return target,arrays,info,path
    def direct_step(self,origin,t,sigma,check=False,keep=False):
        from resource_guard import check as check_resources
        check_resources()
        _,geometry,teacher,target_path=self.target_for(origin,t,sigma,True,keep)
        with torch.enable_grad(),torch.autograd.graph.save_on_cpu(pin_memory=True):
            value=origin.detach().clone().requires_grad_(True);_,_,rgb=self.evaluate(value,t,sigma,True)
            arrays,gradient_info,_=self.client.call('track',rgb,target=str(target_path),backward=True,adapter=True,fd=check,keep=keep)
            if check:write_json(self.folder/'rgb_finite_difference_checks.json',gradient_info)
            if check and not gradient_info.get('rgb_fd_passed',False):raise RuntimeError('Actual HybrIK RGB finite-difference gate failed: '+str(gradient_info.get('rgb_finite_differences')))
            rgb_gradient=torch.from_numpy(arrays['rgb_gradient']).to(rgb)[None]
            gradient=torch.autograd.grad(rgb,value,grad_outputs=rgb_gradient)[0]*self.common['mask'][:1]
        if not bool(torch.isfinite(gradient).all()):raise RuntimeError('Nonfinite full latent VJP')
        if keep:
            np.savez_compressed(self.folder/'direct_chain_input.npz',origin=origin.detach().cpu().numpy(),
                gradient=gradient.detach().cpu().numpy(),mask=self.common['mask'][:1].cpu().numpy())
            write_json(self.folder/'direct_chain_input.json',dict(target=str(target_path),rgb_gradient=gradient_info,
                manually_transported_vjp=True,requires_actual_full_chain_finite_difference=True))
        rms=mask_rms(gradient,self.common['mask'][:1]);before=gradient_info['loss'];records=[]
        result=origin.detach().clone();accepted=False;selected_lr=0.
        visible_slack = getattr(self, 'visible_gate_slack_px', None)
        anchor_indices = geometry['known_smpl_indices']
        anchors = geometry['known_anchors_px']
        initial_error = np.linalg.norm(geometry['uv0'][anchor_indices] - anchors, axis=-1)
        def objective(candidate,return_rgb=False,with_visible=False):
            with torch.no_grad():_,_,pic=self.evaluate(candidate,t,sigma,True)
            arguments = {'visible_anchor_errors': True} if with_visible else {}
            _,info,_=self.client.call('track',pic,target=str(target_path),backward=False,adapter=False,keep=False,**arguments)
            if with_visible:
                return info['loss'], np.asarray(info['visible_anchor_errors_px'])
            return (info['loss'],pic.detach()) if return_rgb else info['loss']
        fd=[]
        if bool(rms>0):
            direction=gradient/rms
            if check:
                from latent_fd_protocol import execute as chain_protocol
                expected=float((gradient.double()*direction.double()).sum())
                base1=objective(origin);base2=objective(origin)
                repeat_noise=abs(base1-base2)
                def evaluate_difference(epsilon):
                    minus,mrgb=objective(origin-epsilon*direction,True);plus,prgb=objective(origin+epsilon*direction,True)
                    numeric=(plus-minus)/(2*epsilon)
                    linear=float((rgb_gradient.double()*(prgb.double()-mrgb.double())).sum())/(2*epsilon)
                    rel=abs(numeric-expected)/max(abs(numeric),abs(expected),1e-12)
                    lrel=abs(linear-expected)/max(abs(linear),abs(expected),1e-12)
                    signal=abs(plus-minus)>max(20*repeat_noise,8*float(np.spacing(np.float32(max(abs(plus),abs(minus))))))
                    return dict(epsilon=epsilon,autograd=expected,central_difference=numeric,relative_error=rel,
                        rgb_linearized_derivative=linear,linearized_relative_error=lrel,signal_resolved=bool(signal),
                        passed=bool(rel<.15 and lrel<.15 and numeric*expected>0 and linear*expected>0 and signal))
                protocol=chain_protocol(evaluate_difference,expected);fd=protocol['records']
                write_json(self.folder/'full_chain_finite_difference_checks.json',dict(**protocol,target=str(target_path),fixed_target=True,baseline_repeat_noise=repeat_noise))
                if not protocol['passed']:raise RuntimeError('Full SDXL/VAE/HybrIK latent-chain finite-difference gate failed: '+str(fd))
            for k in range(LINE_SCALES):
                lr=LR/(2**k);candidate=torch.where(self.common['mask'][:1].bool(),origin-lr*direction,origin).detach()
                increase = None
                if visible_slack is None:
                    after = objective(candidate)
                else:
                    after, error = objective(candidate, with_visible=True)
                    increase = float(np.max(error - initial_error))
                tracking_ok = np.isfinite(after) and after < before - max(1e-12, before * 1e-6)
                visible_ok = increase is None or (np.isfinite(increase) and increase <= visible_slack)
                ok = tracking_ok and visible_ok
                records.append(dict(scale=k,lr=lr,before=before,after=after,accepted=bool(ok),
                    visible_max_error_increase_px=increase if increase is None or np.isfinite(increase) else None,
                    tracking_ok=bool(tracking_ok),visible_ok=bool(visible_ok)))
                if ok:result=candidate;accepted=True;selected_lr=lr;break
        known=~self.common['mask'][:1].bool().expand_as(result)
        if not torch.equal(result[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Direct correction modified known latent bytes')
        info=dict(teacher=teacher,rgb_gradient=gradient_info,full_chain_finite_differences=fd,
            full_latent_gradient_norm=float(gradient.norm()),accepted=accepted,lr=selected_lr,
            trials=records,prior_before=before,prior_after=records[-1]['after'] if accepted else before,
            direct_update_rms=float(mask_rms(result-origin,self.common['mask'][:1])),
            no_spatial_loss_rejection=True,no_percentage_cap=True,visible_gate_slack_px=visible_slack,
            rejected_preserves_spatial=True,manual_cross_process_chain_rule=True)
        return result,info,geometry
    def __call__(self,i,t,z,native_eps):
        sigma=self.pipe.scheduler.sigmas[self.pipe.scheduler.step_index].to(z)
        origin=z.detach().clone();target=self.target;info={};arrays=None
        active = int(round(float(t))) in self.guidance_timesteps
        if active and self.method=='nrdf_only':
            moved,direct,arrays=self.direct_step(origin,t,sigma);info['direct']=direct
            b=(moved-origin).float().flatten()
            info['update_alignment']=dict(spatial_move_norm=0.,nrdf_move_norm=float(b.norm()),displacement_cosine=None,
                interpretation='NRDF-only: no Spatial optimizer step')
        elif active and self.method!='baseline':
            if self.method.startswith('projection_'):
                target,arrays,teacher,path=self.target_for(origin,t,sigma,self.method=='projection_nrdf')
                info['teacher']=teacher
            moved,spatial=self.spatial_step(origin,t,sigma,target);info.update(spatial)
            if self.method=='direct_nrdf':
                spatial_value=moved.clone();moved,direct,arrays=self.direct_step(moved,t,sigma);info['direct']=direct
                a=(spatial_value-origin).float().flatten();b=(moved-spatial_value).float().flatten()
                info['update_alignment']=dict(spatial_move_norm=float(a.norm()),nrdf_move_norm=float(b.norm()),
                    displacement_cosine=float(torch.dot(a,b)/(a.norm()*b.norm())) if bool(a.norm()*b.norm()>0) else None,
                    interpretation='Sequential displacement directions, not gradients at the same point')
        else:moved=origin
        with torch.no_grad():eps,readout,_=self.evaluate(moved,t,sigma)
        if self.method=='baseline' and native_eps is not None:torch.testing.assert_close(eps,native_eps,rtol=0,atol=0)
        known=~self.common['mask'][:1].bool().expand_as(moved)
        if not torch.equal(moved[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Guidance changed known latent bytes')
        display=(readout[1].detach().float()+.5).clamp(0,1).permute(1,2,0).cpu().numpy()
        Image.fromarray(np.rint(display*255).astype(np.uint8)).save(self.folder/'spatial_readout'/('step_%03d.png'%i))
        display=(target[0].detach().float()+.5).clamp(0,1).permute(1,2,0).cpu().numpy()
        if self.method=='nrdf_only':display=np.zeros_like(display)  # No 2D Spatial target is optimized.
        Image.fromarray(np.rint(display*255).astype(np.uint8)).save(self.folder/'guidance_target'/('step_%03d.png'%i))
        if arrays is not None:
            self.targets.append(dict(index=i,**{k:v for k,v in arrays.items() if k in ('q0','qtarget','uv0','uvtarget','q24','root','focal','principal','beta')}))
        write_json(self.folder/('step_%03d.json'%i),info)
        row=dict(index=i,active=bool(active and self.method!='baseline'),known_update_norm=0.,
            latent_update_norm=float((moved-origin).norm()),spatial_updates=int(active and self.method not in ('baseline','nrdf_only')),
            direct_updates=int(info.get('direct',{}).get('accepted',False)),
            teacher_steps=info.get('direct',{}).get('teacher',info.get('teacher',{})).get('accepted_teacher_steps',0))
        from monitoring import spatial_monitor
        row.update(spatial_monitor(readout,self.target,self.pixelmask))
        if 'direct' in info:
            dd=info['direct'];row.update(nrdf_raw_before=dd['teacher']['raw_before'],nrdf_raw_after=dd['teacher']['raw_after'],
                direct_gradient_norm=dd['full_latent_gradient_norm'],direct_accepted=dd['accepted'],direct_lr=dd['lr'],
                tracking_before=dd['prior_before'],tracking_after=dd['prior_after'],**info['update_alignment'])
        elif 'teacher' in info:
            row.update(nrdf_raw_before=info['teacher']['raw_before'],nrdf_raw_after=info['teacher']['raw_after'])
        self.rows.append(row);write_csv(self.folder/'guidance.csv',self.rows)
        self.hooks.clear()
        if i in (0,9,19,20,35,49,50,79,99):print('GUIDANCE',self.method,'i=',i,'move=',row['latent_update_norm'],'direct=',row['direct_updates'],flush=True)
        return moved,eps
    def finish(self):
        if len(self.rows)!=self.expected_steps:raise RuntimeError('Incomplete trajectory observer')
        if self.targets:
            keys=[k for k in self.targets[0] if k!='index']
            np.savez_compressed(self.folder/'hybrik_targets.npz',indices=np.array([r['index'] for r in self.targets]),
                **{k:np.stack([r[k] for r in self.targets]) for k in keys})
        write_json(self.folder/'complete.json',dict(steps=len(self.rows),spatial_updates=sum(r['spatial_updates'] for r in self.rows),
            direct_updates=sum(r['direct_updates'] for r in self.rows),hybrik_target_calls=len(self.targets),
            nrdf_teacher_calls=len(self.targets) if self.method in ('projection_nrdf','direct_nrdf','nrdf_only') else 0,
            accepted_quaternion_teacher_steps=sum(r['teacher_steps'] for r in self.rows),
            student_loaded=False,actual_torch_execution=True))
