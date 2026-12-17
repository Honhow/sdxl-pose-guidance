"""Native Spatial updates and explicit HybrIK RGB-VJP feedback; no 3D student."""
from pathlib import Path
from contextlib import contextmanager
import copy,json,random,os,subprocess,hashlib
import numpy as np
from PIL import Image
import torch
from common import write_json,write_csv
from plan import LR,LINE_SCALES
from model import forward,spatial_loss

def frozen_rotation_joints(uv,mask,*,fallback=True):
    """Same mask/parent convention as analyze_dose.masked_rotation_joints."""
    from geometry import PARENTS
    def inside(xy):
        x,y=np.rint(xy).astype(int)
        return 0<=y<mask.shape[0] and 0<=x<mask.shape[1] and mask[y,x]
    return sorted({int(PARENTS[c])-1 for c in range(1,24)
                   if 1<=PARENTS[c]<=21 and inside(uv[c])}) or (list(range(21)) if fallback else [])

def frozen_bones(rotations):
    """Mapped limb bones in proximal order; a collar correction includes shoulder->elbow."""
    joints={int(j)+1 for j in rotations};bones=[]
    for chain,extra in (((16,18,20),13),((17,19,21),14),((1,4,7),None),((2,5,8),None)):
        for k in range(2):
            if joints.intersection(chain[:k+1]) or extra in joints:bones.append((chain[k],chain[k+1]))
    return bones

def frozen_projection(geometry,qbar,rotations):
    from geometry import fk,qmat,project
    full=np.array(geometry['q24'],copy=True)
    full[np.asarray(rotations)+1]=np.asarray(qbar)[rotations]
    uv,valid=project(fk(geometry['rest'],qmat(full)),geometry['root'],geometry['focal'],geometry['principal'])
    if not valid.all():raise RuntimeError('Frozen teacher has invalid projected depth')
    return uv

def openpose_turn_target(points,visible,uv0,uvteacher,bones):
    """Pixel coordinates in/out. Preserve detected lengths; connect missing chains at visible ancestors."""
    from geometry import LANDMARKS
    mapping=dict(LANDMARKS);inverse={op:sj for sj,op in LANDMARKS};inverse[1]=12
    original=[None if p is None else np.asarray(p,dtype=float) for p in points]
    visible=[None if p is None else np.asarray(p,dtype=float) for p in visible]
    result=[(p if p is not None else visible[j]) for j,p in enumerate(original)]
    result=[None if p is None else p.copy() for p in result]
    # Scale uses known-region shoulder width, hip width or neck-to-hip distances only.
    ratios=[]
    for a,b in ((2,5),(8,11),(1,8),(1,11)):
        if visible[a] is not None and visible[b] is not None and result[a] is not None and result[b] is not None:
            length=np.linalg.norm(uvteacher[inverse[b]]-uvteacher[inverse[a]])
            if length>1e-6:ratios.append(np.linalg.norm(result[b]-result[a])/length)
    scale=float(np.median(ratios)) if ratios else 1.
    parents={2:1,3:2,4:3,5:1,6:5,7:6,8:1,9:8,10:9,11:1,12:11,13:12}
    fallback=[];records=[]
    def anchor(op):
        if result[op] is not None:return result[op]
        parent=parents.get(op)
        if parent is None or op not in inverse or parent not in inverse:
            raise RuntimeError('No visible ancestor for missing OpenPose limb')
        start=anchor(parent)
        result[op]=start+scale*(uvteacher[inverse[op]]-uvteacher[inverse[parent]])
        fallback.append(dict(joint=op,reason='missing ancestor',anchor=parent))
        return result[op]
    for a,b in bones:
        oa,ob=mapping[a],mapping[b];v0=uv0[b]-uv0[a];vt=uvteacher[b]-uvteacher[a]
        if not np.isfinite([*v0,*vt]).all() or min(np.linalg.norm(v0),np.linalg.norm(vt))<1e-6:
            raise RuntimeError('Degenerate HybrIK bone in frozen Spatial target')
        delta=float(np.arctan2(vt[1],vt[0])-np.arctan2(v0[1],v0[0]))
        delta=float((delta+np.pi)%(2*np.pi)-np.pi)
        start=anchor(oa)
        missing=original[oa] is None or original[ob] is None
        if missing:
            vector=scale*vt
            fallback.append(dict(bone=[a,b],reason='missing limb OpenPose joint',anchor=oa))
        else:
            c,s=np.cos(delta),np.sin(delta)
            vector=np.array([[c,-s],[s,c]])@(original[ob]-original[oa])
        result[ob]=start+vector
        records.append(dict(smpl=[a,b],openpose=[oa,ob],delta_theta_deg=float(np.degrees(delta)),fallback=missing))
    return [None if p is None else p.tolist() for p in result],dict(bones=records,fallback=bool(fallback),
        fallback_details=fallback,scale=scale,scale_source='visible projected bone ratios' if ratios else 'unit scale: no visible scale pair')

OPENPOSE_WORKER = r'''
import json,sys,traceback
import numpy as np
import torch
from controlnet_aux import OpenposeDetector
sys.path.insert(0,sys.argv[1])
from pose_helpers import normalized_points,choose_pose
torch.set_num_threads(8)
detector=OpenposeDetector.from_pretrained('lllyasviel/ControlNet').to('cpu')
print('@@POSE@@'+json.dumps({'ready':True}),flush=True)
for line in sys.stdin:
    request=json.loads(line)
    if request.get('stop'):break
    try:
        rgb=np.load(request['rgb'],allow_pickle=False)
        mask=np.load(request['mask'],allow_pickle=False)
        with torch.no_grad():poses=detector.detect_poses(rgb.copy(),include_hand=False,include_face=False)
        candidates=[normalized_points([None if k is None else dict(x=float(k.x),y=float(k.y)) for k in p.body.keypoints]) for p in poses]
        selected,rule=choose_pose(candidates,mask,request['visible'])
        result=dict(points=[None]*18 if selected is None else candidates[selected],rule=rule)
    except Exception:result=dict(error=traceback.format_exc())
    print('@@POSE@@'+json.dumps(result),flush=True)
'''

def differentiable_rgb(pipe,x0,available,pixelmask):
    sf=float(pipe.vae.config.scaling_factor)
    if getattr(pipe.vae.config,'latents_mean',None) is not None and getattr(pipe.vae.config,'latents_std',None) is not None:
        mu=x0.new_tensor(pipe.vae.config.latents_mean).view(1,4,1,1);sd=x0.new_tensor(pipe.vae.config.latents_std).view(1,4,1,1)
        x0=x0*sd/sf+mu
    else:x0=x0/sf
    rgb=(pipe.vae.decode(x0.float(),return_dict=False)[0].float()/2+.5).clamp(0,1)
    return rgb*pixelmask+available*(1-pixelmask)
