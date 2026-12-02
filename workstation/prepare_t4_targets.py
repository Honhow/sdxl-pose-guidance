"""Prepare T4 teachers on the workstation; never starts SDXL or chooses a teacher."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, socket, subprocess, sys, time

HERE=Path(__file__).resolve().parent
PROJECT=HERE/'project' if (HERE/'project').is_dir() else HERE.parent/'project'
sys.path.insert(0,str(PROJECT/'runtime'))

def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def preparation_source(root):
    host=read(root/'preparation_host.json').get('host_alias')
    if host not in ('ws1auto','ws2auto'):
        raise ValueError('Preparation requires a deployment preparation_host.json with ws1auto or ws2auto')
    return dict(source_host=host,source_hostname=socket.gethostname())

def baseline_case(root,name):
    result=root/'reference_b0'/name.replace('/','_')
    if not (result/'protocol.json').is_file(): raise FileNotFoundError(result)
    return result

def validate_baseline(root,name):
    import numpy as np
    ref=baseline_case(root,name);case=root/'cases'/name
    protocol=read(ref/'protocol.json')
    if protocol['case']!=name or protocol['steps']!=100 or protocol['cfg']!=7.5 or protocol['strength']!=1:
        raise ValueError('B0 protocol differs: '+name)
    if sha(case/'inputs/available_rgb.png')!=protocol['input_sha256']:
        raise ValueError('B0 input mismatch: '+name)
    for relative in ('inputs/mask.png',):
        if sha(case/relative)!=sha(ref/'package'/relative):raise ValueError('B0 input mismatch: '+relative)
    for a,b in ((case/'inputs/noise_fields.npz',ref/'package/inputs/noise_fields.npz'),
                (case/'frozen_conditioning.npz',ref/'frozen_conditioning.npz')):
        with np.load(a,allow_pickle=False) as left,np.load(b,allow_pickle=False) as right:
            if set(left.files)!=set(right.files):raise ValueError('B0 tensor keys mismatch')
            for key in left.files:
                if left[key].dtype!=right[key].dtype or not np.array_equal(left[key],right[key]):
                    raise ValueError('B0 input tensor mismatch: '+key)
    for seed in (100,101):
        tag=f'B0_sdxl_baseline_seed{seed}';record=read(ref/'runs'/tag/'complete.json')
        if record['method']!='baseline' or record['active_guidance_steps'] or record['observed']['spatial_updates'] or record['observed']['direct_updates']:
            raise ValueError('B0 reference is guided')
        if sha(ref/'runs'/tag/'final_composited.png')!=record['final_sha256']:raise ValueError('B0 final hash mismatch')
        manifest=read(ref/'frames'/tag/'manifest.json')
        for index,kind in ((0,'raw'),(1,'raw'),(2,'raw'),(3,'raw'),(19,'composite')):
            path=ref/'frames'/tag/f'{kind}_{index:03d}.png'
            if sha(path)!=manifest[index][kind+'_sha256']:raise ValueError('B0 frame hash mismatch')
    return ref

def prepared_case(root,name,gpu):
    preparation_origin=preparation_source(root)
    import numpy as np
    from PIL import Image,ImageDraw
    from t4_geometry import visible_points,normalized,pixels,stitch,masked_bones,direction_errors,EDGES,FACE_VERTICES
    from select_gpu import load_host_config
    dest=root/'targets'/name
    if dest.exists():raise FileExistsError('Preparation preserves existing targets; use a new batch: '+str(dest))
    reference=validate_baseline(root,name);case=root/'cases'/name
    dest.mkdir(parents=True);package=dest/'package'
    shutil.copytree(PROJECT/'runtime',package,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(case/'inputs',package/'inputs')
    shutil.copyfile(case/'reference.json',package/'reference.json')
    # Bootstrap only the crop, with zero OpenPose anchors. Replace it with HybrIK below.
    bbox=read(reference/'package/inputs/visible_pose.json')['bbox']
    write(package/'inputs/visible_pose.json',dict(points=[None]*18,bbox=bbox))
    host=load_host_config(root,read(PROJECT/'model_manifest.json')['model']['revision'])
    repo=Path(host['paths']['hybrik_repo']);envs=Path(host['paths']['conda_envs'])
    asset=dict(repo=str(repo),python=str(envs/'hybrik/bin/python'),
        config=str(repo/'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
        checkpoint=str(repo/'pretrained_models/hybrik_hrnet.pth'),nrdf_checkpoint=host['paths']['nrdf_checkpoint'])
    write(dest/'discovery.json',dict(selected=asset))
    sys.path.insert(0,str(package))
    from service_client import Client
    from hybrik_service import render_pose
    from analyze_dose import load_source
    image=Image.open(case/'inputs/available_rgb.png').convert('RGB');rgb=np.asarray(image,np.float32)/255
    mask=np.asarray(Image.open(case/'inputs/mask.png').convert('L'))>127
    if rgb.shape!=(1024,1024,3) or np.any(rgb[mask]):raise ValueError('Expected black-masked 1024 input')
    client=Client(dest,asset,gpu)
    try:initial,initial_info,_=client.call('target',rgb.transpose(2,0,1),nrdf=False,include_t4_points=True)
    finally:client.close()
    visible=visible_points(initial['openpose0'],mask,8)
    anchors=dict(points=normalized(visible),bbox=bbox,source='HybrIK on available_rgb.png',
        dilation_px=8,face_vertices=list(FACE_VERTICES),input_sha256=sha(case/'inputs/available_rgb.png'))
    write(dest/'visible_pose_hybrik.json',anchors);write(package/'inputs/visible_pose.json',anchors)
    bones=masked_bones(initial['openpose0'],mask)
    source=load_source(root/'source_pose',name);source_px=pixels(source) if source else None
    write(dest/'input_hybrik.json',dict(points_px=initial['openpose0'].tolist(),masked_bones=bones,info=initial_info))
    client=Client(dest,asset,gpu);comparisons=[];panels=[]
    try:
        input_teacher,input_info,_=client.call('target',rgb.transpose(2,0,1),nrdf=True,include_t4_points=True)
        for seed in (100,101):
            folder=dest/f'seed{seed}';folder.mkdir();tag=f'B0_sdxl_baseline_seed{seed}'
            sources=dict(input=case/'inputs/available_rgb.png',b0_final=reference/'runs'/tag/'final_composited.png',
                         b0_step20=reference/'frames'/tag/'composite_019.png')
            targets={};records=[];final_raw=None
            for teacher_source,path in sources.items():
                if teacher_source=='input':arrays,info=input_teacher,input_info
                else:
                    photo=np.asarray(Image.open(path).convert('RGB'),np.float32)/255
                    arrays,info,_=client.call('target',photo.transpose(2,0,1),nrdf=True,include_t4_points=True)
                if teacher_source=='b0_final':final_raw=arrays['openpose0']
                target,assembly=stitch(visible,arrays['openposetarget']);targets[teacher_source]=target
                raster=render_pose(target)
                png=folder/f'target_{teacher_source}.png'
                Image.fromarray(np.rint(raster*255).astype(np.uint8)).save(png)
                record=dict(seed=seed,source=teacher_source,source_image=str(path),source_sha256=sha(path),
                    points_px=target,points=normalized(target),teacher_points_px=arrays['openposetarget'].tolist(),
                    masked_bones=bones,assembly=assembly,raster_sha256=sha(png),
                    angle_to_source=direction_errors(target,source_px,bones) if source_px else None,teacher=info)
                write(folder/f'target_{teacher_source}.json',record)
                np.savez_compressed(folder/f'teacher_{teacher_source}.npz',**arrays)
                records.append(record)
            b0_error=direction_errors(final_raw,source_px,bones) if source_px else None
            comparisons.append(dict(seed=seed,teachers=[dict(source=r['source'],angle_to_source=r['angle_to_source']) for r in records],
                b0_final_hybrik_to_source=b0_error,source_pose_available=source_px is not None,
                missing_source_reason=('No source_pose for tennis ann_430225' if name.startswith('ann_430225/') else 'No source_pose file found') if source_px is None else None))
            overlay=image.convert('RGBA');tint=Image.new('RGBA',image.size,(255,40,40,0))
            tint.putalpha(Image.fromarray((mask*55).astype(np.uint8)));overlay=Image.alpha_composite(overlay,tint)
            draw=ImageDraw.Draw(overlay)
            colors={'input':'#ffb000','b0_final':'#ff40ff','b0_step20':'#30cfff','visible':'#30ff30','source':'white'}
            for layer_name,points in list(targets.items())+[('source',source_px),('visible',visible)]:
                if points is None:continue
                for a,b in EDGES:
                    if points[a] is not None and points[b] is not None:
                        draw.line([tuple(points[a]),tuple(points[b])],fill=colors[layer_name],width=3 if layer_name!='visible' else 5)
                for p in points:
                    if p is not None:draw.ellipse((p[0]-4,p[1]-4,p[0]+4,p[1]+4),fill=colors[layer_name])
            board=Image.new('RGB',(1024,1090),'#171c23');board.paste(overlay.convert('RGB'),(0,66));d=ImageDraw.Draw(board)
            d.text((10,8),f'{name} seed {seed} | green=HybrIK visible; white=source (if available)',fill='white')
            for i,(layer_name,color) in enumerate(list(colors.items())[:3]):d.text((10+330*i,32),layer_name,fill=color)
            panels.append(board)
    finally:client.close()
    board=Image.new('RGB',(2048,1090));board.paste(panels[0],(0,0));board.paste(panels[1],(1024,0));board.save(dest/'check_overlay.png')
    write(dest/'teacher_compare.json',dict(case=name,seeds=comparisons,masked_bones=bones,
        comparison='2D bone directions, matched bones only; source_pose is evaluation-only'))
    files=[dest/'visible_pose_hybrik.json',dest/'check_overlay.png',dest/'teacher_compare.json']
    files+=list(dest.glob('seed*/target_*.*'))
    write(dest/'prepare_complete.json',dict(case=name,baseline_source=str(reference),**preparation_origin,
        sha256={p.relative_to(dest).as_posix():sha(p) for p in files}))
    print('PREPARED',name,dest/'check_overlay.png',flush=True)

def validate_prepared(root,name,source=None,source_host=None):
    dest=root/'targets'/name;complete=read(dest/'prepare_complete.json')
    if complete['case']!=name:raise ValueError('Preparation case mismatch')
    if complete.get('source_host') not in ('ws1auto','ws2auto'):
        raise ValueError('Preparation source host missing or invalid: '+name)
    if source_host is not None and complete['source_host']!=source_host:
        raise ValueError('Prepared targets came from another host: '+name)
    for relative,expected in complete['sha256'].items():
        if sha(dest/relative)!=expected:raise ValueError('Prepared target changed: '+relative)
    if source is not None:
        if source not in ('input','b0_final','b0_step20'):raise ValueError('Choose t4_teacher_source after reviewing overlays: '+name)
        for seed in (100,101):
            for suffix in ('.png','.json'):
                if not (dest/f'seed{seed}'/f'target_{source}{suffix}').is_file():raise FileNotFoundError(source)
    return dest

def validate_readout_occluded(root,name,source_host,manifest):
    import numpy as np
    sys.path.insert(0,str(PROJECT))
    from run_case import readout_occluded_teacher_sources,required_readout_occluded_sources
    if source_host not in ('ws1auto','ws2auto'):
        raise ValueError('Occluded readout requires the target preparation host')
    default=manifest.get('t4_teacher_source',{}).get(name)
    if default is None:raise ValueError('Unselected teacher: '+name)
    sources=required_readout_occluded_sources(readout_occluded_teacher_sources(manifest['readout_occluded_groups'],default))
    dest=validate_prepared(root,name,source_host=source_host)
    inventory=read(dest/'prepare_complete.json')['sha256']
    baseline=baseline_case(root,name)
    for seed in (100,101):
        tag=f'B0_sdxl_baseline_seed{seed}'
        source_images=dict(input=root/'cases'/name/'inputs/available_rgb.png',
            b0_final=baseline/'runs'/tag/'final_composited.png',
            b0_step20=baseline/'frames'/tag/'composite_019.png')
        for source in sources:
            png=f'seed{seed}/target_{source}.png'
            metadata=f'seed{seed}/target_{source}.json'
            relative=f'seed{seed}/teacher_{source}.npz'
            for filename in (png,metadata,relative):
                if filename not in inventory:raise ValueError('Missing prepared teacher hash: '+filename)
            target=read(dest/metadata)
            if (target['seed']!=seed or target['source']!=source or target['raster_sha256']!=inventory[png]
                    or target['source_sha256']!=sha(source_images[source])):
                raise ValueError(f'Teacher source image or raster mismatch: {name}, seed {seed}, {source}')
            with np.load(dest/relative,allow_pickle=False) as archive:
                qtarget=archive['qtarget']
                if qtarget.shape!=(21,4) or qtarget.dtype!=np.float32 or not np.isfinite(qtarget).all():
                    raise ValueError('Invalid qtarget in '+str(dest/relative))
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--case');p.add_argument('--gpu',type=int)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--validate-generate',action='store_true')
    mode.add_argument('--validate-readout-occluded',action='store_true')
    args=p.parse_args();root=args.root.resolve()
    manifest=read(root/'cases.json')
    from select_gpu import load_host_config
    host=load_host_config(root,read(PROJECT/'model_manifest.json')['model']['revision'])
    os.environ.update(host['environment'])
    if (root/'host.json').is_file():os.environ['POSEGUIDANCE_HOST_CONFIG']=str(root/'host.json')
    else:os.environ.pop('POSEGUIDANCE_HOST_CONFIG',None)
    if args.validate_generate:
        for name in manifest['cases']:
            source=manifest.get('t4_teacher_source',{}).get(name)
            if source is None:raise ValueError('t4_teacher_source not selected after overlay review: '+name)
            validate_baseline(root,name);validate_prepared(root,name,source)
        print('T4 GENERATE PREFLIGHT PASSED');return
    if args.validate_readout_occluded:
        for name in manifest['cases']:
            validate_baseline(root,name)
            validate_readout_occluded(root,name,host['environment'].get('POSEGUIDANCE_HOST_ALIAS'),manifest)
        print('OCCLUDED READOUT PREFLIGHT PASSED');return
    origin=preparation_source(root)
    if args.case:
        if args.case not in manifest['cases']:raise ValueError('Unknown case')
        if args.gpu is None:raise ValueError('Worker GPU required')
        prepared_case(root,args.case,args.gpu);return
    for name in manifest['cases']:
        validate_baseline(root,name)
        if (root/'targets'/name/'prepare_complete.json').is_file():
            validate_prepared(root,name,source_host=origin['source_host']);continue
        while True:
            mode=read(root/'gpu_mode.json') if (root/'gpu_mode.json').is_file() else {}
            allowed=mode.get('gpus',[0,1])
            rows=subprocess.check_output(['nvidia-smi','--query-gpu=index,memory.free','--format=csv,noheader,nounits'],text=True)
            free=[tuple(map(int,row.split(','))) for row in rows.splitlines() if row.strip()]
            candidates=[(i,m) for i,m in free if i in allowed and m>=host['memory_gib']['hybrik_start']*1024]
            if candidates:break
            print('Waiting for HybrIK preparation GPU',flush=True);time.sleep(30)
        gpu=args.gpu if args.gpu is not None else max(candidates,key=lambda x:x[1])[0]
        if gpu not in [i for i,m in candidates]:raise ValueError('Requested GPU unavailable')
        subprocess.run([sys.executable,'-u','-B',__file__,str(root),'--case',name,'--gpu',str(gpu)],check=True,cwd=root)
    write(root/'prepare_complete.json',dict(cases=manifest['cases'],**origin,
        status='Download this host targets/, review check_overlay.png and select t4_teacher_source before generation'))

if __name__=='__main__':main()
