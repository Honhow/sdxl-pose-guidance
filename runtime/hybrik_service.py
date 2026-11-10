"""Persistent native HybrIK/NRDF in its existing environment; file-mediated RGB VJP."""
from pathlib import Path, PurePosixPath
from contextlib import redirect_stdout,nullcontext
import argparse,json,os,sys,traceback
import numpy as np
from PIL import Image,ImageDraw
from common import PACKAGE,read_json,write_json,digest,freeze_parameters
from worker_progress import start,phase,idle
from plan import TEACHER_STEPS,TEACHER_ETA,VISIBLE_WEIGHT,VISIBLE_SLACK_PX,VISIBLE_SCALE_PX
from geometry import LANDMARKS,PARENTS
from hybrik_native import block_network,make_model,precision

def render_pose(points):
    colours=[(255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),(85,255,0),(0,255,0),(0,255,85),
        (0,255,170),(0,255,255),(0,170,255),(0,85,255),(0,0,255),(85,0,255),(170,0,255),(255,0,255),(255,0,170),(255,0,85)]
    links=[(1,2),(1,5),(2,3),(3,4),(5,6),(6,7),(1,8),(8,9),(9,10),(1,11),(11,12),(12,13),(1,0),(0,14),(14,16),(0,15),(15,17)]
    im=Image.new('RGB',(1024,1024),'black');d=ImageDraw.Draw(im)
    for k,(a,b) in enumerate(links):
        if points[a] is not None and points[b] is not None:d.line([tuple(points[a]),tuple(points[b])],fill=colours[k],width=8)
    for k,p in enumerate(points):
        if p is not None:
            x,y=p;d.ellipse((x-7,y-7,x+7,y+7),fill=colours[k])
    return np.asarray(im.resize((128,128),Image.Resampling.LANCZOS),np.float32)/255

