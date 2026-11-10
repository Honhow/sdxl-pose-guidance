"""Pinned native pipeline, recording actual conditioning and decoded previews."""
from pathlib import Path
import hashlib,json,inspect
import numpy as np
from PIL import Image
from colour_metrics import measure,actual_steps

def digest_tensor(value):
    import torch
    t=value.detach().contiguous().cpu()
    return dict(shape=list(t.shape),dtype=str(t.dtype),
        sha256=hashlib.sha256(t.reshape(-1).view(torch.uint8).numpy().tobytes()).hexdigest())

def fingerprint(values):
    tensors={k:digest_tensor(v) for k,v in values.items()}
    return dict(signature=hashlib.sha256(json.dumps(tensors,sort_keys=True).encode()).hexdigest(),tensors=tensors)

def canonical_weights(module,old=None):
    import torch
    records={}
    for name,t in module.state_dict().items():
        a=t.detach()
        if old is not None:
            dt=old['tensors'][name]['dtype']
            dtypes={str(v):v for v in (torch.bfloat16,torch.float32,torch.int64,torch.int32,torch.bool)}
            converted=a.to(dtypes[dt])
            if not torch.equal(converted.to(a.dtype),a):raise RuntimeError('Parameter values changed: '+name)
            a=converted
        records[name]=digest_tensor(a)
    result=dict(signature=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest(),tensors=records)
    if old is not None and result!=old:raise RuntimeError('Canonical parameters differ')
    return result

def precision(pipe):
    import torch
    from low_memory import device_layout
    flags={n:str(o.fp32_precision) for n,o in
        (('global',torch.backends),('matmul',torch.backends.cuda.matmul),
         ('cudnn',torch.backends.cudnn),('conv',torch.backends.cudnn.conv))}
    if set(flags.values())!={'ieee'} or torch.is_autocast_enabled('cuda'):raise RuntimeError('Precision changed')
    for m in (pipe.unet,pipe.vae,pipe.text_encoder,pipe.text_encoder_2):
        if m.training or any(p.requires_grad for p in m.parameters()):raise RuntimeError('All models must stay frozen')
        if any(t.is_floating_point() and t.dtype!=torch.float32 for t in (*m.parameters(),*m.buffers())):
            raise RuntimeError('Non-FP32 model value')
    return dict(tf32=flags,autocast=False,device_layout=device_layout(pipe),
                computation='FP32 IEEE; BF16-quantized UNet values preserved',
                cfg_execution=getattr(pipe,'_colour_cfg_mode','unconfigured'),
                memory_budget=getattr(pipe,'_colour_memory_plan',None),
                own_peak_allocated_bytes=torch.cuda.max_memory_allocated(0),
                own_peak_reserved_bytes=torch.cuda.max_memory_reserved(0))

def load_pipeline(model_path,expected,proof_root):
    import torch
    from diffusers import StableDiffusionXLInpaintPipeline
    from low_memory import install_low_memory
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:raise RuntimeError('Expose exactly one GPU')
    from select_gpu import allocation_plan
    free,total=torch.cuda.mem_get_info(0)
    budget=allocation_plan(free,total)
    if not hasattr(torch.cuda.memory,'set_per_process_memory_fraction'):
        raise RuntimeError('Pinned Torch allocator-limit API required')
    torch.cuda.memory.set_per_process_memory_fraction(budget['fraction'],device=0)
    torch.cuda.reset_peak_memory_stats(0)
    (Path(proof_root)/'memory_plan.json').write_text(json.dumps(budget,indent=2),encoding='utf-8')
    print(f"GPU free={free/1024**3:.1f}GiB; own allocator cap={budget['pytorch_allocator_limit_bytes']/1024**3:.1f}GiB; sequential CFG",flush=True)
    for o in (torch.backends,torch.backends.cuda.matmul,torch.backends.cudnn,torch.backends.cudnn.conv):
        if not hasattr(o,'fp32_precision'):raise RuntimeError('Pinned new precision API required')
        o.fp32_precision='ieee'
    pipe=StableDiffusionXLInpaintPipeline.from_pretrained(str(model_path),
        torch_dtype=torch.float32,use_safetensors=True,local_files_only=True,add_watermarker=False)
    if pipe.unet.config.in_channels!=9 or pipe.unet.config.cross_attention_dim!=2048:
        raise RuntimeError('Expected native SDXL Inpainting')
    pipe.unet.to('cuda:0',dtype=torch.bfloat16)
    canonical=canonical_weights(pipe.unet)
    if canonical!=expected:raise RuntimeError('UNet values differ from the completed matched controls')
    pipe.unet.to(dtype=torch.float32)
    canonical_weights(pipe.unet,expected)
    torch.cuda.empty_cache()
    pipe.vae.to('cuda:0',dtype=torch.float32)
    pipe.text_encoder.to('cpu',dtype=torch.float32);pipe.text_encoder_2.to('cpu',dtype=torch.float32)
    for m in (pipe.unet,pipe.vae,pipe.text_encoder,pipe.text_encoder_2):m.eval().requires_grad_(False)
    install_low_memory(pipe)
    from sequential_cfg import install as install_sequential_cfg
    install_sequential_cfg(pipe)
    pipe._colour_memory_plan=budget
    pipe._colour_scheduler_config=dict(pipe.scheduler.config)
    pipe.set_progress_bar_config(disable=True)
    loaded=dict(peak_allocated_bytes=torch.cuda.max_memory_allocated(0),
        peak_reserved_bytes=torch.cuda.max_memory_reserved(0),
        current_free_bytes=torch.cuda.mem_get_info(0)[0],budget=budget)
    (Path(proof_root)/'memory_loaded.json').write_text(json.dumps(loaded,indent=2),encoding='utf-8')
    precision(pipe)
    return pipe

