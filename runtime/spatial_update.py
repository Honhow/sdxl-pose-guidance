"""Original Spatial MSE; compare fresh AdamW with fixed masked-RMS gradient descent."""
import torch

def step_size_at(mode,sampling_step):
    s=int(sampling_step)
    assert 1<=s<=100
    if mode=='exponential_zero':
        return max(0.,(.02**((min(s,50)-1)/49.)-.02)/.98)
    if mode=='reciprocal':return 1./s
    assert mode=='exponential'
    return .02**((min(s,50)-1)/49.)

def global_loss(readout,target):
    return (readout.float()-target.detach()).square().mean((1,2,3)).sum()

def mask_rms(value,mask):
    return (value.square().sum()/mask.expand_as(value).sum().clamp_min(1)).sqrt()

def rms_candidate(origin,gradient,mask,step):
    masked=gradient.detach()*mask
    if not bool(torch.isfinite(masked).all()):raise RuntimeError('Nonfinite masked Spatial gradient')
    scale=mask_rms(masked,mask)
    if not bool(torch.isfinite(scale)):raise RuntimeError('Nonfinite gradient RMS')
    if not bool(scale>0):return origin.detach().clone(),scale
    direction=masked/scale
    candidate=torch.where(mask.bool(),origin-float(step)*direction,origin).detach()
    if not bool(torch.isfinite(candidate).all()):raise RuntimeError('Nonfinite RMS Spatial candidate; no automatic step reduction')
    return candidate,scale

def install(controller_class):
    original=controller_class.spatial_step
    def spatial_step(self,origin,t,sigma,target):
        rule=self.spatial_optimizer;step=float(self.spatial_step_size)
        mask=self.common['mask'][:1]
        if rule=='adamw':
            assert step==.02
            result,info=original(self,origin,t,sigma,target)
            info.update(spatial_optimizer='adamw',spatial_step_size=step,optimizer_steps=1,
                spatial_inner_steps=1,spatial_loss_mode='global',unmodified_original_spatial_path=True,
                spatial_actual_update_rms=float(mask_rms(result-origin,mask)),backtracking=False)
            return result,info
        assert rule=='rms'
        sampling_step=int(self.pipe.scheduler.step_index)+1
        assert sampling_step in range(5,51,5)
        assert int(round(float(t)))==1001-10*sampling_step
        schedule=self.spatial_schedule
        step=step_size_at(schedule,sampling_step)
        assert 0<=step<=1.
        with torch.enable_grad(),torch.autograd.graph.save_on_cpu(pin_memory=True):
            value=origin.detach().clone().requires_grad_(True)
            _,readout,_=self.evaluate(value,t,sigma)
            loss=global_loss(readout,target)
            gradient=torch.autograd.grad(loss,value)[0]
        result,scale=rms_candidate(origin,gradient,mask,step)
        known=~mask.bool().expand_as(origin)
        if not torch.equal(result[known].view(torch.uint8),origin[known].view(torch.uint8)):
            raise RuntimeError('RMS correction changed known latent bytes')
        with torch.no_grad():
            _,after_readout,_=self.evaluate(result,t,sigma)
            after=global_loss(after_readout,target)
        if not bool(torch.isfinite(after)):raise RuntimeError('Spatial loss nonfinite after fixed RMS update')
        before=float(loss.detach());after_value=float(after)
        return result,dict(spatial_before=before,spatial_after=after_value,spatial_lr=step,
            spatial_gradient_norm=float(gradient.norm()),spatial_displacement_norm=float((result-origin).norm()),
            spatial_optimizer='masked_rms_gd',spatial_step_size=step,spatial_schedule=schedule,
            sampling_step=sampling_step,scheduler_step_index=int(self.pipe.scheduler.step_index),optimizer_steps=1,
            spatial_inner_steps=1,spatial_loss_mode='global',gradient_mask_rms=float(scale),
            spatial_actual_update_rms=float(mask_rms(result-origin,mask)),
            backtracking=False,loss_increase_allowed=True,loss_increased=after_value>before,
            step_applied=bool(scale>0 and step>0),rmsprop_used=False,teacher_loaded=False)
    controller_class.spatial_step=spatial_step
