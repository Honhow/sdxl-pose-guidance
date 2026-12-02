"""Spatial updates with fresh AdamW or fixed masked-RMS gradient descent."""
import torch
from model import spatial_loss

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

def combine_normalized_gradients(pose_gradient,depth_gradient,mask,depth_weight):
    # Accumulate the component RMS in float64 so it remains valid for small gradients.
    masked_pose=torch.where(mask.bool(),pose_gradient.double(),0.)
    masked_depth=torch.where(mask.bool(),depth_gradient.double(),0.)
    pose_rms=mask_rms(masked_pose,mask)
    depth_rms=mask_rms(masked_depth,mask)
    if not bool(torch.isfinite(pose_rms) & torch.isfinite(depth_rms)):
        raise RuntimeError('Nonfinite pose or depth gradient RMS')
    pose_unit=masked_pose/torch.where(pose_rms>0,pose_rms,1.)
    depth_unit=masked_depth/torch.where(depth_rms>0,depth_rms,1.)
    cosine=None
    if bool((pose_rms>0) & (depth_rms>0)):
        count=mask.expand_as(pose_unit).sum()
        cosine=float(((pose_unit*depth_unit).sum()/count).clamp(-1.,1.))
    direction=(pose_unit+depth_weight*depth_unit).to(pose_gradient.dtype)
    return direction,dict(pose_gradient_mask_rms=float(pose_rms),depth_gradient_mask_rms=float(depth_rms),
                          depth_pose_gradient_cosine=cosine)


def masked_adamw_step(value, origin, gradient, mask, lr):
    optimizer = torch.optim.AdamW([value], lr=lr, weight_decay=0.)
    value.grad = torch.where(mask.bool(), gradient.detach(), 0.)
    if not bool(torch.isfinite(value.grad).all()):
        raise RuntimeError('Nonfinite masked Spatial gradient')
    scale = mask_rms(value.grad, mask)
    optimizer.step()
    result = torch.where(mask.bool(), value.detach(), origin.detach())
    if not bool(torch.isfinite(result).all()):
        raise RuntimeError('Nonfinite AdamW Spatial candidate')
    return result, scale