def adam(origin,gradient,mask,lr=LR):
    value=origin.detach().clone().requires_grad_(True)
    optimizer=torch.optim.AdamW([value],lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=0)
    value.grad=gradient.detach()*mask
    with torch.no_grad():optimizer.step()
    result=torch.where(mask.bool(),value.detach(),origin.detach());known=~mask.bool().expand_as(origin)
    if not torch.equal(result[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Known latent bytes changed')
    return result
def mask_rms(value,mask):return (value.square().sum()/mask.expand_as(value).sum().clamp_min(1)).sqrt()

class Controller:
    def __init__(self,pipe,head,hooks,spec,common,available,pixelmask,target,client,method,folder):
        self.pipe,self.head,self.hooks,self.spec=pipe,head,hooks,spec
        self.common,self.available,self.pixelmask=common,available,pixelmask
        self.target,self.client,self.method=target,client,method
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        (self.folder/'spatial_readout').mkdir(exist_ok=True);(self.folder/'guidance_target').mkdir(exist_ok=True)
        self.rows=[];self.targets=[]
        self.nrdf_guidance_steps=[];self.log_only_target_records=0
        self.hybrik_steps=[];self.washout_pending=[];self.washout_records=[]
        self.baseline_native_checks=[]
        self.fixed_target_hashes=[]
    def set_input_teacher(self,path,teacher,*,rotation_reference=None,rotation_indices=None):
        """Pin the step-zero teacher without rewriting or normalizing its quaternions."""
        from common import digest
        with np.load(path,allow_pickle=False) as archive:
            geometry={key:archive[key] for key in archive.files}
        qtarget=geometry['qtarget']
        if qtarget.shape!=(21,4) or qtarget.dtype!=np.float32 or not np.isfinite(qtarget).all():
            raise ValueError('Invalid input teacher qtarget: '+str(path))
        mask=self.pixelmask.detach().cpu().numpy().squeeze()>.5
        uv=geometry['uv0']
        if rotation_reference is not None:
            with np.load(rotation_reference,allow_pickle=False) as archive:
                uv=archive['uv0']
        if getattr(self,'parallel_direct_target',None) is not None:rotation_indices=None
        rotations=(frozen_rotation_joints(uv,mask,fallback=False)
            if rotation_indices is None else rotation_indices)
        for value in geometry.values():value.setflags(write=False)
        self.input_teacher=(geometry,teacher,path)
        self.input_qtarget_sha256=hashlib.sha256(qtarget.tobytes()).hexdigest()
        self.input_teacher_sha256=digest(path)
        self.input_rotation_indices=rotations
        self.input_teacher_hashes=[]
        if self.method in ('direct_nrdf','nrdf_only'):
            if not rotations:raise ValueError('Input teacher has no rotations for occluded joints: '+str(path))
            self.frozen_teacher=self.input_teacher
            write_json(self.folder/'direct_input_teacher.json',dict(source_step=0,npz_sha256=self.input_teacher_sha256,
                qtarget_sha256=self.input_qtarget_sha256,rotation_indices=rotations))
    @contextmanager
    def observation(self, scheduler=None):
        """Restore RNG, live scheduler and captured features even on probe failure."""
        live=self.pipe.scheduler;state=np.random.get_state();python_state=random.getstate()
        devices=[torch.cuda.current_device()] if torch.cuda.is_available() else []
        try:
            with torch.random.fork_rng(devices=devices):
                if scheduler is not None:self.pipe.scheduler=scheduler
                with torch.no_grad():yield
        finally:
            self.pipe.scheduler=live;self.hooks.clear();np.random.set_state(state);random.setstate(python_state)
    def washout_measure(self,value,t,sigma,event,k,branch,return_eps=False,direct_loss=None):
        with torch.no_grad():eps,_,rgb=self.evaluate(value,t,sigma,True)
        arrays,info,_=self.client.call('track',rgb,target=str(event['target']),backward=False,adapter=False,keep=False)
        q=np.asarray(arrays['q'],dtype=np.float64);qt=np.asarray(event['qtarget'],dtype=np.float64)
        q=q/np.linalg.norm(q,axis=-1,keepdims=True);qt=qt/np.linalg.norm(qt,axis=-1,keepdims=True)
        angles=np.degrees(2*np.arccos(np.clip(np.abs((q*qt).sum(-1)),0,1)))
        row=dict(s=event['s'],k=k,branch=branch,L=float(info['loss']),angle_deg=float(angles[event['joints']].mean()),
                 sigma=float(sigma),timestep=float(t),target=str(event['target']),rotation_indices=event['joints'])
        if not np.isfinite([row['L'],row['angle_deg']]).all():raise RuntimeError('Nonfinite washout observation')
        if direct_loss is not None:
            direct_loss=float(direct_loss)
            relative=abs(row['L']-direct_loss)/max(abs(row['L']),abs(direct_loss),1e-12)
            row.update(direct_loss=direct_loss,check_failed=relative>1e-2,
                **{branch+'_vs_direct_rel':relative, 'prior_before' if branch=='pre' else 'prior_after':direct_loss})
            if row['check_failed']:
                print('WARNING washout Direct mismatch:',branch,'s=',event['s'],'relative=',relative,flush=True)
        self.washout_records.append(row)
        with (self.folder/'washout.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(row,allow_nan=False)+'\n')
        return (row,eps) if return_eps else row
    def washout_start(self,origin,moved,t,sigma,target_path,geometry,info):
        from geometry import PARENTS
        scheduler=self.pipe.scheduler
        if type(scheduler).__name__!='EulerDiscreteScheduler' or scheduler.config.prediction_type!='epsilon':
            raise RuntimeError('Washout requires deterministic epsilon EulerDiscreteScheduler (s_churn=0)')
        s=int(scheduler.step_index)+1
        if s+int(self.washout_horizon)>len(scheduler.timesteps):raise RuntimeError('Washout horizon exceeds trajectory')
        mask=self.pixelmask.detach().cpu().numpy().squeeze()>0.5
        joints=set()
        for child,xy in enumerate(geometry['uv0']):
            x,y=np.rint(xy).astype(int);parent=int(PARENTS[child])
            if 1<=parent<=21 and 0<=y<mask.shape[0] and 0<=x<mask.shape[1] and mask[y,x]:joints.add(parent-1)
        event=dict(s=s,target=target_path,qtarget=geometry['qtarget'],joints=sorted(joints) or list(range(21)),
                   scheduler=copy.deepcopy(scheduler))
        with self.observation(event['scheduler']):
            pre,eps=self.washout_measure(origin,t,sigma,event,0,'pre',return_eps=True,direct_loss=info['prior_before'])
            post=self.washout_measure(moved,t,sigma,event,0,'post',direct_loss=info['prior_after'])
            event['latent']=event['scheduler'].step(eps,t,origin.detach().clone(),s_churn=0).prev_sample
        self.washout_pending.append(event)
    def washout_follow(self,i,t,origin,sigma):
        remaining=[]
        for event in self.washout_pending:
            k=int(i)+1-event['s']
            with self.observation():self.washout_measure(origin,t,sigma,event,k,'guided')
            scheduler=event['scheduler']
            if scheduler.step_index!=i:raise RuntimeError('Counterfactual Euler index differs from live trajectory')
            with self.observation(scheduler):
                cs=scheduler.sigmas[scheduler.step_index].to(origin)
                _,eps=self.washout_measure(event['latent'],t,cs,event,k,'counterfactual',return_eps=True)
                if k<int(self.washout_horizon):
                    event['latent']=scheduler.step(eps,t,event['latent'],s_churn=0).prev_sample
                    remaining.append(event)
        self.washout_pending=remaining
    def evaluate(self,value,t,sigma,need_rgb=False):
        self.hooks.clear()
        eps,r=forward(self.pipe,value,t,self.common['mask'],self.common['masked_image_latent'],
            self.common['context'],{k:self.common[k] for k in ('text_embeds','time_ids')},self.hooks,self.head,use_emb=self.spec['use_emb'])
        rgb=differentiable_rgb(self.pipe,value-sigma*eps,self.available,self.pixelmask) if need_rgb else None
        return eps,r,rgb
    def evaluate_depth(self,value,t,*,unet_branches=None,keypoint=None):
        return forward(self.pipe,value,t,self.common['mask'],self.common['masked_image_latent'],
            self.common['context'],{k:self.common[k] for k in ('text_embeds','time_ids')},
            self.hooks,self.head if self.pose_guidance else None,use_emb=self.spec['use_emb'],depth=self.depth_head,
            unet_branches=unet_branches,keypoint=keypoint)
    def spatial_step(self,origin,t,sigma,target):
        support=getattr(self,'spatial_support',None)
        mask=self.common['mask'][:1]
        with torch.enable_grad(),torch.autograd.graph.save_on_cpu(pin_memory=True):
            value=origin.detach().clone().requires_grad_(True);_,r,_=self.evaluate(value,t,sigma)
            loss=spatial_loss(r,target,support);g=torch.autograd.grad(loss,value)[0]
        if not bool(torch.isfinite(g).all()):raise RuntimeError('Nonfinite Spatial gradient')
        result=adam(origin,g,mask)
        with torch.no_grad():_,rr,_=self.evaluate(result,t,sigma)
        return result,dict(spatial_before=float(loss.detach()),spatial_after=float(spatial_loss(rr,target,support)),spatial_lr=LR,
            spatial_gradient_norm=float(g.norm()),spatial_displacement_norm=float((result-origin).norm()),
            gradient_mask_rms=float(mask_rms(g*mask,mask)))
    def target_for(self,value,t,sigma,nrdf,keep=False,*,rotation_window=None):
        with torch.no_grad():_,_,rgb=self.evaluate(value,t,sigma,True)
        options={'use_fixed_shape':self.use_fixed_shape} if hasattr(self,'use_fixed_shape') else {}
        if getattr(self,'record_hybrik_steps',False):options['include_joints3d']=True
        if hasattr(self,'robust_visible_points'):options['include_t4_points']=True
        if getattr(self,'readout_occluded_study',False) or hasattr(self,'moving_spatial_window'):
            options['render_target']=False
        if rotation_window is not None:options['rotation_window']=rotation_window
        arrays,info,path=self.client.call('target',rgb,nrdf=nrdf,keep=keep,**options)
        target=None
        if options.get('render_target',True):
            target=torch.from_numpy(arrays['target_raster'].transpose(2,0,1)[None]-.5).to(value)
        return target,arrays,info,path
    def direct_step(self,origin,t,sigma,check=False,keep=False):
        """Build one NRDF teacher, then take up to direct_inner_steps tracking updates toward that fixed target."""
        from resource_guard import check as check_resources
        check_resources()
        if hasattr(self,'hidden_teacher'):
            geometry,teacher,target_path=self.hidden_teacher
        elif getattr(self,'frozen_teacher',None) is not None:
            geometry,teacher,target_path=self.frozen_teacher
        else:_,geometry,teacher,target_path=self.target_for(origin,t,sigma,True,keep)
        inner_total=max(1,int(getattr(self,'direct_inner_steps',1)))
        current=origin;inner=[];first=None
        for inner_index in range(inner_total):
            if inner_index:check_resources()
            current,once=self._direct_once(current,t,sigma,geometry,target_path,check and inner_index==0,keep and inner_index==0)
            once['inner_index']=inner_index;inner.append(once)
            if first is None:first=once
            if not once['accepted']:break
        accepted=[r for r in inner if r['accepted']]
        known=~self.common['mask'][:1].bool().expand_as(current)
        if not torch.equal(current[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Direct correction modified known latent bytes')
        info=dict(teacher=teacher,rgb_gradient=first['rgb_gradient'],full_chain_finite_differences=first['fd'],
            full_latent_gradient_norm=first['gradient_norm'],accepted=bool(accepted),lr=first['lr'],
            trials=first['trials'],prior_before=first['before'],prior_after=accepted[-1]['after'] if accepted else first['before'],
            direct_update_rms=float(mask_rms(current-origin,self.common['mask'][:1])),
            direct_inner_steps_requested=inner_total,direct_inner_steps_accepted=len(accepted),
            inner=[{k:v for k,v in r.items() if k not in ('rgb_gradient','fd')} for r in inner],
            no_spatial_loss_rejection=True,no_percentage_cap=True,visible_gate_slack_px=getattr(self,'visible_gate_slack_px',None),
            rejected_preserves_spatial=True,manual_cross_process_chain_rule=True)
        if getattr(self,'frozen_teacher',None) is not None:info['frozen_target_path']=str(target_path)
        if getattr(self,'washout_horizon',0):self.washout_start(origin,current,t,sigma,target_path,geometry,info)
        return current,info,geometry

    def freeze_teacher(self,arrays,teacher):
        """Called at step 20 on the pre-update observation, before Spatial or Direct."""
        path=self.folder/'frozen_teacher.npz'
        np.savez_compressed(path,**arrays)
        frozen={k:np.array(v,copy=True) for k,v in arrays.items()}
        for v in frozen.values():v.setflags(write=False)
        self.frozen_teacher=(frozen,copy.deepcopy(teacher),path)
        mask=self.pixelmask.detach().cpu().numpy().squeeze()>.5
        self.frozen_rotations=frozen_rotation_joints(arrays['uv0'],mask)
        write_json(self.folder/'frozen_teacher.json',dict(step=20,pre_update=True,
            rotation_indices=self.frozen_rotations,bones=frozen_bones(self.frozen_rotations)))

    def frozen_spatial_target(self,origin,t,sigma,geometry,step):
        from common import PACKAGE,read_json
        from hybrik_service import render_pose
        mask=self.pixelmask.detach().cpu().numpy().squeeze()>.5
        visible=read_json(PACKAGE/'inputs/visible_pose.json')['points']
        if not hasattr(self,'frozen_openpose_process'):
            from resource_guard import check
            check()
            self.frozen_openpose_log=(self.folder/'openpose_worker.log').open('w',encoding='utf-8')
            self.frozen_openpose_process=subprocess.Popen([self.openpose_python,'-u','-B','-c',OPENPOSE_WORKER,str(PACKAGE)],
                env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1'),stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=self.frozen_openpose_log,text=True,bufsize=1)
            self.openpose_answer()
            np.save(self.folder/'openpose_mask.npy',mask,allow_pickle=False)
        with self.observation():
            _,_,rgb=self.evaluate(origin,t,sigma,True)
            pixels=np.rint(rgb[0].float().permute(1,2,0).cpu().numpy()*255).clip(0,255).astype(np.uint8)
        preview=self.folder/f't3_preview_{step:03d}.npy';np.save(preview,pixels,allow_pickle=False)
        self.frozen_openpose_process.stdin.write(json.dumps(dict(rgb=str(preview),mask=str(self.folder/'openpose_mask.npy'),visible=visible))+'\n')
        self.frozen_openpose_process.stdin.flush()
        answer=self.openpose_answer();points,rule=answer['points'],answer['rule']
        to_px=lambda pts:[None if p is None else [p['x']*1024,p['y']*1024] for p in pts]
        uv=frozen_projection(geometry,self.frozen_teacher[0]['qtarget'],self.frozen_rotations)
        bones=frozen_bones(self.frozen_rotations)
        if not bones:raise RuntimeError('Frozen teacher mask has no mapped limb bones')
        target,record=openpose_turn_target(to_px(points),to_px(visible),geometry['uv0'],uv,bones)
        raster=render_pose(target)
        Image.fromarray(np.rint(raster*255).astype(np.uint8)).save(self.folder/f't3_target_{step:03d}.png')
        drift=[np.linalg.norm(np.asarray(a)-b) for a,b in zip(to_px(points),to_px(visible)) if a is not None and b is not None]
        record.update(step=step,openpose=points,selection_rule=rule,uv0=geometry['uv0'].tolist(),
                      visible_drift_px=float(np.mean(drift)) if drift else None,visible_matched=len(drift),
                      uv_teacher=uv.tolist(),target_points_px=target)
        write_json(self.folder/f't3_target_{step:03d}.json',record)
        with (self.folder/'t3_targets.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(record)+'\n')
        return torch.from_numpy(raster.transpose(2,0,1)[None]-.5).to(origin),record

    def openpose_answer(self):
        for line in self.frozen_openpose_process.stdout:
            if line.startswith('@@POSE@@'):
                answer=json.loads(line[len('@@POSE@@'):])
                if 'error' in answer:raise RuntimeError('OpenPose worker: '+answer['error'])
                return answer
            self.frozen_openpose_log.write(line);self.frozen_openpose_log.flush()
        raise RuntimeError('OpenPose CPU worker exited; see '+str(self.folder/'openpose_worker.log'))

    def close_frozen_openpose(self):
        process=getattr(self,'frozen_openpose_process',None)
        if process is None:return
        if process.poll() is None:
            try:process.stdin.write('{"stop":true}\n');process.stdin.flush();process.stdin.close()
            except BrokenPipeError:pass
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
        self.frozen_openpose_log.close()
        del self.frozen_openpose_process
    def direct_tracking_options(self):
        tracking_options={}
        if hasattr(self,'hidden_teacher'):
            tracking_options=dict(rotation_indices=self.input_rotation_indices,
                                  qtarget_sha256=self.hidden_teacher[1]['qtarget_sha256'])
        elif getattr(self,'readout_occluded_study',False) or hasattr(self,'robust_visible_points'):
            tracking_options=dict(rotation_indices=self.input_rotation_indices,qtarget_sha256=self.input_qtarget_sha256)
        return tracking_options

    def initialize_hidden_teacher(self,group,visible,rotation_indices,input_rgb):
        self.hidden_teacher_group=group
        self.hidden_teacher_anchors=visible
        self.input_rotation_indices=rotation_indices
        self.hidden_teacher_dir=self.folder/'hidden_teachers'
        self.hidden_teacher_dir.mkdir(exist_ok=True)
        self.build_hidden_teacher(input_rgb,0,'input')
        self.hidden_teacher_input_path=self.hidden_teacher[2]
        mask=self.pixelmask.detach().cpu().numpy().squeeze()>.5
        if frozen_rotation_joints(self.hidden_teacher[0]['uv0'],mask,fallback=False)!=rotation_indices:
            raise ValueError('Live black-masked input changes the archived occluded rotation set')

    def build_hidden_teacher(self,rgb,step,preview_kind):
        from common import digest
        from hybrik_service import render_pose
        from t4_geometry import stitch

        rule=self.hidden_teacher_group['teacher_rule']
        options={}
        if rule in ('r1','r2'):options['free_rotations']=self.input_rotation_indices
        if rule=='r2' and step:options['stitch_from']=str(self.hidden_teacher_input_path)
        arrays,info,_=self.client.call('target',rgb,nrdf=True,include_t4_points=True,
                                       render_target=False,use_fixed_shape=False,**options)
        target_points,_=stitch(self.hidden_teacher_anchors,arrays['openposetarget'])
        raster=render_pose(target_points)
        self.target=torch.from_numpy(raster.transpose(2,0,1)[None]-.5).to(self.target)
        out=self.hidden_teacher_dir/f'step_{step:03d}'
        preview=out.with_suffix('.png')
        pixels=rgb.detach().float().reshape(3,1024,1024).permute(1,2,0).cpu().numpy()
        Image.fromarray(np.rint(pixels.clip(0,1)*255).astype(np.uint8)).save(preview)
        path=out.with_suffix('.npz')
        np.savez_compressed(path,**arrays)
        info.update(source_step=step,preview_kind=preview_kind,preview_sha256=digest(preview),
                    teacher_npz_sha256=digest(path),qtarget_sha256=hashlib.sha256(arrays['qtarget'].tobytes()).hexdigest(),
                    spatial_raster_sha256=hashlib.sha256(np.rint(raster*255).astype(np.uint8).tobytes()).hexdigest(),
                    rotation_indices=self.input_rotation_indices,teacher_rule=rule,spatial_points_px=target_points)
        write_json(out.with_suffix('.json'),info)
        self.hidden_teacher=(arrays,info,path)

    def hidden_teacher_step(self,origin,t,sigma,step):
        sequential=self.hidden_teacher_group['flow']=='sequential'
        if not sequential:
            with self.observation():
                _,_,rgb=self.evaluate(origin,t,sigma,True)
                self.build_hidden_teacher(rgb,step,'pre_spatial')
        spatial_teacher=self.hidden_teacher[1]
        target=self.target
        spatial_value,info=self.spatial_step(origin,t,sigma,target)
        if sequential:
            with self.observation():
                _,_,rgb=self.evaluate(spatial_value,t,sigma,True)
                self.build_hidden_teacher(rgb,step,'post_spatial')
        moved,direct,arrays=self.direct_step(spatial_value,t,sigma)
        worker=direct['rgb_gradient']
        options=self.direct_tracking_options()
        if any(worker[key]!=expected for key,expected in options.items()):
            raise RuntimeError('Worker used a different moving Direct teacher')
        direct.update(options)
        a=(spatial_value-origin).float().flatten();b=(moved-spatial_value).float().flatten()
        norm_product=a.norm()*b.norm()
        info.update(direct=direct,hidden_spatial_teacher_step=spatial_teacher['source_step'],
                    hidden_spatial_teacher_qtarget_sha256=spatial_teacher['qtarget_sha256'],
                    update_alignment=dict(spatial_move_norm=float(a.norm()),nrdf_move_norm=float(b.norm()),
                        displacement_cosine=float(torch.dot(a,b)/norm_product) if bool(norm_product>0) else None))
        return moved,target,info,arrays

    def direct_gradient(self,origin,t,sigma,target_path,check=False,keep=False,*,select_target=None):
        with torch.enable_grad(),torch.autograd.graph.save_on_cpu(pin_memory=True if select_target is None else origin.is_cuda):
            value=origin.detach().clone().requires_grad_(True);_,_,rgb=self.evaluate(value,t,sigma,True)
            if select_target is None:options=self.direct_tracking_options()
            else:target_path,options=select_target(rgb.detach())
            arrays,gradient_info,_=self.client.call('track',rgb,target=str(target_path),backward=True,adapter=True,fd=check,keep=keep,**options)
            if check:write_json(self.folder/'rgb_finite_difference_checks.json',gradient_info)
            if check and not gradient_info.get('rgb_fd_passed',False):raise RuntimeError('Actual HybrIK RGB finite-difference gate failed: '+str(gradient_info.get('rgb_finite_differences')))
            rgb_gradient=torch.from_numpy(arrays['rgb_gradient']).to(rgb)[None]
            prior_active = 'prior_rgb_gradient' in arrays
            strength = getattr(self, 'prior_step_strength', None)
            if strength is not None and not prior_active:
                raise RuntimeError('Missing NRDF RGB gradient')
            mask = self.common['mask'][:1]
            gradient=torch.autograd.grad(rgb,value,grad_outputs=rgb_gradient,retain_graph=prior_active)[0]*mask
            if prior_active:
                prior_rgb = torch.from_numpy(arrays['prior_rgb_gradient']).to(rgb)[None]
                prior = torch.autograd.grad(rgb,value,grad_outputs=prior_rgb)[0]*mask
                gradient_info.update(q_rms=float(mask_rms(gradient,mask)), d_rms=float(mask_rms(prior,mask)),
                    cosine=float(torch.nn.functional.cosine_similarity(gradient.flatten(), prior.flatten(), dim=0)))
                weight = options['prior_weight']
                if strength is not None:
                    q_rms, d_rms = gradient_info['q_rms'], gradient_info['d_rms']
                    if not np.isfinite([q_rms, d_rms]).all():
                        raise RuntimeError('Nonfinite Direct component RMS')
                    # A zero prior VJP has no direction. Keep the teacher update.
                    weight = strength * q_rms / d_rms if d_rms else 0.
                    gradient_info.update(lambda_t=weight, loss=gradient_info['L_q'] + weight * gradient_info['d'])
                gradient = gradient + weight * prior
        if not bool(torch.isfinite(gradient).all()):raise RuntimeError('Nonfinite full latent VJP')
        return gradient,gradient_info,rgb_gradient

    def _direct_once(self,origin,t,sigma,geometry,target_path,check,keep):
        tracking_options=self.direct_tracking_options()
        gradient,gradient_info,rgb_gradient=self.direct_gradient(origin,t,sigma,target_path,check,keep)
        if getattr(self,'depth_direct_mode',None)=='ZD1n_seq':
            from depth_direct import gradient_diagnostics
            _,diagnostics=gradient_diagnostics((*self.depth_direct_spatial_gradients,gradient),self.common['mask'][:1])
            gradient_info['depth_direct_gradients']=dict(diagnostics,direct_gradient_state='after_spatial')
            del self.depth_direct_spatial_gradients
        if keep:
            np.savez_compressed(self.folder/'direct_chain_input.npz',origin=origin.detach().cpu().numpy(),
                gradient=gradient.detach().cpu().numpy(),mask=self.common['mask'][:1].cpu().numpy())
            write_json(self.folder/'direct_chain_input.json',dict(target=str(target_path),rgb_gradient=gradient_info,
                manually_transported_vjp=True,requires_actual_full_chain_finite_difference=True))
        rms=mask_rms(gradient,self.common['mask'][:1]);before=gradient_info['loss'];records=[]
        result=origin.detach().clone();accepted=False;selected_lr=0.
        visible_slack = getattr(self, 'visible_gate_slack_px', None)
        anchor_indices = geometry['known_smpl_indices']
        anchors = geometry['known_anchors_px']
        initial_error = np.linalg.norm(geometry['uv0'][anchor_indices] - anchors, axis=-1)
        candidate_terms = {}
        def objective(candidate,return_rgb=False,with_visible=False):
            with torch.no_grad():_,_,pic=self.evaluate(candidate,t,sigma,True)
            arguments = {'visible_anchor_errors': True} if with_visible else {}
            _,info,_=self.client.call('track',pic,target=str(target_path),backward=False,adapter=False,keep=False,**arguments,**tracking_options)
            if 'lambda_t' in gradient_info:
                info['loss'] = info['L_q'] + gradient_info['lambda_t'] * info['d']
            if 'L_q' in info:
                candidate_terms.update(L_q=info['L_q'], d=info['d'])
            if with_visible:
                return info['loss'], np.asarray(info['visible_anchor_errors_px'])
            return (info['loss'],pic.detach()) if return_rgb else info['loss']
        fd=[]
        if bool(rms>0):
            direction=gradient/rms
            if check:
                from latent_fd_protocol import execute as chain_protocol
                expected=float((gradient.double()*direction.double()).sum())
                base1=objective(origin);base2=objective(origin)
                repeat_noise=abs(base1-base2)
                def evaluate_difference(epsilon):
                    minus,mrgb=objective(origin-epsilon*direction,True);plus,prgb=objective(origin+epsilon*direction,True)
                    numeric=(plus-minus)/(2*epsilon)
                    linear=float((rgb_gradient.double()*(prgb.double()-mrgb.double())).sum())/(2*epsilon)
                    rel=abs(numeric-expected)/max(abs(numeric),abs(expected),1e-12)
                    lrel=abs(linear-expected)/max(abs(linear),abs(expected),1e-12)
                    signal=abs(plus-minus)>max(20*repeat_noise,8*float(np.spacing(np.float32(max(abs(plus),abs(minus))))))
                    return dict(epsilon=epsilon,autograd=expected,central_difference=numeric,relative_error=rel,
                        rgb_linearized_derivative=linear,linearized_relative_error=lrel,signal_resolved=bool(signal),
                        passed=bool(rel<.15 and lrel<.15 and numeric*expected>0 and linear*expected>0 and signal))
                protocol=chain_protocol(evaluate_difference,expected);fd=protocol['records']
                write_json(self.folder/'full_chain_finite_difference_checks.json',dict(**protocol,target=str(target_path),fixed_target=True,baseline_repeat_noise=repeat_noise))
                if not protocol['passed']:raise RuntimeError('Full SDXL/VAE/HybrIK latent-chain finite-difference gate failed: '+str(fd))
            for k in range(LINE_SCALES):
                lr=LR/(2**k);candidate=torch.where(self.common['mask'][:1].bool(),origin-lr*direction,origin).detach()
                increase = None
                if visible_slack is None:
                    after = objective(candidate)
                else:
                    after, error = objective(candidate, with_visible=True)
                    increase = float(np.max(error - initial_error))
                tracking_ok = np.isfinite(after) and after < before - max(1e-12, before * 1e-6)
                visible_ok = increase is None or (np.isfinite(increase) and increase <= visible_slack)
                ok = tracking_ok and visible_ok and (not candidate_terms or candidate_terms['L_q'] <= gradient_info['L_q'])
                records.append(dict(scale=k,lr=lr,before=before,after=after,accepted=bool(ok), **candidate_terms,
                    visible_max_error_increase_px=increase if increase is None or np.isfinite(increase) else None,
                    tracking_ok=bool(tracking_ok),visible_ok=bool(visible_ok)))
                if ok:result=candidate;accepted=True;selected_lr=lr;break
        known=~self.common['mask'][:1].bool().expand_as(result)
        if not torch.equal(result[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Direct correction modified known latent bytes')
        return result,dict(rgb_gradient=gradient_info,fd=fd,gradient_norm=float(gradient.norm()),accepted=accepted,
            lr=selected_lr,trials=records,before=before,after=records[-1]['after'] if accepted else before)
    def __call__(self,i,t,z,native_eps):
        sigma=self.pipe.scheduler.sigmas[self.pipe.scheduler.step_index].to(z)
        origin=z.detach().clone();target=self.target;info={};arrays=None
        step_arrays=None
        occluded=getattr(self,'readout_occluded_study',False)
        robust=hasattr(self,'robust_visible_points')
        moving=getattr(self,'moving_spatial_target_hashes',None)
        window=getattr(self,'moving_spatial_window',None)
        depth_direct=getattr(self,'depth_direct_mode',None)
        parallel=getattr(self,'parallel_direct_target',None)
        active = int(round(float(t))) in self.guidance_timesteps
        if ((robust and moving is None and not getattr(self,'fixed_raster_only',False)) or
                (occluded and self.method in ('direct_nrdf','nrdf_only'))):
            from common import digest
            geometry,_,path=self.input_teacher
            qhash=hashlib.sha256(geometry['qtarget'].tobytes()).hexdigest()
            if qhash!=self.input_qtarget_sha256 or digest(path)!=self.input_teacher_sha256:
                raise RuntimeError('Fixed Direct input teacher changed')
            self.input_teacher_hashes.append(dict(step=i+1,qtarget_sha256=qhash))
            info['direct_input_qtarget_sha256']=qhash
        if getattr(self,'fixed_spatial_target',False):
            digest=hashlib.sha256(self.target.detach().contiguous().cpu().numpy().tobytes()).hexdigest()
            if self.fixed_target_hashes and digest!=self.fixed_target_hashes[0]['sha256']:
                raise RuntimeError('Fixed Spatial target changed' if occluded else 'Fixed T4 Spatial target changed')
            self.fixed_target_hashes.append(dict(step=i+1,sha256=digest))
            info['fixed_target_sha256']=digest
        if getattr(self,'washout_horizon',0):self.washout_follow(i,t,origin,sigma)
        if getattr(self,'record_hybrik_steps',False) and (window is None or i+1<=window['observation_last_step']):
            options={}
            if window is not None and active:
                from rotation_window import preview_request
                options['rotation_window']=preview_request(i+1,self.hybrik_steps,window['smpl_joint_indices'])
            with self.observation():
                _,step_arrays,step_teacher,step_path=self.target_for(
                    origin,t,sigma,(not occluded and parallel is None) if window is None else active,**options)
            self.hybrik_steps.append(dict(index=i,**{key:step_arrays[key] for key in (
                'q24','q0','qtarget','uv0','uvtarget','root','focal','principal','beta','hybrik_maxvals',
                'joints3d_hybrik','joints3d_teacher')}))
            if getattr(self,'frozen_teacher_mode',None):
                self.hybrik_steps[-1]['rest']=step_arrays['rest']
                if i+1==20:self.freeze_teacher(step_arrays,step_teacher)
        if depth_direct=='B0_readout' and i+1 in self.probe_steps:
            from depth_direct import save_readouts
            with self.observation():
                _,pose,depth=self.evaluate_depth(origin,t)
                save_readouts(self.folder,i+1,pose,depth)
        if robust:
            from t4_geometry import robust_reading
            preview=step_arrays['openpose0'] if step_arrays is not None else None
            info['hybrik_consistency']=robust_reading(preview,*self.robust_visible_points,
                direct_scheduled=bool(active and self.method=='direct_nrdf'),gate=self.robust_direct_gate)
            if preview is not None:self.hybrik_steps[-1]['openpose0']=preview
        skip_direct=robust and info['hybrik_consistency']['direct_skipped']
        frozen_spatial=active and getattr(self,'frozen_teacher_mode',None)=='spatial' and i+1>=20
        if active and parallel is not None:
            from parallel_guidance import advance
            moved,info['parallel_guidance'],arrays=advance(self,origin,t,sigma,i+1,parallel,step_arrays)
            target=self.target
        elif active and hasattr(self,'hidden_teacher'):
            moved,target,info,arrays=self.hidden_teacher_step(origin,t,sigma,i+1)
        elif frozen_spatial:
            target,info['frozen_spatial']=self.frozen_spatial_target(origin,t,sigma,step_arrays,i+1)
            support=self.spatial_support
            try:
                self.spatial_support=None
                moved,spatial=self.spatial_step(origin,t,sigma,target)
            finally:self.spatial_support=support
            info.update(spatial);arrays=dict(step_arrays)
            arrays['qtarget']=self.frozen_teacher[0]['qtarget']
            arrays['uvtarget']=np.asarray(info['frozen_spatial']['uv_teacher'])
        elif active and self.method=='readout_nrdf_3d':
            from readout_3d import step as quaternion_step
            moved,readout_3d,teacher,arrays=quaternion_step(self,origin,t,sigma)
            info.update(readout_3d=readout_3d,teacher=teacher)
        elif active and self.method=='nrdf_only':
            moved,direct,arrays=self.direct_step(origin,t,sigma);info['direct']=direct
            b=(moved-origin).float().flatten()
            info['update_alignment']=dict(spatial_move_norm=0.,nrdf_move_norm=float(b.norm()),displacement_cosine=None,
                interpretation='NRDF-only: no Spatial optimizer step')
        elif active and self.method!='baseline':
            if self.method.startswith('projection_'):
                target,arrays,teacher,path=self.target_for(origin,t,sigma,self.method=='projection_nrdf')
                info['teacher']=teacher
            if moving is not None:
                from hybrik_service import render_pose
                points=step_arrays['openposetarget']
                if not getattr(self,'moving_spatial_projection',False):
                    from t4_geometry import stitch
                    points,_=stitch(self.robust_visible_points[0],points)
                raster=render_pose(points)
                target=torch.from_numpy(raster.transpose(2,0,1)[None]-.5).to(z)
                self.target=target
                arrays=step_arrays
                info['teacher']=step_teacher
                if depth_direct=='ZM1n_moving':
                    from depth_direct import moving_depth_target
                    with self.observation():
                        self.depth_geometry,moving_depth_info=moving_depth_target(self,step_arrays,step_path)
            repeats=getattr(self,'spatial_recurrence',1)
            if repeats>1:
                from self_recurrence import recurrent_spatial_step
                moved,spatial=recurrent_spatial_step(self,origin,t,sigma,target,seed=self.trajectory_seed,repeats=repeats)
            else:
                moved,spatial=self.spatial_step(origin,t,sigma,target)
            info.update(spatial)
            if depth_direct=='ZD1n_joint':
                arrays=self.frozen_teacher[0]
                info['update_alignment']=dict(spatial_move_norm=None,nrdf_move_norm=None,displacement_cosine=None)
            elif self.method=='direct_nrdf' and not skip_direct:
                spatial_value=moved.clone();moved,direct,arrays=self.direct_step(moved,t,sigma);info['direct']=direct
                a=(spatial_value-origin).float().flatten();b=(moved-spatial_value).float().flatten()
                info['update_alignment']=dict(spatial_move_norm=float(a.norm()),nrdf_move_norm=float(b.norm()),
                    displacement_cosine=float(torch.dot(a,b)/(a.norm()*b.norm())) if bool(a.norm()*b.norm()>0) else None,
                    interpretation='Sequential displacement directions, not gradients at the same point')
                if depth_direct=='ZD1n_seq':
                    info.update(direct['rgb_gradient'].get('depth_direct_gradients',{}))
        else:moved=origin
        if occluded and active:
            if self.method=='spatial':
                info['update_alignment']=dict(spatial_move_norm=float((moved-origin).norm()),
                    nrdf_move_norm=0.,displacement_cosine=None)
        if (occluded or robust) and 'direct' in info:
            direct=info['direct'];worker=direct['rgb_gradient']
            if worker['qtarget_sha256']!=self.input_qtarget_sha256 or worker['rotation_indices']!=self.input_rotation_indices:
                raise RuntimeError('Worker used a different Direct input teacher')
            direct.update(qtarget_sha256=worker['qtarget_sha256'],rotation_indices=worker['rotation_indices'])
        # Count uses by guidance separately from log-only probes and teacher inference.
        nrdf_guidance_used = arrays is not None and (moving is not None or self.method in (
            'projection_nrdf','direct_nrdf','nrdf_only','readout_nrdf_3d'))
        if parallel is None and arrays is None and (int(i)+1) in getattr(self,'probe_steps',()):
            # Log-only probe: same HybrIK/NRDF target construction on the pre-update state; the latent is not changed.
            if step_arrays is not None:arrays,probe_teacher=step_arrays,step_teacher
            else:_,arrays,probe_teacher,_=self.target_for(origin,t,sigma,True)
            info['probe_teacher']=probe_teacher;info['probe_only']=True
            self.log_only_target_records+=1
        if occluded and arrays is not None:
            fixed=self.input_teacher[0]
            arrays=dict(step_arrays,qtarget=fixed['qtarget'],uvtarget=fixed['uvtarget'])
        if robust and self.method=='direct_nrdf' and arrays is not None and parallel is None:
            fixed=self.input_teacher[0]
            arrays=dict(step_arrays,qtarget=fixed['qtarget'],uvtarget=fixed['uvtarget'])
        if i+1 in getattr(self,'keypoint_steps',()):
            from depth_direct import save_readouts
            with self.observation():
                eps,readout,depth,heatmaps=self.evaluate_depth(moved,t,keypoint=self.keypoint_head)
                save_readouts(self.folder,i+1,readout,depth,keypoint=heatmaps)
        else:
            with torch.no_grad():eps,readout,_=self.evaluate(moved,t,sigma)
        if self.method=='baseline' and native_eps is not None:
            if getattr(self,'baseline_native_check_steps',None) is not None:
                if i+1 in self.baseline_native_check_steps:
                    delta=(eps.double()-native_eps.double()).abs()
                    max_abs=float(delta.max())
                    scale=max(float(eps.double().abs().max()),float(native_eps.double().abs().max()),1e-12)
                    relative=max_abs/scale
                    failed=not np.isfinite([max_abs,relative]).all() or relative>1e-4
                    self.baseline_native_checks.append(dict(step=i+1,max_abs_diff=max_abs if np.isfinite(max_abs) else None,
                        max_rel_diff=relative if np.isfinite(relative) else None,check_failed=bool(failed)))
                    self.write_baseline_native_checks()
                    if failed:print('WARNING baseline native epsilon mismatch: step=',i+1,'relative=',relative,flush=True)
            else:torch.testing.assert_close(eps,native_eps,rtol=0,atol=0)
        known=~self.common['mask'][:1].bool().expand_as(moved)
        if not torch.equal(moved[known].view(torch.uint8),origin[known].view(torch.uint8)):raise RuntimeError('Guidance changed known latent bytes')
        display=(readout[1].detach().float()+.5).clamp(0,1).permute(1,2,0).cpu().numpy()
        Image.fromarray(np.rint(display*255).astype(np.uint8)).save(self.folder/'spatial_readout'/('step_%03d.png'%i))
        display=(target[0].detach().float()+.5).clamp(0,1).permute(1,2,0).cpu().numpy()
        pose_guidance=getattr(self,'pose_guidance',True)
        if self.method=='nrdf_only' or not pose_guidance:display=np.zeros_like(display)
        target_png=self.folder/'guidance_target'/('step_%03d.png'%i)
        Image.fromarray(np.rint(display*255).astype(np.uint8)).save(target_png)
        if moving is not None and active:
            from common import digest as file_sha256
            entry=dict(step=i+1,source_step=i+1,sha256=file_sha256(target_png))
            if window is not None:
                entry.update(step_teacher['rotation_window'],points_px=points)
            if depth_direct=='ZM1n_moving':entry.update(moving_depth_info)
            moving.append(entry)
            info['moving_spatial_target']=entry
        if arrays is not None:
            self.targets.append(dict(index=i,**{k:v for k,v in arrays.items() if k in ('q0','qtarget','uv0','uvtarget','q24','root','focal','principal','beta','q1','q1_after','q2_after','hybrik_maxvals')}))
        write_json(self.folder/('step_%03d.json'%i),info)
        row=dict(index=i,active=bool(active and self.method!='baseline'),known_update_norm=0.,
            latent_update_norm=float((moved-origin).norm()),spatial_updates=int(active and self.method not in ('baseline','nrdf_only','readout_nrdf_3d')),
            readout_3d_updates=int(info.get('readout_3d',{}).get('accepted',False)),
            direct_updates=int(info.get('direct',{}).get('accepted',False)),
            teacher_steps=info.get('direct',{}).get('teacher',info.get('teacher',{})).get('accepted_teacher_steps',0))
        from monitoring import spatial_monitor
        if pose_guidance:row.update(spatial_monitor(readout,target if hasattr(self,'hidden_teacher') else self.target,self.pixelmask))
        if 'direct' in info:
            dd=info['direct'];row.update(direct_inner_accepted=dd.get('direct_inner_steps_accepted',int(dd['accepted'])))
            row.update(nrdf_raw_before=dd['teacher']['raw_before'],nrdf_raw_after=dd['teacher']['raw_after'],
                direct_gradient_norm=dd['full_latent_gradient_norm'],direct_accepted=dd['accepted'],direct_lr=dd['lr'],
                tracking_before=dd['prior_before'],tracking_after=dd['prior_after'],**info['update_alignment'])
        elif 'teacher' in info:
            row.update(nrdf_raw_before=info['teacher']['raw_before'],nrdf_raw_after=info['teacher']['raw_after'])
        if 'readout_3d' in info:
            row.update({f'readout_3d_{key}':value for key,value in info['readout_3d'].items() if key!='trials'})
        support=getattr(self,'spatial_support',None)
        if 'parallel_guidance' in info:
            diagnostics=info['parallel_guidance']
            row.update({key:value for key,value in diagnostics.items() if key not in ('teacher','rotation_indices')})
            row['teacher_steps']=diagnostics.get('teacher',{}).get('accepted_teacher_steps',0)
        elif active and (support is not None or getattr(self,'t4_study',False)):
            row.update({key:info[key] for key in ('spatial_before','spatial_after','gradient_mask_rms','spatial_actual_update_rms','spatial_step_size')})
        if 'recurrence_passes' in info:
            row.update(spatial_passes=len(info['recurrence_passes']),
                spatial_total_update_rms=info['spatial_total_update_rms'])
        if active and getattr(self,'split_spatial_study',False):
            row.update({k:v for k,v in info.items() if k.startswith(('spatial_visible_','spatial_hidden_'))})
        if active and hasattr(self,'depth_head'):
            row.update({k:v for k,v in info.items() if k.startswith(('pose_','depth_'))})
        if active and occluded:
            row.update(info['update_alignment'])
            row.update({k:v for k,v in info.items() if k.startswith('spatial_hidden_')})
            row['direct_input_qtarget_sha256']=info.get('direct_input_qtarget_sha256')
        if robust:
            row.update(info['hybrik_consistency'])
        self.rows.append(row);write_csv(self.folder/'guidance.csv',self.rows)
        if nrdf_guidance_used:self.nrdf_guidance_steps.append(i+1)
        self.hooks.clear()
        if i in (0,9,19,20,35,49,50,79,99):print('GUIDANCE',self.method,'i=',i,'move=',row['latent_update_norm'],'direct=',row['direct_updates'],flush=True)
        return moved,eps
    def write_baseline_native_checks(self):
        write_json(self.folder/'baseline_native_check.json',dict(steps=sorted(self.baseline_native_check_steps),
            relative_tolerance=1e-4,relative_definition='max(abs(eps-native)) / max(max(abs(eps)), max(abs(native)), 1e-12)',
            checks=self.baseline_native_checks,check_failed=any(r['check_failed'] for r in self.baseline_native_checks),
            max_abs_diff=max((r['max_abs_diff'] for r in self.baseline_native_checks if r['max_abs_diff'] is not None),default=None),
            max_rel_diff=max((r['max_rel_diff'] for r in self.baseline_native_checks if r['max_rel_diff'] is not None),default=None)))
    def finish(self):
        self.close_frozen_openpose()
        if len(self.rows)!=self.expected_steps:raise RuntimeError('Incomplete trajectory observer')
        if self.fixed_target_hashes:
            if len(self.fixed_target_hashes)!=self.expected_steps:raise RuntimeError('Incomplete fixed Spatial target hashes')
            write_json(self.folder/'fixed_target_hashes.json',self.fixed_target_hashes)
        moving=getattr(self,'moving_spatial_target_hashes',None)
        if moving is not None:
            window=getattr(self,'moving_spatial_window',None)
            expected=([0] if window is None else [])+[row['index']+1 for row in self.rows if row['active']]
            if [entry['step'] for entry in moving]!=expected or any(e['step']!=e['source_step'] for e in moving):
                raise RuntimeError('Incomplete moving Spatial target trace')
            write_json(self.folder/'moving_spatial_target_hashes.json',moving)
        input_hashes=getattr(self,'input_teacher_hashes',[])
        if input_hashes:
            if len(input_hashes)!=self.expected_steps:raise RuntimeError('Incomplete Direct input teacher hashes')
            write_json(self.folder/'direct_input_teacher_hashes.json',input_hashes)
        if getattr(self,'record_hybrik_steps',False):
            window=getattr(self,'moving_spatial_window',None)
            expected=self.expected_steps if window is None else window['observation_last_step']
            if [row['index'] for row in self.hybrik_steps]!=list(range(expected)):
                raise RuntimeError('Incomplete per-step HybrIK')
            np.savez_compressed(self.folder/'hybrik_steps.npz',indices=np.array([r['index'] for r in self.hybrik_steps]),
                **{k:np.stack([r[k] for r in self.hybrik_steps]) for k in self.hybrik_steps[0] if k!='index'})
        if getattr(self,'washout_horizon',0):
            if self.washout_pending:raise RuntimeError('Incomplete washout horizon')
            expected={r['index']+1 for r in self.rows if r['active']}
            if {r['s'] for r in self.washout_records}!=expected:raise RuntimeError('Missing washout Direct event')
            curves=[];checks=[]
            for s in sorted({r['s'] for r in self.washout_records}):
                rows={(r['k'],r['branch']):r for r in self.washout_records if r['s']==s}
                pre=rows[(0,'pre')]['L'];post=rows[(0,'post')]['L'];den=pre-post
                checks.append(dict(s=s,L_pre=pre,L_post=post,prior_before=rows[(0,'pre')]['direct_loss'],
                    prior_after=rows[(0,'post')]['direct_loss'],pre_vs_direct_rel=rows[(0,'pre')]['pre_vs_direct_rel'],
                    post_vs_direct_rel=rows[(0,'post')]['post_vs_direct_rel'],
                    check_failed=rows[(0,'pre')]['check_failed'] or rows[(0,'post')]['check_failed']))
                for k in range(int(self.washout_horizon)+1):
                    cf=pre if k==0 else rows[(k,'counterfactual')]['L']
                    guided=post if k==0 else rows[(k,'guided')]['L']
                    curves.append(dict(s=s,k=k,L_pre=pre,L_post=post,L_cf=cf,L_g=guided,
                        retained=(cf-guided)/den if den>0 else None))
            write_json(self.folder/'washout_summary.json',dict(horizon=self.washout_horizon,curves=curves,
                direct_checks=checks,check_failed=any(r['check_failed'] for r in checks),relative_tolerance=1e-2,
                relative_definition='abs(L_probe-L_direct) / max(abs(L_probe), abs(L_direct), 1e-12)'))
        if self.targets:
            keys=[k for k in self.targets[0] if k!='index']
            np.savez_compressed(self.folder/'hybrik_targets.npz',indices=np.array([r['index'] for r in self.targets]),
                **{k:np.stack([r[k] for r in self.targets]) for k in keys})
        parallel=getattr(self,'parallel_direct_target',None)
        parallel_counts={} if parallel is None else dict(joint_updates=sum('direct_target' in row for row in self.rows))
        teacher_calls=(0 if input_hashes else len(self.nrdf_guidance_steps)) if parallel is None else sum(
            row.get('direct_target') in ('current_preview','hidden_r2') for row in self.rows)
        write_json(self.folder/'complete.json',dict(steps=len(self.rows),spatial_updates=sum(r['spatial_updates'] for r in self.rows),
            direct_updates=sum(r['direct_updates'] for r in self.rows),hybrik_target_calls=len(self.targets),
            nrdf_teacher_calls=teacher_calls,nrdf_guidance_steps=self.nrdf_guidance_steps,
            log_only_target_records=self.log_only_target_records,
            readout_3d_updates=sum(r['readout_3d_updates'] for r in self.rows),
            accepted_quaternion_teacher_steps=sum(r['teacher_steps'] for r in self.rows),
            student_loaded=self.method=='readout_nrdf_3d',actual_torch_execution=True,**parallel_counts))
