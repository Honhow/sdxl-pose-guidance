"""Actual post-hoc HybrIK joint probabilities and geometry; no NRDF calls."""
import numpy as np

def execute(service,image):
    from native_crop import apply
    torch=service.torch;model=service.model;heads=[]
    def capture(module,args,output):heads.append(output[0].detach().clone())
    handle=model.preact.register_forward_hook(capture)
    try:
        with torch.no_grad():native,_=service.infer(image,False)
    finally:handle.remove()
    if len(heads)!=2:raise RuntimeError('Expected normal and flipped HRNet heads')
    with torch.no_grad():
        normalizer=type(model).forward.__globals__['norm_heatmap']
        shape=(1,model.num_joints,model.depth_dim,model.height_dim,model.width_dim)
        normal=heads[0].reshape(1,model.num_joints,-1)
        flipped=model.flip_heatmap(heads[1].reshape(shape)).reshape(1,model.num_joints,-1)
        probability=(normalizer(model.norm_type,normal)+normalizer(model.norm_type,flipped))/2
        probability=probability.reshape(shape)
        hx=probability.sum((2,3));hy=probability.sum((2,4));hz=probability.sum((3,4))
        def integral(value,dimension):
            positions=torch.arange(value.shape[-1],device=value.device,dtype=torch.float32)[:,None]
            return value.matmul(positions)/float(dimension)-.5
        uvd=torch.cat((integral(hx,model.width_dim),integral(hy,model.height_dim),integral(hz,model.depth_dim)),dim=-1)
        native_uvd=native.pred_uvd_jts.reshape(1,model.num_joints,3)
        error=float((uvd-native_uvd).abs().max())
        if error>3e-6:raise RuntimeError('Exported heatmap integral differs from actual native output: '+str(error))
        xy=probability.sum(2)[0]
        if not bool(torch.isfinite(xy).all()) or bool((xy<0).any()):raise RuntimeError('Invalid joint probability')
        mass_error=float((xy.sum((1,2))-1).abs().max())
        if mass_error>2e-5:raise RuntimeError('Joint heatmap normalization failed')
        geometry=service.geometry(native)
        bbox=image.new_tensor(service.crop['adjusted_bbox'])
        raw_xy=(native_uvd[0,:,:2]+.5)*(bbox[2:]-bbox[:2])+bbox[:2]
        xyz=native.pred_xyz_jts_24_struct.reshape(24,3)*float(model.depth_factor);xyz=xyz-xyz[:1]
        crop=apply(image,service.crop)
        raw_nrdf=service.nrdf(geometry['q24'][1:22][None]).mean()
        mean=image.new_tensor([.406,.457,.480])[:,None,None]
        std=image.new_tensor([.225,.224,.229])[:,None,None]
        crop_rgb=(crop*std+mean).clamp(0,1)
        result=dict(xy_probability=xy,raw_uvd29=native_uvd[0],raw_xy29_px=raw_xy,
            structured_xyz24_m=xyz,structured_xy24_px=geometry['points'],
            adjusted_bbox=bbox,crop_rgb=crop_rgb,root=geometry['root'],focal=geometry['focal'],principal=geometry['principal'],
            q24=geometry['q24'],raw_nrdf=raw_nrdf)
        arrays={key:value.detach().float().cpu().numpy() for key,value in result.items()}
    return arrays,dict(actual_hybrik_execution=True,posthoc_visual_observer=True,
        heatmap_kind='Native per-joint XY probability: depth-marginal of the actual normal/flip-averaged 3D heatmap',
        heatmap_integral_max_abs=error,joint_probability_mass_error=mass_error,
        native_joint_labels=True,gt_side_swap=False,nrdf_calls=1,sdxl_calls=0,nrdf_projection_calls=0,
        generated_image_or_guidance_modified=False)
