"""Persistent per-GPU worker. Same Euler and conditional feature taps as coco40."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import torch
from coco100 import (SEEDS, committed, digest, fields, Image, inputs, isolate, labels, np,
                     read_json, reused, run_dir, target, write_json)
from run_coco40 import load, condition, retry, short, swap, tensor_sha
from s3_schedule import Clock

root = Path.cwd()
CHECK = (1,50,100)


def trial(n, baseline):
    return short.Trial('BD','S3',.25,'oc',Clock(n,baseline),False)


def native(pipe, common, heads, origin, t, save):
    rgb,hooks,spec,_,_ = heads
    hooks.clear()
    scaled = pipe.scheduler.scale_model_input(torch.cat((origin,origin)),t)
    sample = torch.cat((scaled,common['mask'],common['masked_image_latent']),dim=1)
    extra = {k:common[k] for k in ('text_embeds','time_ids')}
    u,c = pipe.unet(sample,t,encoder_hidden_states=common['context'],
                    added_cond_kwargs=extra,return_dict=False)[0].chunk(2)
    eps = (u+7.5*(c-u)).float()
    # sequential_cfg.install runs the conditional branch last.
    pose = None
    if save:
        emb = None
        if spec['use_emb']:
            emb = pipe.unet.time_embedding(pipe.unet.time_proj(t.expand(1)).to(pipe.unet.dtype),None)
        pose = rgb(hooks.tensor((128,128)).float(),emb)[0]
    hooks.clear()
    return eps,pose


def update(recipe,pipe,common,heads,slow,z,t,sigma,step):
    save = step % (recipe.n//20)==0
    if (recipe.baseline and (recipe.n==20 or step in CHECK)) or step in recipe.steps_active:
        moved,details,eps,pose = slow(z,t,sigma,step)
        return moved,details,eps,pose[1] if save else None
    eps,pose = native(pipe,common,heads,z,t,save)
    return z,dict(depth_active=False,mask_active=False),eps,pose


def finish(dest,source,mask,raw,gif):
    with tempfile.TemporaryDirectory(dir=root/'tmp') as tmp:
        tmp = Path(tmp)
        source.save(tmp/'source.png')
        mask.save(tmp/'mask.png')
        raw.save(tmp/'raw.png')
        envs = Path(read_json(root/'host.json')['paths']['conda_envs'])
        subprocess.run([str(envs/'readout/bin/python'),'coco100.py',str(tmp),
                        str(tmp/'raw.png'),str(dest/'final_harmonized.png')],check=True)
    composite = Image.composite(raw,source,mask)
    composite.save(dest/'final_composited.png')
    gif[-1].paste(composite.resize((384,384)))
    gif[0].save(dest/'full.gif',save_all=True,append_images=gif[1:],loop=0,
                duration=[160]*19+[1000],optimize=False)
    return {str(p.relative_to(dest).as_posix()):digest(p) for p in
            [dest/'full.gif',dest/'final_composited.png',dest/'final_harmonized.png',
             *sorted((dest/'observations').rglob('*.*'))] if p.is_file()}


@torch.no_grad()
def generate(models,row,seed,label,source,mask,common,rgb,bands,noise,n):
    from diffusers import EulerDiscreteScheduler
    from native_runtime import render
    pipe,config,heads,hashes,_ = models
    recipe = trial(n,label==labels(n)[0])
    dest = run_dir(root,row,seed,label)
    obs = dest/'observations'
    obs.mkdir(parents=True,exist_ok=True)
    pipe.scheduler = sch = EulerDiscreteScheduler.from_config(config)
    sch.set_timesteps(n,device='cuda')
    grid = [float(t) for t in sch.timesteps]
    ref = EulerDiscreteScheduler.from_config(config)
    ref.set_timesteps(100)
    if list(map(round,map(float,ref.timesteps)))!=list(range(991,0,-10)):
        raise ValueError('Unexpected Euler grid')
    z = noise.clone()*sch.init_noise_sigma
    initial = tensor_sha(z)
    known = ~common['mask'][:1].bool().expand_as(z)
    slow = (short.baseline_step(pipe,common,heads) if recipe.baseline else
            swap.bind_step(recipe,pipe,common,heads,rgb.cuda(),bands,obs))
    gif = []
    start = time.perf_counter()
    torch.cuda.reset_peak_memory_stats()
    for i,t in enumerate(sch.timesteps):
        step = i+1
        sch.scale_model_input(z,t)
        sigma = sch.sigmas[sch.step_index].to(z)
        moved,info,eps,pose = update(recipe,pipe,common,heads,slow,z,t,sigma,step)
        if not torch.equal(moved[known].view(torch.uint8),z[known].view(torch.uint8)):
            raise RuntimeError('Known latent changed')
        if recipe.baseline and moved is not z:
            raise RuntimeError('B0 must advance the unmodified latent')
        if pose is not None:
            view = Image.new('RGB',(768,384))
            if step<n:
                preview,_ = render(pipe,moved-sigma*eps)
                view.paste(Image.composite(preview,source,mask).resize((384,384)))
            px = ((pose.float()+.5).clamp(0,1).permute(1,2,0)*255).round().byte().cpu().numpy()
            view.paste(Image.fromarray(px).resize((384,384)),(384,0))
            gif.append(view)
        z = sch.step(eps,t,moved).prev_sample
        if step in recipe.steps_active or info.get('native_exact'):
            write_json(obs/f'step_{i:03d}.json',dict(index=i,step=step,timestep=float(t),**info))
    assert len(gif)==20
    raw,_ = render(pipe,z)
    files = finish(dest,source,mask,raw,gif)
    if not recipe.baseline:
        for step in swap.MAP_STEPS:
            for state in ('before','after'):
                for head in ('depth','mask'):
                    assert f'observations/body_maps/step_{step:03d}_{state}_{head}.png' in files
    folder = root/'poses'/row['id']
    protocol = recipe.protocol()
    if recipe.baseline and n==100:
        protocol['native_epsilon'] = list(CHECK)
    write_json(dest/'complete.json',dict(label=label,seed=seed,steps=n,recipe=protocol,method=recipe.method,
        head_sha256=hashes,input_sha256=row['rgb_sha256'],mask_sha256=row['mask_sha256'],
        conditioning_sha256={k:tensor_sha(v) for k,v in common.items()},initial_sha256=initial,
        noise_sha256=tensor_sha(noise),P_sha256=digest(folder/'P.npz'),fixed_target_sha256=digest(folder/'P.png'),
        timesteps=grid,guidance_table=recipe.clock.table(grid,ref.timesteps),files=files,
        active_guidance_steps=list(recipe.steps_active),final_sha256=files['final_composited.png'],
        wall_seconds=time.perf_counter()-start,cuda_peak_reserved_bytes=torch.cuda.max_memory_reserved()))


def worker(rank,attempt):
    n = read_json(root/'batch.json')['steps']
    swap.MAP_STEPS = tuple(i*n//20 for i in (2,6,10))
    work = root/'tmp'/attempt/str(rank)
    work.mkdir(parents=True,exist_ok=True)
    rows = read_json(root/'ready.json')
    noises = fields(root/'noise.npz')
    write_json(work/'noise.json',{str(k):tensor_sha(v) for k,v in noises.items()})
    models = None
    for seed in SEEDS:
        pending = [row for row in rows if not reused(n,row,seed)]
        for row in pending[rank::2]:
            if (work.parent/'failed').exists():
                raise RuntimeError('Peer failed')
            missing = [k for k in labels(n) if not committed(run_dir(root,row,seed,k),row,seed,k,n)]
            if not missing:
                continue
            if models is None:
                models = load(work)
            source,mask = inputs(root,row)
            rgb,bands = target(root/'poses'/row['id'],row,mask)
            common = condition(models[0],source,mask,models[-1])
            for label in missing:
                print('START',row['id'],seed,label,flush=True)
                generate(models,row,seed,label,source,mask,common,rgb,bands,noises[seed],n)
                models[2][1].clear()
        (work/f'done{seed}').touch()
        while not (work.parent/f'next{seed}').exists():
            if (work.parent/'failed').exists():
                raise RuntimeError('Seed barrier failed')
            time.sleep(2)


if __name__ == '__main__':
    isolate()
    try:
        worker(int(sys.argv[1]),sys.argv[2])
    except Exception as exc:
        retry(exc)
        raise
