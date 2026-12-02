"""Automatic RGB/OpenPose export, including each step from 40 through 60."""
from pathlib import Path
import hashlib,json,sys,time,traceback
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent
STEPS=sorted({1,*range(5,101,5),*range(40,61)})
LABELS={'baseline':'Baseline SDXL','spatial_adamw':'Spatial AdamW .02',
        'spatial_reciprocal':'Spatial 1/s','spatial_exp002':'Spatial exp to .02','spatial_exp0':'Spatial exp to 0',
        'only_nrdf':'Only NRDF','direct_reciprocal':'Direct 1/s','direct_exp002':'Direct exp to .02','direct_exp0':'Direct exp to 0'}
LABELS['nrdf_readout']='NRDF + Readout'
LABELS['nrdf_readout_3d']='NRDF + 3D Readout'
LABELS['visible_direct_adamw']='Visible Spatial AdamW .02 + NRDF'
LABELS['visible_direct_reciprocal']='Visible Spatial 1/s + NRDF'
LABELS['visible_direct_fixed_shape']='Visible Spatial 1/s + NRDF | fixed shape'
for prefix, label in (('spatial_adamw','Spatial AdamW'), ('direct_reciprocal','Direct 1/s')):
    for interval in (1,2):
        for end in (50,100):
            LABELS[f'{prefix}_{end}_every{interval}']=f'{label} | 1-{end} | Every {interval}'
    LABELS[f'{prefix}_100_every5']=f'{label} | 1-100 | Every 5'
def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def wait(path):
    started=time.monotonic()
    while not path.is_file():
        if (ROOT/'failure.json').is_file():raise RuntimeError('Generation failed; see failure.json')
        if time.monotonic()-started>14400:raise TimeoutError(str(path))
        time.sleep(3)