def new_scheduler(pipe):
    from diffusers import EulerDiscreteScheduler
    from low_memory import install_fp32_scheduler
    pipe.scheduler=EulerDiscreteScheduler.from_config(pipe._colour_scheduler_config)
    install_fp32_scheduler(pipe.scheduler)
    if pipe.scheduler.config.prediction_type!='epsilon':raise RuntimeError('Expected epsilon Euler')

def render(pipe,latent):
    import torch
    sf=float(pipe.vae.config.scaling_factor)
    if getattr(pipe.vae.config,'latents_mean',None) is not None and getattr(pipe.vae.config,'latents_std',None) is not None:
        mu=torch.tensor(pipe.vae.config.latents_mean,device=latent.device,dtype=latent.dtype).view(1,4,1,1)
        sd=torch.tensor(pipe.vae.config.latents_std,device=latent.device,dtype=latent.dtype).view(1,4,1,1)
        latent=latent*sd/sf+mu
    else:latent=latent/sf
    decoded=pipe.vae.decode(latent.float(),return_dict=False)[0].float()
    official=pipe.image_processor.postprocess(decoded,output_type='pil')[0]
    a=((decoded/2+.5).clamp(0,1)[0].permute(1,2,0).cpu().numpy()*255).round().astype(np.uint8)
    diff=int(np.abs(np.asarray(official).astype(int)-a.astype(int)).max())
    if diff!=0:raise RuntimeError('Official/manual postprocess pixels differ')
    return official,dict(decoded_min=float(decoded.min()),decoded_max=float(decoded.max()),
        clipped_low_fraction=float((decoded<-1).float().mean()),
        clipped_high_fraction=float((decoded>1).float().mean()),
        manual_vs_official_postprocess_max=diff)

def native_call(pipe,arm,source,mask):
    import torch
    return pipe(prompt=arm['prompt'],negative_prompt=arm['negative'],image=source,mask_image=mask,
        height=1024,width=1024,strength=arm['strength'],num_inference_steps=arm['steps'],
        guidance_scale=7.5,generator=torch.Generator(device='cuda:0').manual_seed(100),
        output_type='latent').images

