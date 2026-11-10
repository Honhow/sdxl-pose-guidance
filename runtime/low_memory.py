"""Explicit component placement; differentiable UNet casts and FP32 Euler state."""
import inspect
import torch

def cuda_sampling_class(base):
    """Keep pipeline sampling on UNet's device while text encoders stay on CPU."""
    class CudaSamplingSDXL(base):
        @property
        def device(self):
            return self.unet.device
        @property
        def _execution_device(self):
            return self.unet.device
    return CudaSamplingSDXL

def require_cuda_generator(generator,device):
    if device.type!="cuda":raise RuntimeError("SDXL sampling requires a CUDA UNet")
    if generator is None:raise RuntimeError("The fixed-seed pilot requires its CUDA generator")
    values=generator if isinstance(generator,list) else [generator]
    if len(values)!=1:raise RuntimeError("Expected one generator for this single-image pilot")
    for g in values:
        d=g.device
        if d.type!="cuda" or (d.index or 0)!=(device.index or 0):
            raise RuntimeError(f"Generator {d} differs from sampling device {device}")

def device_layout(pipe):
    device=pipe.unet.device
    report=dict(sampling=str(pipe._execution_device),unet=str(device),vae=str(pipe.vae.device),
                text_encoder=str(pipe.text_encoder.device),text_encoder_2=str(pipe.text_encoder_2.device))
    if device.type!="cuda" or pipe._execution_device!=device or pipe.vae.device!=device:
        raise RuntimeError("SDXL sampling/UNet/VAE device mismatch: "+str(report))
    if pipe.text_encoder.device.type!="cpu" or pipe.text_encoder_2.device.type!="cpu":
        raise RuntimeError("Low-memory text encoders should remain on CPU")
    return report

def install_low_memory(pipe):
    """Keep CPU text encoders, CUDA BF16 UNet and CUDA FP32 VAE throughout the run."""
    pipe.__class__=cuda_sampling_class(type(pipe))
    device_layout(pipe)
    original_prompt=pipe.encode_prompt
    original_latents=pipe.prepare_latents
    original_masks=pipe.prepare_mask_latents
    cache={}
    prompt_signature=inspect.signature(original_prompt)

    def encode_prompt(*args,**kwargs):
        bound=prompt_signature.bind_partial(*args,**kwargs);bound.apply_defaults()
        bound.arguments["device"]=torch.device("cpu")
        if any(bound.arguments.get(n) is not None for n in ("prompt_embeds","negative_prompt_embeds","pooled_prompt_embeds","negative_pooled_prompt_embeds")):
            raise RuntimeError("This pilot caches text prompts; external embeddings are not supported")
        key=repr(dict(bound.arguments))
        if key not in cache:
            with torch.no_grad():result=original_prompt(**bound.arguments)
            cache[key]=tuple(None if x is None else x.detach().to(pipe.unet.device,dtype=pipe.unet.dtype) for x in result)
        return cache[key]

    latent_signature=inspect.signature(original_latents)
    def prepare_latents(*args,**kwargs):
        bound=latent_signature.bind_partial(*args,**kwargs);bound.apply_defaults()
        device=pipe.unet.device
        bound.arguments["device"]=device
        bound.arguments["dtype"]=torch.float32
        require_cuda_generator(bound.arguments["generator"],device)
        result=original_latents(**bound.arguments)
        if any(x.device!=device for x in result):raise RuntimeError("Prepared latents left CUDA")
        return result

    mask_signature=inspect.signature(original_masks)
    def prepare_mask_latents(*args,**kwargs):
        bound=mask_signature.bind_partial(*args,**kwargs);bound.apply_defaults()
        device=pipe.unet.device
        bound.arguments["device"]=device
        require_cuda_generator(bound.arguments["generator"],device)
        result=original_masks(**bound.arguments)
        if any(x is not None and x.device!=device for x in result):raise RuntimeError("Prepared mask conditioning left CUDA")
        return result

    def encode_vae_image(image,generator):
        # The official helper temporarily casts VAE back to the masked image's dtype.
        # Keep the VAE FP32; latent sampling uses the caller's same CUDA RNG.
        if isinstance(generator,list):raise RuntimeError("This single-image pilot requires one generator")
        dtype=image.dtype
        require_cuda_generator(generator,pipe.unet.device)
        with torch.no_grad():
            posterior=pipe.vae.encode(image.to(pipe.unet.device,dtype=torch.float32)).latent_dist
            z=posterior.sample(generator=generator)*pipe.vae.config.scaling_factor
        return z.to(dtype=dtype)

    def cast_unet(module,args,kwargs):
        if args:args=(args[0].to(module.dtype),)+args[1:]
        elif "sample" in kwargs:kwargs=dict(kwargs,sample=kwargs["sample"].to(module.dtype))
        return args,kwargs

    pipe.encode_prompt=encode_prompt
    pipe.prepare_latents=prepare_latents
    pipe.prepare_mask_latents=prepare_mask_latents
    pipe._encode_vae_image=encode_vae_image
    pipe._pilot_unet_cast_handle=pipe.unet.register_forward_pre_hook(cast_unet,with_kwargs=True)
    pipe._pilot_prompt_cache=cache

    # The caller replaces the scheduler after installing components. Install the
    # FP32 wrapper once the final scheduler has been created.
    pipe._pilot_install_scheduler=lambda:install_fp32_scheduler(pipe.scheduler)

def install_fp32_scheduler(scheduler):
    original=scheduler.step
    def step(model_output,timestep,sample,s_churn=0.,s_tmin=0.,s_tmax=float("inf"),s_noise=1.,generator=None,return_dict=True):
        # Euler otherwise casts the result to model_output.dtype. Cast epsilon
        # before the step so small Adam updates remain representable in FP32.
        return original(model_output.float(),timestep,sample.float(),s_churn=s_churn,s_tmin=s_tmin,
                        s_tmax=s_tmax,s_noise=s_noise,generator=generator,return_dict=return_dict)
    scheduler.step=step