def font(n):return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
def fit(board,picture,box):
    x,y,w,h=box;picture=picture.copy();picture.thumbnail((w,h),Image.Resampling.LANCZOS);board.paste(picture,(x+(w-picture.width)//2,y+(h-picture.height)//2))
def gif(path,frames):
    path.parent.mkdir(parents=True,exist_ok=True);duration=[550]*len(frames);duration[0]=900;duration[-1]=1500
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=duration,loop=0,disposal=2,optimize=False)
    with Image.open(path) as im:assert im.n_frames==len(frames)
def method_gif(tag,label,steps,box,suffix):
    frames=[];folder=ROOT/'inspection'/tag
    for step in steps:
        i=step-1;board=Image.new('RGB',(1000,470),'#edf3f3');d=ImageDraw.Draw(board)
        d.text((18,10),f'{ROOT.name} | {label} | Step {step}/100',font=font(20),fill='#19323e')
        d.text((18,40),'Color: OpenPose on raw RGB. Photo: RGB 100%. Readout is not detection.',font=font(13),fill='#4f6875')
        for col,(kind,ext,heading) in enumerate([('rgb100','jpg','Generated RGB'),('bones','png','OpenPose vs target'),('readout','png','Internal Spatial readout')]):
            x=18+col*328;d.text((x,65),heading,font=font(14),fill='#19323e')
            p=Image.open(folder/f'{kind}_{i:03d}.{ext}').convert('RGB')
            if kind=='readout':p=p.resize((1024,1024),Image.Resampling.NEAREST)
            fit(board,p.crop(box),(x,91,310,350))
        frames.append(board)
    dest=ROOT/'gifs'/(tag+'_'+suffix+'.gif');gif(dest,frames);return dest
def comparison(seed,labels,steps,box,suffix):
    frames=[]
    columns=5 if len(labels)==10 else 3
    rows=(len(labels)+columns-1)//columns
    for step in steps:
        i=step-1;board=Image.new('RGB',(18+574*columns,105+365*rows),'#edf3f3');d=ImageDraw.Draw(board)
        d.text((18,10),f'{ROOT.name} | Seed {seed} | Step {step}/100',font=font(25),fill='#19323e')
        d.text((18,48),'Each panel: RGB 100% and independent OpenPose.',font=font(17),fill='#4f6875')
        for index,label in enumerate(labels):
            x=18+(index%columns)*574;y=85+(index//columns)*365
            d.text((x,y),LABELS[label],font=font(20),fill='#19323e')
            folder=ROOT/'inspection'/(label+'_seed'+str(seed))
            for col,(kind,ext) in enumerate([('rgb100','jpg'),('bones','png')]):
                fit(board,Image.open(folder/f'{kind}_{i:03d}.{ext}').convert('RGB').crop(box),(x+col*278,y+32,270,320))
        frames.append(board)
    dest=ROOT/'gifs'/('comparison_seed'+str(seed)+'_'+suffix+'.gif');gif(dest,frames)
    for step in (40,50,60):
        if step in steps:frames[steps.index(step)].save(ROOT/'gifs'/f'comparison_seed{seed}_step{step:03d}.png')
    return dest
def main():
    import torch
    from controlnet_aux import OpenposeDetector
    from controlnet_aux.open_pose import draw_poses
    wait(ROOT/'protocol.json');sys.path.insert(0,str(ROOT/'package'))
    from pose_helpers import normalized_points,choose_pose,pose_comparison
    from harmonic_support import harmonic
    torch.set_num_threads(8);detector=OpenposeDetector.from_pretrained('lllyasviel/ControlNet').to('cpu')
    protocol=json.loads((ROOT/'protocol.json').read_text());inputs=ROOT/'package/inputs'
    available=np.asarray(Image.open(inputs/'available_rgb.png').convert('RGB'));mask=np.asarray(Image.open(inputs/'mask.png').convert('L'))>127
    yy,xx=np.where(mask);x0,y0,x1,y1=int(xx.min()),int(yy.min()),int(xx.max())+1,int(yy.max())+1
    assert mask.sum()==(x1-x0)*(y1-y0) and x0>0 and y0>0 and x1<1024 and y1<1024
    yy,xx=np.where((available!=available[0,0]).any(-1)&~mask);box=(int(xx.min()),int(yy.min()),int(xx.max())+1,int(yy.max())+1)
    oracle=protocol.get('source_skeleton_used',True)
    if oracle:
        source=normalized_points(json.loads((inputs/'source_openpose.json').read_text())['selected_body_keypoints'])
        target=np.asarray(Image.open(inputs/'target_pose.png').convert('RGB'));gray=np.zeros_like(target);gray[target.max(2)>8]=110
    else:
        source=normalized_points(json.loads((inputs/'visible_pose.json').read_text())['points'])
        gray=np.zeros_like(available)
    results=[];all_gifs=[];labels=[x[0] for x in protocol['methods']]
    for seed in protocol['seeds']:
        for label in labels:
            tag=label+'_seed'+str(seed);run=ROOT/'runs'/tag;wait(run/'complete.json')
            paths=ROOT/'frames'/tag;folder=ROOT/'inspection'/tag;folder.mkdir(parents=True,exist_ok=True)
            manifest={x['step']:x for x in json.loads((paths/'manifest.json').read_text())};frames=[]
            for step in STEPS:
                i=step-1;path=paths/f'composite_{i:03d}.png';assert sha(path)==manifest[step]['composite_sha256']
                rgb=np.asarray(Image.open(path).convert('RGB'));assert np.array_equal(rgb[~mask],available[~mask])
                with torch.no_grad():poses=detector.detect_poses(rgb.copy(),include_hand=False,include_face=False)
                candidates=[normalized_points([None if k is None else dict(x=float(k.x),y=float(k.y)) for k in p.body.keypoints]) for p in poses]
                selected,rule=choose_pose(candidates,mask,source);points=[None]*18 if selected is None else candidates[selected]
                bones=np.asarray(draw_poses([] if selected is None else [poses[selected]],1024,1024,draw_body=True,draw_hand=False,draw_face=False),np.uint8)
                display=gray.copy();support=bones.max(2)>0;display[support]=bones[support]
                raw=np.asarray(Image.open(paths/f'raw_{i:03d}.png').convert('RGB')).astype(float)
                field=harmonic(available[y0-1,x0:x1].astype(float)-raw[y0-1,x0:x1],available[y1,x0:x1].astype(float)-raw[y1,x0:x1],available[y0:y1,x0-1].astype(float)-raw[y0:y1,x0-1],available[y0:y1,x1].astype(float)-raw[y0:y1,x1])
                colour=available.copy();colour[y0:y1,x0:x1]=np.rint(raw[y0:y1,x0:x1]+field).clip(0,255).astype(np.uint8)
                Image.fromarray(rgb).save(folder/f'raw_{i:03d}.jpg',quality=94)
                Image.fromarray(colour).save(folder/f'rgb100_{i:03d}.jpg',quality=94)
                Image.fromarray(display).save(folder/f'bones_{i:03d}.png')
                shutil_path=folder/f'readout_{i:03d}.png';shutil_path.write_bytes((paths/f'readout_{i:03d}.png').read_bytes())
                record=dict(**manifest[step],selected_index=selected,selected_body_keypoints=points,selection_rule=rule,comparison=pose_comparison(source,points,mask) if oracle else None,RGB_source='uncorrected composite',colour_display_only=True)
                dump(folder/f'pose_{i:03d}.json',record);frames.append(record)
                dump(ROOT/'pose_progress.json',dict(completed=len(results),total=len(labels)*len(protocol['seeds']),tag=tag,step=step))
            assert [x['step'] for x in frames if 40<=x['step']<=60]==list(range(40,61))
            dump(folder/'complete.json',dict(frames=frames))
            for steps,suffix in [(list(range(40,61)),'steps040-060'),([1,*range(5,101,5)],'full')]:
                dest=method_gif(tag,LABELS[label],steps,box,suffix);all_gifs.append(dest.relative_to(ROOT).as_posix())
            result=dict(tag=tag,label=label,seed=seed,final=frames[-1],frames=frames)
            results.append(result);dump(ROOT/'pose_results.json',results)
            print('POSE AND GIF COMPLETE',tag,flush=True)
        for steps,suffix in [(list(range(40,61)),'steps040-060'),([1,*range(5,101,5)],'full')]:
            dest=comparison(seed,labels,steps,box,suffix);all_gifs.append(dest.relative_to(ROOT).as_posix())
    expected=len(labels)*len(protocol['seeds'])
    assert len(results)==expected and len(all_gifs)==2*expected+2*len(protocol['seeds'])
    dump(ROOT/'pose_complete.json',dict(results=results,gifs=all_gifs,focus_every_step=True,focus_steps=list(range(40,61)),
        independent_of='Spatial readout and HybrIK/NRDF',pseudo_reference=oracle,display_RGB_only=True))

if __name__=='__main__':
    try:main()
    except BaseException:dump(ROOT/'pose_failure.json',dict(traceback=traceback.format_exc()));raise