class Service:
    def __init__(self,root):
        import torch
        from native_crop import native_operator
        self.torch=torch;self.root=Path(root);self.ref=read_json(PACKAGE/'reference.json')
        self.asset=read_json(self.root/'discovery.json')['selected']
        block_network();sys.path.insert(0,self.asset['repo']);os.chdir(self.asset['repo'])
        if not torch.cuda.is_available():raise RuntimeError('HybrIK CUDA unavailable')
        free,total=torch.cuda.mem_get_info()
        if free<5*1024**3:raise RuntimeError('Need5GiB free for HybrIK; no process stopped')
        torch.cuda.set_per_process_memory_fraction(min(.98,8*1024**3/total),0)
        self.hashes = {}
        pinned = {}
        for name, expected_hash in self.ref['hybrik_asset_sha256'].items():
            path = PurePosixPath(name.replace(chr(92), '/'))
            parts = path.parts
            if path.is_absolute() or (parts and parts[0].endswith(':')):
                # The archived reference format recorded absolute HybrIK paths.
                roots = [i for i, part in enumerate(parts) if part.casefold() == 'hybrik']
                if not roots:
                    raise ValueError('Expected a path relative to the HybrIK checkout')
                parts = parts[roots[0] + 1:]
            if not parts or '..' in parts:
                raise ValueError('Invalid HybrIK asset path in reference.json')
            relative = PurePosixPath(*parts).as_posix()
            actual = Path(self.asset['repo']) / relative
            if digest(actual) != expected_hash:
                raise RuntimeError(f'HybrIK asset/source changed: {relative}')
            pinned[relative] = expected_hash
            self.hashes[str(actual)] = expected_hash
        expected_assets = {
            'checkpoint': 'pretrained_models/hybrik_hrnet.pth',
            'config': 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml',
        }
        for key, relative in expected_assets.items():
            if digest(self.asset[key]) != pinned[relative]:
                raise RuntimeError(f'Selected HybrIK {key} differs from the validated asset')
        phase('model.load.begin')
        self.precision=precision(torch);self.model,self.transform,loaded=make_model(self.asset,torch)
        from heatmap_shift import install as install_snapshot_shift
        self.heatmap_fix=install_snapshot_shift(self.model)
        phase('model.load.end')
        nrdf=Path(self.asset['nrdf_checkpoint'])
        if digest(nrdf)!=self.ref['nrdf_sha256']:raise RuntimeError('NRDF asset changed')
        self.hashes[str(nrdf)]=digest(nrdf)
        phase('nrdf.load.begin')
        self.nrdf=freeze_parameters(torch.jit.load(str(nrdf),map_location='cuda:0'))
        phase('nrdf.load.end')
        self.mask=np.asarray(Image.open(PACKAGE/'inputs/mask.png').convert('L'))>127
        self.mask_t=torch.from_numpy(self.mask.astype(np.float32)).cuda()[None]
        self.points=read_json(PACKAGE/'inputs/source_openpose.json')['selected_body_keypoints']
        self.original_points=[None if p is None else [p['x']*1024,p['y']*1024] for p in self.points]
        self.bbox=self.ref['fixed_bbox_xyxy']
        rgb=np.asarray(Image.open(PACKAGE/'inputs/available_rgb.png').convert('RGB'),np.float32)/255
        self.crop=native_operator(self.transform,rgb,self.bbox)
        from native_crop import apply
        crop=apply(torch.from_numpy(rgb.transpose(2,0,1)).cuda(),self.crop).detach().cpu().numpy()
        crop_error=float(np.max(np.abs(crop-self.crop['native'])))
        if crop_error>3e-5:raise RuntimeError('Native OpenCV crop parity failed '+str(crop_error))
        native=self.model.smpl
        if not np.array_equal(native.parents.detach().cpu().numpy()[:24],PARENTS):raise RuntimeError('Wrong SMPL tree')
        self.gate=dict(loaded,torch_version=torch.__version__,precision=self.precision,
            native_crop_max_abs=crop_error,asset_hashes=self.hashes,heatmap_snapshot_shift=self.heatmap_fix,
            model_type='HRNetSMPLCam',student_loaded=False,sdxl_loaded=False,network_disabled=True)
        if loaded['model_type']!='HRNetSMPLCam':raise RuntimeError('This derivative adapter is pinned to the tested HRNet camera model')
        write_json(self.root/'hybrik_service_preflight.json',self.gate)

    def infer(self,image,adapter=False):
        from native_crop import apply
        from gradient_adapter import adapted
        torch=self.torch
        inp=apply(image,self.crop)[None]
        bbox=torch.as_tensor(self.crop['adjusted_bbox'],device='cuda',dtype=torch.float32)[None]
        center=torch.as_tensor(self.crop['principal'],device='cuda',dtype=torch.float32)[None]
        phase('hybrik.forward.begin',adapter=bool(adapter))
        with adapted(self.model,adapter) as changes:
            out=self.model(inp,flip_test=True,bboxes=bbox,img_center=center)
        phase('hybrik.forward.returned',adapter=bool(adapter))
        return out,changes

    def geometry(self,out):
        from torch_geometry import mquat,qmat,fk,project
        torch=self.torch
        r=out.pred_theta_mats.reshape(24,3,3);q=mquat(r)
        beta=out.pred_shape.reshape(10)
        smpl=self.model.smpl
        shaped=smpl.v_template+torch.einsum('vck,k->vc',smpl.shapedirs[:,:,:10],beta)
        rest=smpl.J_regressor@shaped
        root=out.cam_root.reshape(3)
        focal=torch.tensor(self.crop['adjusted_bbox'][2:]-self.crop['adjusted_bbox'][:2],device='cuda',dtype=torch.float32)*float(self.model.focal_length)/float(self.model.input_size)
        principal=torch.as_tensor(self.crop['principal'],device='cuda',dtype=torch.float32)
        return dict(q24=q,rest=rest,root=root,focal=focal,principal=principal,beta=beta,
            points=project(fk(rest,qmat(q)),root,focal,principal))

    def target(self,image,need_nrdf):
        from torch_geometry import qmat,fk,project
        from nrdf_math import nrdf_rdfgrad
        torch=self.torch
        with torch.no_grad():
            native,_=self.infer(image,False)
            phase('target.geometry.begin')
            geo={k:v.detach() for k,v in self.geometry(native).items()}
            phase('target.geometry.end')
            # Compare sparse crop against original preprocessing on this same continuous image.
            rgb=image.permute(1,2,0).cpu().numpy()
            phase('target.native_crop.begin')
            original,_,_=self.transform.test_transform((rgb*255).astype(np.float32),list(self.bbox))
            phase('target.native_crop.end')
            from native_crop import apply
            crop_error=float((apply(image,self.crop).cpu()-original).abs().max())
            if crop_error>3e-5:raise RuntimeError('Current-image native crop parity failed')
            rebuilt=fk(geo['rest'],qmat(geo['q24']))
            structured=native.pred_xyz_jts_24_struct.reshape(24,3)*float(self.model.depth_factor)
            structured=structured-structured[:1]
            fk_error=float((rebuilt-structured).abs().max())
            if fk_error>5e-5:raise RuntimeError('Native HybrIK body / FK parity failed')
            raw_xyz=native.pred_xyz_jts_29.reshape(29,3)*float(self.model.depth_factor)
            raw_uv=(native.pred_uvd_jts.reshape(29,3)[:,:2]+.5)*image.new_tensor(self.crop['adjusted_bbox'][2:]-self.crop['adjusted_bbox'][:2])+image.new_tensor(self.crop['adjusted_bbox'][:2])
            camera_error=float((project(raw_xyz,geo['root'],geo['focal'],geo['principal'])-raw_uv).abs().max())
            if camera_error>.05:raise RuntimeError('Native camera/crop parity failed')
        q0=geo['q24'][1:22].clone();q=q0.clone()
        known=[];anchors=[]
        for sj,op in LANDMARKS:
            p=self.original_points[op]
            if p is None:continue
            x,y=np.clip(np.asarray(p,dtype=int),0,1023)
            if not self.mask[y,x]:known.append(sj);anchors.append(p)
        if not known:raise RuntimeError('No visible limb anchors')
        indices=torch.as_tensor(known,device='cuda');anchors=torch.as_tensor(np.asarray(anchors),device='cuda',dtype=torch.float32)
        initial_error=torch.linalg.vector_norm(geo['points'][indices]-anchors,dim=-1)
        tolerance=initial_error+VISIBLE_SLACK_PX
        def objective(value):
            full=torch.cat((geo['q24'][:1],value,geo['q24'][22:]),0)
            pixels=project(fk(geo['rest'],qmat(full)),geo['root'],geo['focal'],geo['principal'])
            error=torch.linalg.vector_norm(pixels[indices]-anchors,dim=-1)
            visible=(torch.relu(error-tolerance)/VISIBLE_SCALE_PX).square().mean()
            phase('target.nrdf_forward.begin',nrdf_requested=bool(need_nrdf))
            raw=self.nrdf(value[None]).mean()
            phase('target.nrdf_forward.returned')
            return raw+VISIBLE_WEIGHT*visible,raw,visible,pixels
        history=[]
        with torch.enable_grad():
            for i in range(TEACHER_STEPS if need_nrdf else 0):
                probe=q.detach().requires_grad_(True);loss,raw,vis,_=objective(probe)
                phase('target.nrdf_backward.begin',iteration=i)
                grad=torch.autograd.grad(loss,probe)[0]
                phase('target.nrdf_backward.returned',iteration=i)
                if not bool(torch.isfinite(grad).all()):raise RuntimeError('Nonfinite NRDF quaternion gradient')
                accepted=False;trials=[]
                for k in range(12):
                    cand=nrdf_rdfgrad(grad[None],probe[None],raw.detach().reshape(1,1,1),TEACHER_ETA/(2**k))[0].detach()
                    with torch.no_grad():after,d_after,v_after,_=objective(cand)
                    ok=bool(after<loss.detach()) and bool(d_after<=raw.detach()+1e-8)
                    trials.append(dict(scale=k,eta=TEACHER_ETA/(2**k),objective=float(after),raw=float(d_after),visible=float(v_after),accepted=ok))
                    if ok:
                        q=cand;accepted=True;break
                history.append(dict(iteration=i,accepted=accepted,scale=k,objective=float(loss.detach()),
                    raw_before=float(raw.detach()),raw_after=float(d_after) if accepted else float(raw.detach()),
                    visible_before=float(vis.detach()),visible_after=float(v_after) if accepted else float(vis.detach()),trials=trials))
                if not accepted:break
        with torch.no_grad():
            _,raw_before,_,uv0=objective(q0);_,raw_after,vis_after,uv=objective(q)
            full=torch.cat((geo['q24'][:1],q,geo['q24'][22:]),0)
            phase('target.native_smpl.begin')
            native_target=self.model.smpl(pose_axis_angle=full.reshape(1,96),betas=geo['beta'][None],global_orient=None,transl=None,return_verts=True)
            phase('target.native_smpl.returned')
            actual=native_target.joints.reshape(24,3);actual=actual-actual[:1]
            target_fk_error=float((actual-fk(geo['rest'],qmat(full))).abs().max())
            if target_fk_error>5e-5:raise RuntimeError('Native SMPL teacher / FK parity failed')
        points=[None if p is None else list(p) for p in self.original_points]
        replaced=[]
        for sj,op in LANDMARKS:
            old=points[op]
            if old is None:continue
            x,y=np.clip(np.asarray(old,dtype=int),0,1023)
            if self.mask[y,x]:points[op]=uv[sj].detach().cpu().tolist();replaced.append(op)
        raster=render_pose(points)
        arrays={k:v.detach().float().cpu().numpy() for k,v in geo.items()}
        arrays.update(q0=q0.cpu().numpy(),qtarget=q.detach().cpu().numpy(),uv0=uv0.cpu().numpy(),uvtarget=uv.cpu().numpy(),
            target_raster=raster,known_smpl_indices=np.asarray(known),known_anchors_px=anchors.cpu().numpy(),tolerance_px=tolerance.cpu().numpy())
        info=dict(teacher_requested=bool(need_nrdf),teacher_iterations=len(history),accepted_teacher_steps=sum(r['accepted'] for r in history),
            raw_before=float(raw_before),raw_after=float(raw_after),visible_after=float(vis_after),history=history,
            replaced_openpose_indices=replaced,native_crop_max_abs=crop_error,
            native_inverse_forward_max_abs_m=fk_error,native_target_fk_max_abs_m=target_fk_error,
            native_camera_max_abs_px=camera_error,
            target_fixed_for_candidates=True,student_loaded=False,full_source_rgb_used=False)
        return arrays,info

    def tracking(self,image,target,backward=False,adapter=True,fd=False,visible_anchor_errors=False):
        from torch_geometry import mquat,track
        torch=self.torch
        fixed=torch.from_numpy(target['qtarget']).cuda()
        original=image.detach()
        mutation=getattr(torch.autograd.graph,'allow_mutation_on_saved_tensors',None)
        if backward and mutation is None:raise RuntimeError('Existing HybrIK Torch lacks mutation-safe backward support')
        with (mutation() if backward else nullcontext()):
            probe=original.clone().requires_grad_(backward)
            with torch.set_grad_enabled(backward):
                out,changes=self.infer(probe,adapter);q=mquat(out.pred_theta_mats.reshape(24,3,3))[1:22]
                loss=track(q,fixed)
                phase('tracking.backward.begin',backward=bool(backward))
                grad=torch.autograd.grad(loss,probe)[0] if backward else None
                phase('tracking.backward.returned',backward=bool(backward))
        arrays=dict(q=q.detach().cpu().numpy())
        info=dict(loss=float(loss.detach()),adapter=adapter,adapter_sites=changes)
        if visible_anchor_errors:
            with torch.no_grad():
                points = self.geometry(out)['points']
                indices = torch.as_tensor(target['known_smpl_indices'], device=points.device)
                anchors = torch.as_tensor(target['known_anchors_px'], device=points.device)
                errors = torch.linalg.vector_norm(points[indices] - anchors, dim=-1)
                info['visible_anchor_errors_px'] = errors.cpu().tolist()
        if backward:
            if not bool(torch.isfinite(grad).all()):raise RuntimeError('Nonfinite actual HybrIK RGB gradient')
            arrays['rgb_gradient']=grad.detach().cpu().numpy()
            info['rgb_gradient_norm']=float(grad.norm())
        if fd:
            with torch.no_grad():native,_=self.infer(original,False)
            parity=float((native.pred_theta_mats-out.pred_theta_mats.detach()).abs().max())
            if parity>3e-6:raise RuntimeError('Native / gradient-adapter forward parity failed: max_abs='+str(parity))
            info['native_adapter_rotation_max_abs']=parity
            if info['rgb_gradient_norm']>0:
                direction=grad*self.mask_t*((original>.01)&(original<.99))
                maximum=direction.abs().max()
                if not bool(maximum>0):raise RuntimeError('No finite interior RGB gradient direction')
                direction=direction/maximum;expected=float((grad*direction).sum())
                def evaluate_difference(epsilon):
                    values=[]
                    for sign in (-1,1):
                        with torch.no_grad():o,_=self.infer(original+sign*epsilon*direction,False);values.append(float(track(mquat(o.pred_theta_mats.reshape(24,3,3))[1:22],fixed)))
                    numeric=(values[1]-values[0])/(2*epsilon)
                    rel=abs(numeric-expected)/max(abs(numeric),abs(expected),1e-10)
                    return dict(epsilon=epsilon,autograd=expected,central_difference=numeric,relative_error=rel,
                        passed=rel<.12 and numeric*expected>0)
                records=[evaluate_difference(epsilon) for epsilon in (1e-2,3e-3,1e-3)]
                from fd_refinement import refine as refine_rgb_finite_differences
                protocol=refine_rgb_finite_differences(records,evaluate_difference)
                info['rgb_finite_differences']=protocol['records']
                info['rgb_fd_protocol']={k:v for k,v in protocol.items() if k!='records'}
                info['rgb_fd_direction']='Gradient direction normalized to max absolute1; only mask/interior pixels; steps are RGB value units'
                info['rgb_fd_passed']=protocol['passed']
            else:info['rgb_fd_passed']=True;info['zero_target_gradient']=True
        return arrays,info

    def request(self,request):
        phase('request.begin',operation=request.get('operation'),nrdf=request.get('nrdf',False),backward=request.get('backward',False),folder=request.get('folder'))
        torch=self.torch;folder=Path(request['folder']);folder.mkdir(parents=True,exist_ok=True)
        if not folder.resolve().is_relative_to(self.root.resolve()):raise RuntimeError('IPC folder escaped result root')
        image=np.load(folder/'rgb.npy',allow_pickle=False)
        if image.shape!=(3,1024,1024) or image.dtype!=np.float32 or not np.isfinite(image).all():raise RuntimeError('Invalid continuous RGB')
        image=torch.from_numpy(image.copy()).cuda()
        if request['operation']=='target':arrays,info=self.target(image,request.get('nrdf',False))
        elif request['operation']=='visual':
            from visual_readout import execute as visual_readout
            arrays,info=visual_readout(self,image)
        elif request['operation']=='track':
            with np.load(request['target'],allow_pickle=False) as z:target={k:z[k].copy() for k in z.files}
            arrays,info=self.tracking(image,target,request.get('backward',False),request.get('adapter',True),request.get('fd',False),request.get('visible_anchor_errors',False))
        else:raise ValueError('Unknown worker operation')
        phase('response.write.begin')
        np.savez_compressed(folder/'response.npz',**arrays)
        write_json(folder/'response.json',info)
        if any(p.requires_grad or p.grad is not None for module in (self.model,self.nrdf) for p in module.parameters()):
            raise RuntimeError('An existing model parameter was unfrozen or received a gradient')
        phase('request.end')
        return info

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);a=p.parse_args()
    root=Path(a.root).resolve();protocol=sys.stdout
    with (root/'hybrik_service.log').open('a',encoding='utf-8',buffering=1) as log,redirect_stdout(log):
        start(root)
        try:
            service=Service(root)
        except Exception as exc:
            write_json(root/'hybrik_startup_failure.json',dict(error=type(exc).__name__+': '+str(exc),traceback=traceback.format_exc()))
            raise
        idle()
        protocol.write('@@READY@@\n');protocol.flush()
        for line in sys.stdin:
            try:
                req=json.loads(line)
                if req.get('operation')=='stop':break
                info=service.request(req);answer=dict(ok=True,folder=req['folder'])
            except Exception as e:
                answer=dict(ok=False,error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
                if 'folder' in locals().get('req',{}):write_json(Path(req['folder'])/'worker_failure.json',answer)
            idle()
            protocol.write('@@RESULT@@'+json.dumps(answer)+'\n');protocol.flush()
        if any(digest(path)!=h for path,h in service.hashes.items()):raise RuntimeError('Existing asset changed')
if __name__=='__main__':main()