def install(controller_class):
    original=controller_class.spatial_step
    def spatial_step(self,origin,t,sigma,target):
        rule=self.spatial_optimizer;step=float(self.spatial_step_size)
        mask=self.common['mask'][:1]
        support=getattr(self,'spatial_support',None)
        blur_sigma=float(getattr(self,'spatial_blur_sigma',0.))
        split=getattr(self,'split_spatial_study',False)
        occluded=getattr(self,'readout_occluded_study',False)
        depth_study=hasattr(self,'depth_head')
        normalize_gradients=depth_study and getattr(self,'normalize_depth_gradients',False)
        official=rule=='official_adamw'
        depth_direct=getattr(self,'depth_direct_mode',None)
        joint=depth_direct=='ZD1n_joint'
        def parts(readout):
            from model import split_spatial_loss
            return split_spatial_loss(readout,self.spatial_visible_target,self.spatial_hidden_target,
                self.spatial_outside,self.spatial_hidden_weight)
        def objective(readout):
            if occluded:
                from model import occluded_spatial_loss
                return occluded_spatial_loss(readout,target,support)
            if split:return parts(readout)[0]
            return spatial_loss(readout,target,support,blur_sigma=blur_sigma) if blur_sigma else spatial_loss(readout,target,support)
        loss_mode='visible_pose_support' if support is not None else 'global'
        if occluded:
            if support is None or blur_sigma or rule!='rms':
                raise ValueError('Occluded readout requires a hidden mask and unblurred RMS Spatial')
            loss_mode='occluded_only'
        if split:
            if blur_sigma or rule!='rms':raise ValueError('SPLIT_SPATIAL requires unblurred RMS Spatial')
            loss_mode='split_regions' if self.spatial_hidden_weight else 'full_outside_mask'
        if depth_study:
            from depth_readout import fit_alignment,loss_terms
            if (support is not None or blur_sigma or split or occluded or
                    (rule!='rms' and not (official and normalize_gradients))):
                raise ValueError('Depth readout requires the unblurred T4a pose objective and a supported optimizer')
            loss_mode='pose_and_depth' if self.pose_guidance else 'depth_only'
            if normalize_gradients:loss_mode='pose_and_depth_normalized_gradients'
            geometry=self.depth_geometry
        if rule=='adamw':
            if blur_sigma:raise ValueError('Blurred Spatial requires RMS optimizer')
            assert step==.02
            result,info=original(self,origin,t,sigma,target)
            info.update(spatial_optimizer='adamw',spatial_step_size=step,optimizer_steps=1,
                spatial_inner_steps=1,spatial_loss_mode=loss_mode,unmodified_original_spatial_path=support is None,
                spatial_actual_update_rms=float(mask_rms(result-origin,mask)),backtracking=False)
            return result,info
        assert rule=='rms' or official
        sampling_step=int(self.pipe.scheduler.step_index)+1
        assert 1 <= sampling_step <= 100
        assert int(round(float(t)))==1001-10*sampling_step
        schedule=self.spatial_schedule
        step=.02 if official else step_size_at(schedule,sampling_step)
        if hasattr(self,'spatial_step_scale'):step*=self.spatial_step_scale
        assert 0<=step<=1.
        details={}
        with torch.enable_grad(),torch.autograd.graph.save_on_cpu(pin_memory=True):
            value=origin.detach().clone().requires_grad_(True)
            if depth_study:
                if normalize_gradients:
                    unet_branches=[]
                    noise_prediction,readout,depth=self.evaluate_depth(value,t,unet_branches=unet_branches)
                    if unet_branches!=[0,1]:
                        raise RuntimeError('Expected one shared U-Net forward per CFG branch for both gradients')
                else:
                    _,readout,depth=self.evaluate_depth(value,t)
                aligned,alignment=fit_alignment(depth,geometry['body_depth'],geometry['fit'],geometry['limb_depth'])
                if depth_direct=='ZM1n_moving' and not geometry['support_pixels']:
                    pose_before=spatial_loss(readout,target);depth_before=depth.sum()*0.
                    loss=pose_before
                else:
                    loss,pose_before,depth_before=loss_terms(readout,target,depth,aligned,geometry['support'],
                                                        self.pose_guidance,self.depth_weight)
            else:
                _,readout,_=self.evaluate(value,t,sigma)
                loss=objective(readout)
            if normalize_gradients:
                if depth_direct:
                    from depth_direct import save_readouts
                    save_readouts(self.folder,sampling_step,readout,depth)
                pose_gradient,=torch.autograd.grad(pose_before,value,retain_graph=True)
                depth_gradient,=torch.autograd.grad(depth_before,value)
                gradient,details=combine_normalized_gradients(pose_gradient,depth_gradient,mask,self.depth_weight)
                if depth_direct=='ZD1n_seq':
                    self.depth_direct_spatial_gradients=(pose_gradient,depth_gradient)
                details['depth_gradient_unet_forward_count']=len(unet_branches)
                loss,pose_before,depth_before=(term.detach() for term in (loss,pose_before,depth_before))
                del noise_prediction,readout,depth
            elif official:
                loss.backward(inputs=(value,))
                gradient=value.grad
            else:
                gradient=torch.autograd.grad(loss,value)[0]
        if joint:
            from depth_direct import joint_direction
            from resource_guard import check as check_resources
            check_resources()
            _,teacher,target_path=self.frozen_teacher
            direct_gradient,tracking,_=self.direct_gradient(origin,t,sigma,target_path)
            gradient,joint_details=joint_direction((pose_gradient,depth_gradient,direct_gradient),mask)
            details.update(joint_details,direct_gradient_state='pre_update')
        if official:
            result,scale=masked_adamw_step(value,origin,gradient,mask,step)
        else:
            result,scale=rms_candidate(origin,gradient,mask,step)
        known=~mask.bool().expand_as(origin)
        if not torch.equal(result[known].view(torch.uint8),origin[known].view(torch.uint8)):
            raise RuntimeError('Spatial correction changed known latent bytes')
        with torch.no_grad():
            if depth_study:
                after_eps,after_readout,depth=self.evaluate_depth(result,t)
                if depth_direct=='ZM1n_moving' and not geometry['support_pixels']:
                    pose_after=spatial_loss(after_readout,target);depth_after=depth.new_zeros(())
                    after=pose_after
                else:
                    after,pose_after,depth_after=loss_terms(after_readout,target,depth,aligned,geometry['support'],
                                                       self.pose_guidance,self.depth_weight)
                if joint:
                    from engine import differentiable_rgb
                    rgb=differentiable_rgb(self.pipe,result-sigma*after_eps,self.available,self.pixelmask)
                    _,tracked,_=self.client.call('track',rgb,target=str(target_path),backward=False,
                        adapter=False,**self.direct_tracking_options())
                    applied=bool(scale>0 and step>0)
                    details['direct']=dict(teacher=teacher,rgb_gradient=tracking,
                        full_latent_gradient_norm=float(direct_gradient.norm()),accepted=applied,
                        lr=step if applied else 0.,trials=[],backtracking=False,
                        prior_before=tracking['loss'],prior_after=tracked['loss'],joint_update=True)
            else:
                _,after_readout,_=self.evaluate(result,t,sigma)
                after=objective(after_readout)
        if not bool(torch.isfinite(after)):raise RuntimeError('Spatial loss nonfinite after update')
        before=float(loss.detach());after_value=float(after)
        if depth_study:
            details.update(alignment,pose_before=float(pose_before.detach()) if self.pose_guidance else None,
                pose_after=float(pose_after) if self.pose_guidance else None,pose_weight=int(self.pose_guidance),
                depth_before=float(depth_before.detach()),depth_after=float(depth_after),depth_weight=self.depth_weight,
                depth_target_pixels=geometry['support_pixels'])
        if split:
            with torch.no_grad():
                _,vb,hb=parts(readout.detach());_,va,ha=parts(after_readout)
            details=dict(spatial_visible_before=float(vb),spatial_visible_after=float(va),
                spatial_hidden_before=float(hb),spatial_hidden_after=float(ha),
                spatial_visible_weight=1.,spatial_hidden_weight=float(self.spatial_hidden_weight),
                spatial_visible_pixels=int(self.spatial_outside.sum()),
                spatial_hidden_pixels=int((~self.spatial_outside).sum()),
                spatial_components_alignment='before/after Spatial, before any Direct update')
        if occluded:
            details=dict(spatial_hidden_before=before,spatial_hidden_after=after_value,
                spatial_hidden_weight=1.,spatial_hidden_pixels=int(support.sum()),
                spatial_components_alignment='before/after Spatial, before any Direct update')
        return result,dict(details,spatial_before=before,spatial_after=after_value,spatial_lr=step,
            spatial_gradient_norm=float(gradient.norm()),spatial_displacement_norm=float((result-origin).norm()),
            spatial_optimizer=rule if official else 'masked_rms_gd',spatial_step_size=step,spatial_schedule=schedule,
            sampling_step=sampling_step,scheduler_step_index=int(self.pipe.scheduler.step_index),optimizer_steps=1,
            spatial_inner_steps=1,spatial_loss_mode=loss_mode,gradient_mask_rms=float(scale),
            spatial_actual_update_rms=float(mask_rms(result-origin,mask)),
            spatial_blur_sigma=blur_sigma,backtracking=False,loss_increase_allowed=True,loss_increased=after_value>before,
            step_applied=bool(scale>0 and step>0),rmsprop_used=False,teacher_loaded=False)
    controller_class.spatial_step=spatial_step