def sample(pipe,arm,source,mask,folder,write_json,write_csv,reference_initial=None):
    import torch
    new_scheduler(pipe);folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    (folder/'raw').mkdir();(folder/'composited').mkdir()
    src=np.asarray(source);mask_np=np.asarray(mask)>127;captured={};rows=[];initial_record={}
    original_latents=pipe.prepare_latents;original_masks=pipe.prepare_mask_latents
    original_step=pipe.scheduler.step
    def latents(*a,**kw):
        out=original_latents(*a,**kw)
        captured['latent']=out[0].detach().clone();captured['noise']=out[1].detach().clone()
        return out
    def masks(*a,**kw):
        out=original_masks(*a,**kw)
        captured['mask']=out[0].detach().clone();captured['masked_image_latent']=out[1].detach().clone()
        return out
    def first_forward(module,args,kwargs):
        if 'context' in captured:return
        captured['context']=kwargs['encoder_hidden_states'].detach().clone()
        for name in ('text_embeds','time_ids'):
            captured[name]=kwargs['added_cond_kwargs'][name].detach().clone()
        initial=fingerprint({k:v for k,v in captured.items() if k!='noise'})
        initial_record.update(initial=initial,noise=digest_tensor(captured['noise']),
            negative_context_norm=float(captured['context'][0].norm()),
            negative_pooled_norm=float(captured['text_embeds'][0].norm()),
            force_zeros_for_empty_prompt=bool(pipe.config.force_zeros_for_empty_prompt),
            initial_sigma=float(pipe.scheduler.sigmas[pipe.scheduler.step_index]),
            scheduler_begin_index=int(pipe.scheduler.begin_index or 0),seed=100,requested_steps=arm['steps'],
            strength=arm['strength'],positive_prompt=arm['prompt'],negative_prompt=arm['negative'])
        write_json(folder/'initial_state.json',initial_record)
        if reference_initial is not None and initial!=dict(signature=reference_initial['signature'],tensors=reference_initial['tensors']):
            raise RuntimeError('Current native local-arm initialization differs from pinned completed baseline')
        if arm['negative'] is None and pipe.config.force_zeros_for_empty_prompt:
            if initial_record['negative_context_norm']!=0 or initial_record['negative_pooled_norm']!=0:
                raise RuntimeError('None negative prompt did not produce zeros')
        if arm['tag']=='local' and initial_record['negative_context_norm']==0:
            raise RuntimeError('Local empty-string unconditional embedding unexpectedly zero')
        np.savez_compressed(folder/'initial_values.npz',**{k:v.cpu().numpy() for k,v in captured.items()})
    handle=pipe.unet.register_forward_pre_hook(first_forward,with_kwargs=True)
    def step(model_output,timestep,sample,s_churn=0.,s_tmin=0.,s_tmax=float('inf'),s_noise=1.,generator=None,return_dict=True):
        if s_churn!=0:raise RuntimeError('Expected deterministic Euler')
        scheduler_index=pipe.scheduler.step_index
        i=len(rows)
        if scheduler_index is None or scheduler_index!=int(pipe.scheduler.begin_index or 0)+i:
            raise RuntimeError('Unexpected Euler index')
        sigma=pipe.scheduler.sigmas[scheduler_index].to(sample)
        raw,decode_stats=render(pipe,sample-sigma*model_output.float())
        raw.save(folder/'raw'/f'step_{i:03d}.png')
        comp=Image.composite(raw,source,mask);comp.save(folder/'composited'/f'step_{i:03d}.png')
        a=np.asarray(raw);c=np.asarray(comp)
        if not np.array_equal(a[mask_np],c[mask_np]) or not np.array_equal(c[~mask_np],src[~mask_np]):
            raise RuntimeError('Compositing pixels changed unexpectedly')
        row=dict(step=i,scheduler_index=int(scheduler_index),timestep=float(timestep),
                 sigma=float(sigma),**measure(c,src,mask_np),**decode_stats)
        rows.append(row)
        if i in (0,9,19,35,49,79,99) or len(rows)==actual_steps(arm):
            print(f"{arm['tag']} {i+1}/{actual_steps(arm)} R-B={row['ground_r_minus_b']:.3f}",flush=True)
        return original_step(model_output,timestep,sample,s_churn=s_churn,s_tmin=s_tmin,
            s_tmax=s_tmax,s_noise=s_noise,generator=generator,return_dict=return_dict)
    pipe.prepare_latents=latents;pipe.prepare_mask_latents=masks;pipe.scheduler.step=step
    try:
        final=native_call(pipe,arm,source,mask)
    finally:
        pipe.prepare_latents=original_latents;pipe.prepare_mask_latents=original_masks
        pipe.scheduler.step=original_step;handle.remove()
    if len(rows)!=actual_steps(arm) or not initial_record:raise RuntimeError('Incomplete native sampling')
    raw,ds=render(pipe,final);comp=Image.composite(raw,source,mask)
    raw.save(folder/'final_raw.png');comp.save(folder/'final_composited.png')
    write_csv(folder/'steps.csv',rows)
    write_json(folder/'runtime.json',dict(arm=arm,actual_steps=len(rows),precision=precision(pipe),
        sampler='native Diffusers __call__; deterministic Euler; observed x0 previews',
        training=0,optimizer_updates=0,teacher_calls=0,spatial_nrdf_models_loaded=False))
    write_json(folder/'final_metrics.json',dict(**measure(np.asarray(comp),src,mask_np),**ds))
    return final,initial_record
