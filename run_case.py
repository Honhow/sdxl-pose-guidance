"""Run nine pose-guidance methods on a single image with two paired noise fields."""
from pathlib import Path
import argparse, gc, hashlib, json, os, shutil, sys, time

PROJECT = Path(__file__).resolve().parent
ROOT = None
TIMES={951,901,851,801,751,701,651,601,551,501}
METHODS=[('baseline','baseline',None),('spatial_adamw','spatial','adamw002'),
         ('spatial_reciprocal','spatial','reciprocal'),('spatial_exp002','spatial','exponential'),
         ('spatial_exp0','spatial','exponential_zero'),('only_nrdf','nrdf_only',None),
         ('direct_reciprocal','direct_nrdf','reciprocal'),
         ('direct_exp002','direct_nrdf','exponential'),('direct_exp0','direct_nrdf','exponential_zero')]
SEEDS=(100,101)

def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def tensor_sha(value):return hashlib.sha256(value.detach().contiguous().cpu().numpy().tobytes()).hexdigest()

def prepare_package(case_directory):
    package = ROOT / 'package'
    shutil.copytree(PROJECT / 'runtime', package, ignore=shutil.ignore_patterns('__pycache__'))
    (package / 'inputs').mkdir()
    for name in ('available_rgb.png', 'mask.png', 'target_pose.png', 'source_openpose.json'):
        shutil.copyfile(case_directory / 'inputs' / name, package / 'inputs' / name)
    shutil.copyfile(case_directory / 'reference.json', package / 'reference.json')
    shutil.copyfile(PROJECT / 'case_eval.py', ROOT / 'case_eval.py')
    return package


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path, help='Local model and device configuration')
    parser.add_argument('--case-dir', required=True, type=Path, help='Case reference.json and inputs directory')
    parser.add_argument('--output', required=True, type=Path, help='A new output directory')
    parser.add_argument('--finite-difference', action='store_true', help='Check the first Direct gradient')
    parser.add_argument('--reference-conditioning', type=Path, help='Optional prior NPZ for exact conditioning parity')
    parser.add_argument('--reference-noise', type=Path, help='Optional prior NPZ with seed 100 under key B or 100')
    return parser.parse_args()


