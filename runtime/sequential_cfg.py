"""Run the two native CFG branches sequentially, without changing weights."""
def branch_kwargs(conditions,index):
    allowed={'added_cond_kwargs','timestep_cond','cross_attention_kwargs','return_dict'}
    if set(conditions)-allowed:raise RuntimeError('Unsupported UNet arguments for controlled CFG splitting')
    if conditions.get('return_dict') is not False:raise RuntimeError('Expected native tuple output')
    if conditions.get('timestep_cond') is not None:raise RuntimeError('Unexpected time-conditioning branch')
    if conditions.get('cross_attention_kwargs') not in (None,{}):raise RuntimeError('No adapters/LoRA in this diagnostic')
    added=conditions.get('added_cond_kwargs')
    if added is None or set(added)!={'text_embeds','time_ids'}:raise RuntimeError('Unexpected native SDXL conditioning')
    for value in added.values():
        if value.shape[0]!=2:raise RuntimeError('Expected exactly two CFG branches')
    out=dict(conditions)
    out['added_cond_kwargs']={k:v[index:index+1] for k,v in added.items()}
    return out

def install(pipe):
    import torch
    if getattr(pipe.unet.config,'time_cond_proj_dim',None) is not None:
        raise RuntimeError('Expected standard SDXL CFG')
    original=pipe.unet.forward
    def forward(sample,timestep,encoder_hidden_states,**kwargs):
        if sample.shape[0]!=2 or encoder_hidden_states.shape[0]!=2:
            raise RuntimeError('This diagnostic uses exactly two CFG branches')
        if torch.is_tensor(timestep) and timestep.numel()!=1:raise RuntimeError('Expected scalar timestep')
        outputs=[]
        for index in (0,1):
            out=original(sample[index:index+1],timestep,
                encoder_hidden_states=encoder_hidden_states[index:index+1],
                **branch_kwargs(kwargs,index))
            if not isinstance(out,tuple) or len(out)!=1:raise RuntimeError('Unexpected UNet output')
            outputs.append(out[0])
        return (torch.cat(outputs,dim=0),)
    pipe.unet.forward=forward
    pipe._colour_unet_original_forward=original
    pipe._colour_cfg_mode='sequential uncond/cond; native sampler; same FP32 weights'

def torch_check(pipe,initial_values):
    """Actual loaded UNet check on a small grid; no sampler/RNG state advance."""
    import numpy as np
    import torch
    with np.load(initial_values,allow_pickle=False) as data:
        ctx=torch.from_numpy(data['context'].copy()).to('cuda:0',dtype=torch.float32)
        cond={k:torch.from_numpy(data[k].copy()).to('cuda:0',dtype=torch.float32)
              for k in ('text_embeds','time_ids')}
    gen=torch.Generator(device='cuda:0').manual_seed(42100)
    x=torch.randn((2,9,16,16),generator=gen,device='cuda:0',dtype=torch.float32)
    t=torch.tensor(501.,device='cuda:0',dtype=torch.float32)
    kwargs=dict(encoder_hidden_states=ctx,added_cond_kwargs=cond,
                timestep_cond=None,cross_attention_kwargs=None,return_dict=False)
    native=pipe._colour_unet_original_forward(x,t,**kwargs)[0]
    split=pipe.unet(x,t,**kwargs)[0]
    torch.testing.assert_close(native,split,rtol=2e-4,atol=2e-5)
    return dict(actual_torch_gpu_execution=True,actual_loaded_unet=True,
        small_grid_shape=[2,9,16,16],native_vs_sequential_max_abs=float((native-split).abs().max()),
        tolerance=dict(rtol=2e-4,atol=2e-5),original_unet_forwards=3,sampler_steps=0,
        scope='CFG tensor/conditioning semantics check; not full-resolution pixel parity')