def main():
    global ROOT
    args = arguments()
    configuration = args.config.resolve()
    settings = json.loads(configuration.read_text(encoding='utf-8'))

    def local_path(value):
        return str((configuration.parent / Path(value).expanduser()).resolve())

    model_manifest = json.loads((PROJECT / 'model_manifest.json').read_text(encoding='utf-8'))
    MODEL = dict(model_manifest['model'], snapshot=local_path(settings['sdxl_snapshot']))
    CONFIG = model_manifest['scheduler']
    HYBRIK_ASSET = {key: local_path(settings['hybrik'][key]) for key in ('repo', 'python', 'config', 'checkpoint')}
    HYBRIK_ASSET['nrdf_checkpoint'] = local_path(settings['nrdf_checkpoint'])
    main_gpu = str(settings['main_gpu'])
    WORKER_GPU = str(settings['worker_gpu'])
    if not main_gpu.isdecimal() or not WORKER_GPU.isdecimal() or int(main_gpu) == int(WORKER_GPU):
        raise ValueError('main_gpu and worker_gpu must be distinct CUDA device indices')
    os.environ['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
    os.environ['CUDA_VISIBLE_DEVICES'] = main_gpu
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'

    case_directory = args.case_dir.resolve()
    reference = json.loads((case_directory / 'reference.json').read_text(encoding='utf-8'))
    ANN, MODE = reference['case'].split('/', 1)
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    import fcntl
    lock = (output.parent / 'launcher.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    output.mkdir()
    ROOT = output

    import numpy as np
    import torch
    from PIL import Image
    from diffusers import AutoPipelineForInpainting, EulerDiscreteScheduler

    package = prepare_package(case_directory)
    sys.path.insert(0, str(package))
    from common import read_json,write_json
    from low_memory import cuda_sampling_class
    from sequential_cfg import install as install_cfg
    from model import load_head,forward
    from engine import Controller
    from spatial_update import install
    from native_runtime import render
    from service_client import Client
    install(Controller)
    free,total=torch.cuda.mem_get_info(0)
    if free<40.75*2**30:raise RuntimeError('Need 40.75 GiB free on main GPU; no existing process stopped')
    torch.cuda.set_per_process_memory_fraction((free-1.5*2**30)/total,0)
    for obj in (torch.backends,torch.backends.cuda.matmul,torch.backends.cudnn,torch.backends.cudnn.conv):obj.fp32_precision='ieee'
    model=Path(MODEL['snapshot'])
    for relative,record in MODEL['files'].items():assert sha(model/relative)==record['sha256']
    pipe=AutoPipelineForInpainting.from_pretrained(str(model),torch_dtype=torch.float16,variant='fp16',use_safetensors=True,local_files_only=True,add_watermarker=False)
    pipe.unet.to('cuda',dtype=torch.float32);pipe.vae.to('cuda',dtype=torch.float32)
    pipe.text_encoder.to('cpu',dtype=torch.float32);pipe.text_encoder_2.to('cpu',dtype=torch.float32)
    pipe.__class__=cuda_sampling_class(type(pipe));pipe.set_progress_bar_config(disable=True)
    for module in (pipe.unet,pipe.vae,pipe.text_encoder,pipe.text_encoder_2):module.eval().requires_grad_(False)
    pipe.unet.enable_gradient_checkpointing();pipe.vae.enable_gradient_checkpointing();install_cfg(pipe)
    ref=read_json(package/'reference.json')
    head_path = Path(local_path(settings['spatial_head']))
    assert sha(head_path)==ref['spatial_sha256']
    head,hooks,spec=load_head(head_path,pipe)
    with np.load(local_path(settings['frozen_text_conditions']), allow_pickle=False) as z:
        common={k:torch.from_numpy(z[k].copy()).to('cuda',dtype=torch.float32) for k in ('context','text_embeds','time_ids')}
    image=Image.open(package/'inputs/available_rgb.png').convert('RGB');mask=Image.open(package/'inputs/mask.png').convert('L')
    rgb=np.asarray(image);missing=np.asarray(mask)>127;assert (rgb[missing]==0).all()
    fields={}
    for seed in SEEDS:
        generator=torch.Generator(device='cuda').manual_seed(seed)
        fields[str(seed)]=torch.randn((1,4,128,128),device='cuda',dtype=torch.float32,generator=generator)
    np.savez_compressed(package/'inputs/noise_fields.npz',**{key:value.cpu().numpy() for key,value in fields.items()})
    # Fix VAE sampling once per image, independently of the noise varied in the study.
    preparation=torch.Generator(device='cuda').manual_seed(100)
    torch.randn((1,4,128,128),device='cuda',dtype=torch.float32,generator=preparation)
    with torch.no_grad():
        image_tensor=pipe.image_processor.preprocess(image,height=1024,width=1024).to('cuda',dtype=torch.float32)
        binary=pipe.mask_processor.preprocess(mask,height=1024,width=1024).to('cuda',dtype=torch.float32)
        common['mask'],common['masked_image_latent']=pipe.prepare_mask_latents(binary,image_tensor*(binary<.5),1,1024,1024,torch.float32,'cuda',preparation,True)
    np.savez_compressed(ROOT/'frozen_conditioning.npz',**{k:v.detach().cpu().numpy() for k,v in common.items()})
    noise={seed:fields[str(seed)].half().float() for seed in SEEDS}
    if args.reference_conditioning:
        with np.load(args.reference_conditioning, allow_pickle=False) as saved:
            for key, value in common.items():
                torch.testing.assert_close(value.cpu(), torch.from_numpy(saved[key].copy()), rtol=0, atol=0)
    if args.reference_noise:
        with np.load(args.reference_noise, allow_pickle=False) as saved:
            key = 'B' if 'B' in saved else '100'
            torch.testing.assert_close(fields['100'].cpu(), torch.from_numpy(saved[key].copy()), rtol=0, atol=0)
    available=torch.from_numpy(rgb.copy().transpose(2,0,1)).cuda().float()[None]/255
    pixelmask=torch.from_numpy(missing.astype(np.float32)).cuda()[None,None]
    target=torch.from_numpy((np.asarray(Image.open(package/'inputs/target_pose.png').convert('RGB').resize((128,128)),np.float32)/255-.5).transpose(2,0,1))[None].cuda()
    dump(ROOT/'protocol.json',dict(case=ANN+'/'+MODE,seeds=list(SEEDS),methods=METHODS,trajectories=len(SEEDS)*len(METHODS),
        strength=1.,missing_rgb=[0,0,0],steps=100,cfg=7.5,prompt='frozen empty text',model=MODEL,
        spatial_only_optimizer='Original fresh AdamW lr .02, betas (.9,.999), eps 1e-8, weight_decay 0',direct_schedules=['1/s','0.02**((s-1)/49)','(0.02**((s-1)/49)-.02)/.98'],
        active_steps=list(range(5,51,5)),direct_initial_eta=.02,direct_line_search_trials=12,teacher='RDFGrad',teacher_initial_eta=.05,teacher_steps=20,
        only_nrdf_means='No Spatial correction; HybrIK to RDFGrad teacher to quaternion tracking VJP into latent',
        shared_VAE_conditioning_per_image=True,latent_noise_FP16_rounded=True,computation='FP32 IEEE',hidden_RGB_used=False,
        RGB_content_repair_enabled=False,RGB_harmonization_display_only=True,
        recording='All 100 raw RGB, composite RGB and readout frames; 40-60 each step for RGB OpenPose',
        conditioning_sha256={k:tensor_sha(v) for k,v in common.items()},input_sha256=sha(package/'inputs/available_rgb.png')))
    def scheduler(count):
        pipe.scheduler=EulerDiscreteScheduler.from_config(CONFIG);pipe.scheduler.set_timesteps(count,device='cuda');return pipe.scheduler
    # Per-image official/native parity with the actual mask and frozen VAE conditions.
    pipe.scheduler=EulerDiscreteScheduler.from_config(CONFIG)
    with torch.no_grad():
        native=pipe(prompt=None,image=image,mask_image=mask,height=1024,width=1024,strength=1.,num_inference_steps=5,guidance_scale=7.5,
            latents=noise[100].clone(),masked_image_latents=common['masked_image_latent'][:1].clone(),generator=torch.Generator(device='cuda').manual_seed(100),
            prompt_embeds=common['context'][1:2],negative_prompt_embeds=common['context'][:1],pooled_prompt_embeds=common['text_embeds'][1:2],negative_pooled_prompt_embeds=common['text_embeds'][:1],output_type='latent').images
        s=scheduler(5);z=noise[100].clone()*s.init_noise_sigma
        for t in s.timesteps:
            eps,_=forward(pipe,z,t,common['mask'],common['masked_image_latent'],common['context'],{k:common[k] for k in ('text_embeds','time_ids')},hooks,head,use_emb=spec['use_emb'])
            z=s.step(eps,t,z).prev_sample
        torch.testing.assert_close(z,native,rtol=0,atol=0);hooks.clear()
    dump(ROOT/'manual_official_parity.json',dict(passed=True,steps=5,exact_latent_equal=True))
    dump(ROOT/'discovery.json',dict(selected=HYBRIK_ASSET))
    client=Client(ROOT,HYBRIK_ASSET,WORKER_GPU);records=[];first_direct_checked=False
    try:
        for seed in SEEDS:
            execution=sorted(METHODS,key=lambda x:x[0]!='only_nrdf') if seed==100 else METHODS
            for label,method,schedule in execution:
                torch.manual_seed(100);torch.cuda.manual_seed_all(100)
                tag=label+'_seed'+str(seed);dest=ROOT/'runs'/tag;dest.mkdir(parents=True,exist_ok=True)
                observer=ROOT/'observations'/tag;ctrl=Controller(pipe,head,hooks,spec,common,available,pixelmask,target,client,method,observer)
                ctrl.expected_steps=100;ctrl.guidance_timesteps=TIMES;ctrl.visible_gate_slack_px=None
                ctrl.spatial_optimizer='adamw' if label=='spatial_adamw' else 'rms';ctrl.spatial_step_size=.02;ctrl.spatial_schedule=schedule
                if method in ('direct_nrdf','nrdf_only'):
                    original=ctrl.direct_step;checked=[False]
                    check_this = args.finite_difference and not first_direct_checked
                    def direct(*args,**kwargs):
                        first=not checked[0];kwargs.update(check=first and check_this,keep=first)
                        answer=original(*args,**kwargs)
                        if first:checked[0]=True;print('DIRECT CHAIN READY',tag,'FD',check_this,flush=True)
                        return answer
                    ctrl.direct_step=direct
                s=scheduler(100);z=noise[seed].clone()*s.init_noise_sigma;initial=tensor_sha(z)
                frames=ROOT/'frames'/tag;frames.mkdir(parents=True,exist_ok=True);manifest=[];start=time.perf_counter()
                print('START',ANN,MODE,tag,flush=True)
                for i,t in enumerate(s.timesteps):
                    with torch.no_grad(),torch.autocast('cuda',enabled=False):
                        s.scale_model_input(z,t);moved,eps=ctrl(i,t,z,None)
                        sigma=s.sigmas[s.step_index].to(moved);preview,_=render(pipe,moved-sigma*eps)
                        preview.save(frames/f'raw_{i:03d}.png');Image.composite(preview,image,mask).save(frames/f'composite_{i:03d}.png')
                        shutil.copyfile(observer/'spatial_readout'/f'step_{i:03d}.png',frames/f'readout_{i:03d}.png')
                        manifest.append(dict(index=i,step=i+1,timestep=float(t),kind='decoded clean estimate'))
                        z=s.step(eps,t,moved).prev_sample
                        if i==49:np.savez_compressed(dest/'latent_after_step_050.npz',latent=z.cpu().numpy(),next_step_index=np.array(50),timesteps=s.timesteps.cpu().numpy(),sigmas=s.sigmas.cpu().numpy())
                    if i==0 or int(t) in TIMES or i==99:print('STEP',tag,i+1,round(time.perf_counter()-start,1),flush=True)
                    hooks.clear()
                with torch.no_grad():raw,decode=render(pipe,z)
                raw.save(dest/'final_raw.png');composite=Image.composite(raw,image,mask);composite.save(dest/'final_composited.png')
                raw.save(frames/'raw_099.png');composite.save(frames/'composite_099.png');manifest[-1]['kind']='actual final output'
                for entry in manifest:
                    i=entry['index'];entry.update(raw_sha256=sha(frames/f'raw_{i:03d}.png'),composite_sha256=sha(frames/f'composite_{i:03d}.png'))
                dump(frames/'manifest.json',manifest)
                assert np.array_equal(np.asarray(composite)[~missing],rgb[~missing])
                ctrl.finish();observed=read_json(observer/'complete.json')
                assert observed['spatial_updates']==(10 if method in ('spatial','direct_nrdf') else 0)
                assert observed['nrdf_teacher_calls']==(10 if method in ('direct_nrdf','nrdf_only') else 0)
                if method in ('direct_nrdf','nrdf_only') and check_this:
                    assert checked[0];first_direct_checked=True
                record=dict(case=ANN+'/'+MODE,tag=tag,label=label,method=method,seed=seed,schedule=schedule,steps=100,
                    initial_sha256=initial,noise_sha256=tensor_sha(noise[seed]),wall_seconds=time.perf_counter()-start,
                    observed=observed,recorded_frames=100,final_sha256=sha(dest/'final_composited.png'))
                dump(dest/'complete.json',record);records.append(record);dump(ROOT/'progress.json',records)
                print('TRAJECTORY COMPLETE',tag,'seconds',round(record['wall_seconds'],1),flush=True)
                del ctrl;gc.collect();torch.cuda.empty_cache()
        for seed in SEEDS:assert len({r['initial_sha256'] for r in records if r['seed']==seed})==1
        dump(ROOT/'complete.json',dict(records=records,trajectories=len(SEEDS)*len(METHODS),all_known_RGB_exact=True,all_100_frames_saved=True,
            actual_full_chain_fd_checks=int(first_direct_checked),RGB_content_repair_enabled=False))
    finally:client.close();hooks.close()

if __name__=='__main__':
    try:main()
    except BaseException:
        import traceback
        if ROOT is not None:
            dump(ROOT / 'failure.json', {'traceback': traceback.format_exc()})
        raise
