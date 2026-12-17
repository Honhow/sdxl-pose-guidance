"""Persistent native HybrIK/NRDF in its existing environment; file-mediated RGB VJP."""
from pathlib import Path, PurePosixPath
from contextlib import redirect_stdout,nullcontext
import argparse,hashlib,json,os,sys,traceback
import numpy as np
from PIL import Image,ImageDraw
from common import PACKAGE,read_json,write_json,digest,freeze_parameters
from worker_progress import start,phase,idle
from plan import TEACHER_STEPS,TEACHER_ETA,VISIBLE_WEIGHT,VISIBLE_SLACK_PX,VISIBLE_SCALE_PX
from geometry import LANDMARKS,PARENTS
from hybrik_native import block_network,make_model,precision

JOINT_NAMES=('pelvis','left_hip','right_hip','spine1','left_knee','right_knee','spine2','left_ankle','right_ankle',
    'spine3','left_foot','right_foot','neck','left_collar','right_collar','head','left_shoulder','right_shoulder',
    'left_elbow','right_elbow','left_wrist','right_wrist','left_thumb','right_thumb')
JOINTS3D_COORDINATES=dict(units='metres',axes='camera: +x right, +y down, +z forward',
    root_included=True,origin='SMPL pelvis centered, then add saved HybrIK cam_root',
    projection='uv = joints3d[:,:2] / joints3d[:,2:] * focal + principal; 1024x1024 pixels',
    quaternions='wxyz; teacher replaces joints 1:22, retaining root orientation and joints 22:24')

def smpl_joints3d(smpl,q24,qtarget,beta,root):
    """Native HybrIK SMPL, on the caller's device; same function for live logs and CPU export."""
    import torch
    q=torch.as_tensor(q24,device=smpl.v_template.device,dtype=smpl.v_template.dtype).reshape(24,4)
    target=torch.as_tensor(qtarget,device=q.device,dtype=q.dtype).reshape(21,4)
    beta=torch.as_tensor(beta,device=q.device,dtype=q.dtype).reshape(1,10)
    root=torch.as_tensor(root,device=q.device,dtype=q.dtype).reshape(1,3)
    full=torch.cat((q[:1],target,q[22:]),0)
    result=[]
    with torch.no_grad():
        for pose in (q,full):
            native=smpl(pose_axis_angle=pose.reshape(1,96),betas=beta,global_orient=None,transl=None,return_verts=True)
            joints=native.joints.reshape(24,3)
            result.append((joints-joints[:1]+root).detach().cpu().numpy())
    return dict(joints3d_hybrik=result[0],joints3d_teacher=result[1])

def render_pose(points, occlusion=None):
    colours=[(255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),(85,255,0),(0,255,0),(0,255,85),
        (0,255,170),(0,255,255),(0,170,255),(0,85,255),(0,0,255),(85,0,255),(170,0,255),(255,0,255),(255,0,170),(255,0,85)]
    links=[(1,2),(1,5),(2,3),(3,4),(5,6),(6,7),(1,8),(8,9),(9,10),(1,11),(11,12),(12,13),(1,0),(0,14),(14,16),(0,15),(15,17)]
    im=Image.new('RGB',(1024,1024),'black');d=ImageDraw.Draw(im)
    for k,(a,b) in enumerate(links):
        if points[a] is not None and points[b] is not None:
            endpoints=[tuple(points[a]),tuple(points[b])]
            if occlusion is not None:
                segment=Image.new('1',im.size);ImageDraw.Draw(segment).line(endpoints,fill=1,width=8)
                if np.any(np.asarray(segment)&occlusion):continue
            d.line(endpoints,fill=colours[k],width=8)
    for k,p in enumerate(points):
        if p is not None:
            x,y=p;d.ellipse((x-7,y-7,x+7,y+7),fill=colours[k])
    if occlusion is not None:
        pixels=np.array(im);pixels[occlusion]=0;im=Image.fromarray(pixels)
    return np.asarray(im.resize((128,128),Image.Resampling.LANCZOS),np.float32)/255

class Service:
    def __init__(self,root):
        import torch
        self.torch=torch;self.root=Path(root);self.ref=read_json(PACKAGE/'reference.json')
        self.asset=read_json(self.root/'discovery.json')['selected']
        block_network();sys.path.insert(0,self.asset['repo']);os.chdir(self.asset['repo'])
        if not torch.cuda.is_available():raise RuntimeError('HybrIK CUDA unavailable')
        free,total=torch.cuda.mem_get_info()
        from select_gpu import memory_config
        memory=memory_config()
        if free<memory['hybrik_start']*1024**3:
            raise RuntimeError(f"RESOURCE_RETRY_CUDA_OOM: Need{memory['hybrik_start']:g}GiB free for HybrIK; no process stopped")
        torch.cuda.set_per_process_memory_fraction(min(.98,memory['hybrik_limit']*1024**3/total),0)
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
        crop_error=self.load_case_context()
        self.gate=dict(loaded,torch_version=torch.__version__,precision=self.precision,
            native_crop_max_abs=crop_error,asset_hashes=self.hashes,heatmap_snapshot_shift=self.heatmap_fix,
            model_type='HRNetSMPLCam',student_loaded=False,sdxl_loaded=False,network_disabled=True)
        if loaded['model_type']!='HRNetSMPLCam':raise RuntimeError('This derivative adapter is pinned to the tested HRNet camera model')
        write_json(self.root/'hybrik_service_preflight.json',self.gate)

    def load_case_context(self):
        """Rebuild the case state using the same path as a fresh service."""
        from native_crop import native_operator,apply
        torch=self.torch
        self.__dict__.pop('robust_crops',None)
        self.mask=np.asarray(Image.open(PACKAGE/'inputs/mask.png').convert('L'))>127
        self.mask_t=torch.from_numpy(self.mask.astype(np.float32)).cuda()[None]
        visible_path=PACKAGE/'inputs/visible_pose.json'
        self.visible_input_only=visible_path.is_file()
        if 'preview_bbox' in self.ref:
            self.points,self.bbox=[None]*18,self.ref['preview_bbox']
        elif self.visible_input_only:
            visible=read_json(visible_path)
            self.points,self.bbox=visible['points'],visible['bbox']
        else:
            self.points=read_json(PACKAGE/'inputs/source_openpose.json')['selected_body_keypoints']
            self.bbox=self.ref['fixed_bbox_xyxy']
        self.original_points=[None if p is None else [p['x']*1024,p['y']*1024] for p in self.points]
        rgb=np.asarray(Image.open(PACKAGE/'inputs/available_rgb.png').convert('RGB'),np.float32)/255
        self.crop=native_operator(self.transform,rgb,self.bbox)
        crop=apply(torch.from_numpy(rgb.transpose(2,0,1)).cuda(),self.crop).detach().cpu().numpy()
        crop_error=float(np.max(np.abs(crop-self.crop['native'])))
        if crop_error>3e-5:raise RuntimeError('Native OpenCV crop parity failed '+str(crop_error))
        native=self.model.smpl
        if not np.array_equal(native.parents.detach().cpu().numpy()[:24],PARENTS):raise RuntimeError('Wrong SMPL tree')
        self.fixed_shape=None
        if self.asset.get('fixed_visible_shape',False):
            if not self.visible_input_only or np.any(rgb[self.mask]):
                raise ValueError('Fixed shape requires a black-masked input with visible-only anchors')
            with torch.no_grad():
                estimate,_=self.infer(torch.from_numpy(rgb.transpose(2,0,1)).cuda())
                beta=estimate.pred_shape.reshape(10).detach()
                rest=self.rest_joints(beta)
                lengths=self.bone_lengths(rest)
                if not bool(torch.isfinite(beta).all() and torch.isfinite(lengths).all() and (lengths>0).all()):
                    raise RuntimeError('Invalid body shape from the masked input')
                self.fixed_shape=(beta,rest,lengths)
            pairs={'upper_arm':(18,19),'forearm':(20,21),'thigh':(4,5),'shin':(7,8)}
            write_json(self.root/'fixed_visible_shape.json',dict(input_sha256=digest(PACKAGE/'inputs/available_rgb.png'),
                beta=beta.cpu().tolist(),bone_length_by_child=lengths.cpu().tolist(),
                left_right_lengths={name:[float(lengths[index-1]) for index in ids] for name,ids in pairs.items()}))
        return crop_error

    def infer(self,image,adapter=False,crop=None):
        from native_crop import apply
        from gradient_adapter import adapted
        torch=self.torch
        crop=self.crop if crop is None else crop
        inp=apply(image,crop)[None]
        bbox=torch.as_tensor(crop['adjusted_bbox'],device='cuda',dtype=torch.float32)[None]
        center=torch.as_tensor(crop['principal'],device='cuda',dtype=torch.float32)[None]
        phase('hybrik.forward.begin',adapter=bool(adapter))
        with adapted(self.model,adapter) as changes:
            out=self.model(inp,flip_test=True,bboxes=bbox,img_center=center)
        phase('hybrik.forward.returned',adapter=bool(adapter))
        return out,changes

    def rest_joints(self,beta):
        smpl=self.model.smpl
        shaped=smpl.v_template+self.torch.einsum('vck,k->vc',smpl.shapedirs[:,:,:10],beta)
        return smpl.J_regressor@shaped

    def bone_lengths(self,rest):
        parents=self.torch.as_tensor(PARENTS[1:],device=rest.device)
        return self.torch.linalg.vector_norm(rest[1:]-rest[parents],dim=-1)

    def geometry(self,out,crop=None):
        from torch_geometry import mquat,qmat,fk,project
        torch=self.torch
        r=out.pred_theta_mats.reshape(24,3,3);q=mquat(r)
        beta=out.pred_shape.reshape(10)
        rest=self.rest_joints(beta)
        root=out.cam_root.reshape(3)
        crop=self.crop if crop is None else crop
        focal=torch.tensor(crop['adjusted_bbox'][2:]-crop['adjusted_bbox'][:2],device='cuda',dtype=torch.float32)*float(self.model.focal_length)/float(self.model.input_size)
        principal=torch.as_tensor(crop['principal'],device='cuda',dtype=torch.float32)
        return dict(q24=q,rest=rest,root=root,focal=focal,principal=principal,beta=beta,
            points=project(fk(rest,qmat(q)),root,focal,principal))

    def read_geometry(self,image,fixed_shape,crop=None,bbox=None):
        from torch_geometry import qmat,fk,project
        torch=self.torch
        crop=self.crop if crop is None else crop
        bbox=self.bbox if bbox is None else bbox
        with torch.no_grad():
            native,_=self.infer(image,False,crop)
            phase('target.geometry.begin')
            geo={k:v.detach() for k,v in self.geometry(native,crop).items()}
            phase('target.geometry.end')
            # Compare sparse crop against original preprocessing on this same continuous image.
            rgb=image.permute(1,2,0).cpu().numpy()
            phase('target.native_crop.begin')
            original,_,_=self.transform.test_transform((rgb*255).astype(np.float32),list(bbox))
            phase('target.native_crop.end')
            from native_crop import apply
            crop_error=float((apply(image,crop).cpu()-original).abs().max())
            if crop_error>3e-5:raise RuntimeError('Current-image native crop parity failed')
            rebuilt=fk(geo['rest'],qmat(geo['q24']))
            structured=native.pred_xyz_jts_24_struct.reshape(24,3)*float(self.model.depth_factor)
            structured=structured-structured[:1]
            fk_error=float((rebuilt-structured).abs().max())
            if fk_error>5e-5:raise RuntimeError('Native HybrIK body / FK parity failed')
            raw_xyz=native.pred_xyz_jts_29.reshape(29,3)*float(self.model.depth_factor)
            raw_uv=(native.pred_uvd_jts.reshape(29,3)[:,:2]+.5)*image.new_tensor(crop['adjusted_bbox'][2:]-crop['adjusted_bbox'][:2])+image.new_tensor(crop['adjusted_bbox'][:2])
            camera_error=float((project(raw_xyz,geo['root'],geo['focal'],geo['principal'])-raw_uv).abs().max())
            if camera_error>.05:raise RuntimeError('Native camera/crop parity failed')
            shape_delta=None
            if fixed_shape is not None:
                beta,rest,lengths=fixed_shape
                shape_delta=float((self.bone_lengths(geo['rest'])-lengths).abs().max())
                geo.update(beta=beta,rest=rest,
                           points=project(fk(rest,qmat(geo['q24'])),geo['root'],geo['focal'],geo['principal']))
        maxvals=getattr(native,'maxvals',None)
        diagnostics=dict(native_crop_max_abs=crop_error,native_inverse_forward_max_abs_m=fk_error,
            native_camera_max_abs_px=camera_error,fixed_visible_shape=fixed_shape is not None,
            max_bone_length_difference_from_preview=shape_delta)
        return geo,maxvals,diagnostics

    def openpose_points(self,geo,uv,body=None):
        from t4_geometry import openpose18,FACE_VERTICES
        from torch_geometry import project
        if body is None:
            body=self.model.smpl(pose_axis_angle=geo['q24'].reshape(1,96),betas=geo['beta'][None],
                global_orient=None,transl=None,return_verts=True)
        vertices=body.vertices.reshape(-1,3)[list(FACE_VERTICES)]-body.joints.reshape(24,3)[:1]
        return openpose18(uv.cpu().numpy(),project(vertices,geo['root'],geo['focal'],geo['principal']).cpu().numpy())

    def robust_target(self,image,need_nrdf):
        from native_crop import native_operator
        from t4_geometry import (ROBUST_TRANSFORMS, image_affine,
            transform_image, restore_points, restore_camera_pose, read_consensus, robust_teacher_recipes)
        from torch_geometry import qmat,mquat,fk,project
        torch=self.torch
        rgb=image.permute(1,2,0).cpu().numpy();h,w=rgb.shape[:2]
        self.robust_crops=getattr(self,'robust_crops',{(0,False):self.crop})
        readings=[];geometries=[];records=[]
        with torch.no_grad():
            for turns,flip in ROBUST_TRANSFORMS:
                axes,offset=image_affine(w,h,turns,flip)
                transformed,bbox=transform_image(rgb,self.bbox,turns,flip)
                key=(turns,flip)
                if key not in self.robust_crops:
                    self.robust_crops[key]=native_operator(self.transform,transformed,bbox)
                view=torch.from_numpy(transformed.transpose(2,0,1)).to(image)
                geo,_,diagnostics=self.read_geometry(view,None,self.robust_crops[key],bbox)
                points=self.openpose_points(geo,geo['points'])
                readings.append(restore_points(points,axes,offset,flip))
                geometries.append(geo)
                records.append(dict(rotation_ccw_deg=90*turns,flip_horizontal=flip,bbox=bbox,**diagnostics))
            consensus,visible,deviations,selected=read_consensus(readings,self.mask,require_visible=need_nrdf)
            for record,deviation,reading in zip(records,deviations,readings):
                record['visible_median_px']=deviation
                record['visible_joint_errors_px']=[
                    float(np.linalg.norm(point-anchor)) if anchor is not None else None
                    for point,anchor in zip(reading,visible)]
            info=dict(transforms=records,selected_index=selected,visible_points_px=visible)
            arrays=dict(consensus_openpose=consensus,transformed_openpose=np.stack(readings))
            if not need_nrdf:
                return arrays,info
            if selected!=0:
                geo=geometries[selected]
                turns,flip=ROBUST_TRANSFORMS[selected]
                axes,offset=image_affine(w,h,turns,flip)
                rotations,root,focal,principal=restore_camera_pose(qmat(geo['q24']).cpu().numpy(),
                    geo['root'].cpu().numpy(),geo['focal'].cpu().numpy(),geo['principal'].cpu().numpy(),axes,offset,flip)
                geo.update(q24=mquat(image.new_tensor(rotations)),root=image.new_tensor(root),
                    focal=image.new_tensor(focal),principal=image.new_tensor(principal))
                geo['points']=project(fk(geo['rest'],qmat(geo['q24'])),geo['root'],geo['focal'],geo['principal'])
        info['teachers']={}
        recipes=robust_teacher_recipes(readings,visible,selected,self.mask)
        for source,(index,anchors,fixed) in recipes.items():
            teacher,teacher_info=self.fit_target(geometries[index],None,records[index],True,False,True,True,
                anchor_points=anchors,fixed_visible_tolerance=fixed)
            arrays.update({f'{source}/{key}':value for key,value in teacher.items()})
            info['teachers'][source]=dict(teacher_info,initial_read_index=index,visible_points_px=anchors,
                visible_tolerance_rule='fixed' if fixed else 'initial_error_plus_slack')
        return arrays,info

    def target(self,image,need_nrdf,use_fixed_shape=True,include_joints3d=False,include_t4_points=False,render_target=True,
               rotation_window=None,free_rotations=None,stitch_from=None):
        geo,maxvals,diagnostics=self.read_geometry(image,self.fixed_shape if use_fixed_shape else None)
        if rotation_window is not None:
            if not self.visible_input_only or not need_nrdf or render_target or free_rotations is not None or stitch_from is not None:
                raise ValueError('Preview-window projection requires visible anchors and a geometry-only response')
            return self.fit_preview_window(geo,maxvals,diagnostics,rotation_window,include_joints3d)
        return self.fit_target(geo,maxvals,diagnostics,need_nrdf,include_joints3d,include_t4_points,render_target,
                               free_rotations=free_rotations,stitch_from=stitch_from)

    def fit_preview_window(self,geo,maxvals,diagnostics,window,include_joints3d):
        from rotation_window import medoid
        from torch_geometry import fk,project,qmat

        latest=geo['q24'][1:22].detach().cpu().tolist()
        steps=window['steps']
        q0,selected=medoid(steps,[*window['previous_q0'],latest],window['smpl_joint_indices'])
        q24=geo['q24'].clone()
        q24[1:22]=q24.new_tensor(q0)
        start=project(fk(geo['rest'],qmat(q24)),geo['root'],geo['focal'],geo['principal'])
        raw,_=self.fit_target(geo,maxvals,diagnostics,False,include_joints3d,True,False)
        fitted,info=self.fit_target(dict(geo,q24=q24,points=start),maxvals,diagnostics,True,include_joints3d,True,False)
        # Keep the newest reading raw and the teacher in that preview's camera.
        for key in ('qtarget','uvtarget','openposetarget','joints3d_teacher'):
            if key in fitted:raw[key]=fitted[key]
        info['rotation_window']=dict(source_steps=steps,medoid_steps_by_smpl_joint=selected,
            projection_input_q0_sha256=hashlib.sha256(fitted['q0'].tobytes()).hexdigest())
        return raw,info

    def project_archived_pose(self, path, image):
        from torch_geometry import fk, project, qmat

        if not self.visible_input_only or bool((image[:, self.mask_t[0].bool()] != 0).any()):
            raise ValueError('Archived projection requires a black-masked input and visible-only anchors')
        shapes = dict(q24=(24, 4), rest=(24, 3), root=(3,), focal=(2,), principal=(2,), beta=(10,))
        with np.load(path, allow_pickle=False) as saved:
            if any(saved[key].shape != shape or not np.isfinite(saved[key]).all() for key, shape in shapes.items()):
                raise ValueError('Invalid archived HybrIK geometry')
            geo = {key: image.new_tensor(saved[key]) for key in shapes}
        geo['points'] = project(fk(geo['rest'], qmat(geo['q24'])), geo['root'], geo['focal'], geo['principal'])
        return self.fit_target(geo, None, {}, True, False, True, False)

    def fit_target(self,geo,maxvals,diagnostics,need_nrdf,include_joints3d,include_t4_points,render_target,
                   *,anchor_points=None,fixed_visible_tolerance=False,free_rotations=None,stitch_from=None,norm_mode='joint'):
        from torch_geometry import qmat,fk,project
        from nrdf_math import nrdf_rdfgrad
        torch=self.torch
        free=None
        if free_rotations is not None:
            if (any(type(j) is not int or not 0<=j<21 for j in free_rotations)
                    or len(set(free_rotations))!=len(free_rotations)):
                raise ValueError('free_rotations must contain unique zero-based NRDF row indices')
            free=torch.as_tensor(free_rotations,device=geo['q24'].device,dtype=torch.long)
        if stitch_from is not None:
            if free is None:raise ValueError('Stitching requires explicit free rotations')
            raw_geo=geo
            geo={key:torch.as_tensor(stitch_from[key],device=value.device,dtype=value.dtype)
                 for key,value in raw_geo.items() if key!='points'}
            if any(value.shape!=raw_geo[key].shape or not bool(torch.isfinite(value).all())
                   for key,value in geo.items()):
                raise ValueError('Invalid step-zero HybrIK geometry')
            geo['q24']=geo['q24'].clone()
            geo['q24'][free+1]=raw_geo['q24'][free+1]
            geo['points']=project(fk(geo['rest'],qmat(geo['q24'])),geo['root'],geo['focal'],geo['principal'])
        q0=geo['q24'][1:22].clone();q=q0.clone()
        known=[];anchors=[]
        points=self.original_points if anchor_points is None else anchor_points
        for sj,op in LANDMARKS:
            p=points[op]
            if p is None:continue
            x,y=np.clip(np.asarray(p,dtype=int),0,1023)
            if not self.mask[y,x]:known.append(sj);anchors.append(p)
        if anchor_points is not None and not known:raise ValueError('No visible SMPL joints in teacher anchors')
        if not known and not self.visible_input_only:raise RuntimeError('No visible limb anchors')
        indices=torch.as_tensor(known,device=q0.device,dtype=torch.long)
        anchors=torch.as_tensor(np.asarray(anchors).reshape(-1,2),device=q0.device,dtype=torch.float32)
        initial_error=torch.linalg.vector_norm(geo['points'][indices]-anchors,dim=-1)
        tolerance=(torch.full_like(initial_error,VISIBLE_SLACK_PX) if fixed_visible_tolerance
            else initial_error+VISIBLE_SLACK_PX)
        def objective(value):
            full=torch.cat((geo['q24'][:1],value,geo['q24'][22:]),0)
            pixels=project(fk(geo['rest'],qmat(full)),geo['root'],geo['focal'],geo['principal'])
            error=torch.linalg.vector_norm(pixels[indices]-anchors,dim=-1)
            visible=(torch.relu(error-tolerance)/VISIBLE_SCALE_PX).square().sum()/max(len(known),1)
            phase('target.nrdf_forward.begin',nrdf_requested=bool(need_nrdf))
            raw=self.nrdf(value[None]).mean()
            phase('target.nrdf_forward.returned')
            return raw+VISIBLE_WEIGHT*visible,raw,visible,pixels
        history=[]
        with torch.enable_grad():
            for i in range(TEACHER_STEPS if need_nrdf and (free is None or free.numel()) else 0):
                probe=q.detach().requires_grad_(True);loss,raw,vis,_=objective(probe)
                phase('target.nrdf_backward.begin',iteration=i)
                grad=torch.autograd.grad(loss,probe)[0]
                phase('target.nrdf_backward.returned',iteration=i)
                if not bool(torch.isfinite(grad).all()):raise RuntimeError('Nonfinite NRDF quaternion gradient')
                accepted=False;trials=[]
                for k in range(12):
                    dist=raw.detach().reshape(1,1,1);eta=TEACHER_ETA/(2**k)
                    if free is None:
                        cand=nrdf_rdfgrad(grad[None],probe[None],dist,eta,norm_mode=norm_mode)[0].detach()
                    else:
                        cand=q0.clone()
                        cand[free]=nrdf_rdfgrad(grad[None,free],probe[None,free],dist,eta,norm_mode=norm_mode)[0].detach()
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
            if self.visible_input_only:
                points[op]=uv[sj].detach().cpu().tolist();replaced.append(op)
                continue
            old=points[op]
            if old is None:continue
            x,y=np.clip(np.asarray(old,dtype=int),0,1023)
            if self.mask[y,x]:points[op]=uv[sj].detach().cpu().tolist();replaced.append(op)
        raster={'target_raster':render_pose(points)} if render_target else {}
        arrays={k:v.detach().float().cpu().numpy() for k,v in geo.items()}
        arrays.update(q0=q0.cpu().numpy(),qtarget=q.detach().cpu().numpy(),uv0=uv0.cpu().numpy(),uvtarget=uv.cpu().numpy(),
            **raster,known_smpl_indices=np.asarray(known,dtype=np.int64),known_anchors_px=anchors.cpu().numpy(),tolerance_px=tolerance.cpu().numpy())
        if anchor_points is not None:
            arrays['initial_anchor_error_px']=initial_error.cpu().numpy()
        if stitch_from is not None:
            arrays.update(preview_q24=raw_geo['q24'].cpu().numpy(),preview_uv0=raw_geo['points'].cpu().numpy())
        if include_t4_points:
            with torch.no_grad():
                arrays.update(openpose0=self.openpose_points(geo,uv0),
                              openposetarget=self.openpose_points(geo,uv,native_target))
        if maxvals is not None:arrays['hybrik_maxvals']=maxvals.detach().float().reshape(-1).cpu().numpy()
        if include_joints3d:
            arrays.update(smpl_joints3d(self.model.smpl,geo['q24'],q,geo['beta'],geo['root']))
            if maxvals is None:arrays['hybrik_maxvals']=np.full(29,np.nan,dtype=np.float32)
        info=dict(teacher_requested=bool(need_nrdf),teacher_iterations=len(history),accepted_teacher_steps=sum(r['accepted'] for r in history),
            raw_before=float(raw_before),raw_after=float(raw_after),visible_after=float(vis_after),history=history,
            replaced_openpose_indices=replaced,native_target_fk_max_abs_m=target_fk_error,
            target_fixed_for_candidates=True,student_loaded=False,full_source_rgb_used=False,
            source_skeleton_used=not self.visible_input_only,visible_anchor_count=len(known),**diagnostics)
        return arrays,info

    def tracking(self,image,target,backward=False,adapter=True,fd=False,visible_anchor_errors=False,
                 rotation_indices=None,qtarget_sha256=None,prior_weight=None):
        from torch_geometry import direct_prior_pose,mquat,track
        torch=self.torch
        fixed=torch.from_numpy(target['qtarget']).cuda()
        if rotation_indices is not None:
            actual_hash=hashlib.sha256(target['qtarget'].tobytes()).hexdigest()
            if actual_hash!=qtarget_sha256:
                raise ValueError('Direct input teacher qtarget differs from the prepared array')
            fixed=fixed[rotation_indices]
        def tracking_loss(q):
            return track(q if rotation_indices is None else q[rotation_indices],fixed)
        original=image.detach()
        mutation=getattr(torch.autograd.graph,'allow_mutation_on_saved_tensors',None)
        if backward and mutation is None:raise RuntimeError('Existing HybrIK Torch lacks mutation-safe backward support')
        def evaluate(context, allow_snapshot_retry=False):
            with context, torch.set_grad_enabled(backward):
                probe = original.clone().requires_grad_(backward)
                out, changes = self.infer(probe, adapter)
                q = mquat(out.pred_theta_mats.reshape(24, 3, 3))[1:22]
                loss = tracking_loss(q)
                distance = prior_grad = None
                if prior_weight is not None:
                    if backward:
                        self.direct_visible_q = q.detach().clone()
                    pose = direct_prior_pose(q, self.direct_visible_q, rotation_indices)
                    distance = self.nrdf(pose).mean()
                phase('tracking.backward.begin', backward=bool(backward))
                try:
                    grad = torch.autograd.grad(loss, probe, retain_graph=distance is not None)[0] if backward else None
                    if backward and distance is not None:
                        prior_grad = torch.autograd.grad(distance, probe)[0]
                except RuntimeError as exc:
                    # The mutation context can return a wrong-shaped saved view.
                    if allow_snapshot_retry and 'must match the size of tensor b' in str(exc):
                        return None
                    raise
                phase('tracking.backward.returned', backward=bool(backward))
                return out, changes, q, loss, grad, distance, prior_grad

        result = evaluate(mutation() if backward else nullcontext(), allow_snapshot_retry=backward)
        used_snapshots = result is None
        if used_snapshots:
            phase('tracking.backward.retry_with_cpu_snapshots')

            def pack(tensor):
                return tensor.device, tensor.detach().to('cpu', copy=True)

            def unpack(saved):
                device, value = saved
                return value.to(device)

            result = evaluate(torch.autograd.graph.saved_tensors_hooks(pack, unpack))
        out, changes, q, loss, grad, distance, prior_grad = result
        arrays=dict(q=q.detach().cpu().numpy())
        info=dict(loss=float(loss.detach()),adapter=adapter,adapter_sites=changes)
        if distance is not None:
            info.update(L_q=float(loss.detach()), d=float(distance.detach()),
                        loss=float(loss.detach()) + prior_weight * float(distance.detach()))
            if backward:
                arrays['prior_rgb_gradient'] = prior_grad.detach().cpu().numpy()
        if rotation_indices is not None:
            info.update(qtarget_sha256=actual_hash,rotation_indices=rotation_indices)
        if used_snapshots:
            info['saved_tensor_cpu_snapshot_retry'] = True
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
                        with torch.no_grad():o,_=self.infer(original+sign*epsilon*direction,False);values.append(float(tracking_loss(mquat(o.pred_theta_mats.reshape(24,3,3))[1:22])))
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
        reload_case=request.get('reload_benchmark_case',False)
        if reload_case:
            if (request['operation']!='target' or self.asset.get('benchmark_case_reload') is not True
                    or self.asset.get('fixed_visible_shape') or not (PACKAGE/'inputs/visible_pose.json').is_file()):
                raise ValueError('Case reload requires a visible-only benchmark target worker')
            self.load_case_context()
        image=np.load(folder/'rgb.npy',allow_pickle=False)
        if image.shape!=(3,1024,1024) or image.dtype!=np.float32 or not np.isfinite(image).all():raise RuntimeError('Invalid continuous RGB')
        image=torch.from_numpy(image.copy()).cuda()
        if request['operation']=='target':
            options={'rotation_window':request['rotation_window']} if 'rotation_window' in request else {}
            if 'free_rotations' in request:options['free_rotations']=request['free_rotations']
            if 'stitch_from' in request:
                source=Path(request['stitch_from']).resolve()
                if not source.is_relative_to(self.root.resolve()):raise ValueError('Stitch source escaped result root')
                with np.load(source,allow_pickle=False) as archive:
                    options['stitch_from']={k:archive[k] for k in ('q24','rest','beta','root','focal','principal')}
            arrays,info=self.target(image,request.get('nrdf',False),request.get('use_fixed_shape',True),
                request.get('include_joints3d',False),request.get('include_t4_points',False),request.get('render_target',True),
                **options)
        elif request['operation']=='robust_target':
            arrays,info=self.robust_target(image,request.get('nrdf',False))
        elif request['operation']=='project_archived_pose':
            pose=Path(request['target']).resolve()
            if not pose.is_relative_to(self.root.resolve()):raise ValueError('Archived pose escaped result root')
            arrays,info=self.project_archived_pose(pose,image)
        elif request['operation']=='depth_teacher':
            from depth_readout import rasterize_inverse_depth
            from torch_geometry import project
            with np.load(request['target'],allow_pickle=False) as saved:
                teacher={key:torch.from_numpy(saved[key].copy()).cuda() for key in
                         ('q24','qtarget','beta','root','focal','principal','uvtarget')}
            pose=torch.cat((teacher['q24'][:1],teacher['qtarget'],teacher['q24'][22:]))
            smpl=self.model.smpl
            with torch.no_grad():
                # A zero translation leaves both vertices and joints in the
                # same frame. HybrIK's transl=None centers them differently.
                native=smpl(pose_axis_angle=pose.reshape(1,96),betas=teacher['beta'].reshape(1,10),
                            global_orient=None,transl=torch.zeros_like(teacher['root']).reshape(1,3),
                            return_verts=True)
                joints=native.joints.reshape(24,3)
                vertices=native.vertices[0]-joints[:1]+teacher['root']
                joints=joints-joints[:1]
                error=float((project(joints,teacher['root'],teacher['focal'],teacher['principal'])-teacher['uvtarget']).abs().max())
                if not np.isfinite(error) or error>.1:raise RuntimeError(f'SMPL teacher camera parity failed: {error} px')
                weights=smpl.lbs_weights[:,request['limb_joints']].sum(1).cpu().numpy()
            inverse_depth,limb=rasterize_inverse_depth(vertices.cpu().numpy(),smpl.faces,weights,
                teacher['focal'].cpu().numpy(),teacher['principal'].cpu().numpy(),self.mask.shape)
            arrays=dict(inverse_depth=inverse_depth,limb=limb,joints3d_teacher=(joints+teacher['root']).cpu().numpy())
            info=dict(teacher_projection_max_abs_px=error)
        elif request['operation']=='estimate':
            from torch_geometry import mquat
            with torch.no_grad():
                native,_=self.infer(image,False)
                q=mquat(native.pred_theta_mats.reshape(24,3,3))[1:22]
                arrays=dict(q=q.cpu().numpy())
            info=dict(source='HybrIK on current decoded preview')
        elif request['operation'] in ('anchored_preview','t20_hg'):
            from torch_geometry import fk,qmat
            with torch.no_grad():
                native,_=self.infer(image,False)
                geo=self.geometry(native)
                arrays={k:v.cpu().numpy() for k,v in geo.items()}
                arrays.update(xyz=(fk(geo['rest'],qmat(geo['q24']))+geo['root']).cpu().numpy(),
                              landmarks=self.openpose_points(geo,geo['points']))
            info=dict(source='current preview')
            if request['operation']=='t20_hg':
                # Same hidden-child selection and global fit as prepare_nrdf_teacher_bd.
                xy=np.rint(arrays['points']).astype(int)
                free=sorted({int(PARENTS[c])-1 for c,(x,y) in enumerate(xy)
                             if c and 1<=PARENTS[c]<=21 and 0<=x<self.mask.shape[1]
                             and 0<=y<self.mask.shape[0] and self.mask[y,x]})
                anchors=[None]*18
                for j,p in request['anchors']:
                    anchors[dict(LANDMARKS)[j]]=p
                fitted,info=self.fit_target(geo,None,{},True,False,True,False,
                    anchor_points=anchors,free_rotations=free,norm_mode='global')
                q=geo['q24'].clone()
                q[1:22]=torch.as_tensor(fitted['qtarget'],device=q.device)
                arrays.update(hg_q24=q.cpu().numpy(),hg_qtarget=fitted['qtarget'],
                    hg_uvtarget=fitted['uvtarget'],hg_openpose18_px=fitted['openposetarget'],
                    hg_joints3d_m=(fk(geo['rest'],qmat(q))+geo['root']).cpu().numpy())
                info.update(free_rotations=free,norm_mode='global')
        elif request['operation']=='visual':
            from visual_readout import execute as visual_readout
            arrays,info=visual_readout(self,image)
        elif request['operation']=='track':
            with np.load(request['target'],allow_pickle=False) as z:target={k:z[k].copy() for k in z.files}
            arrays,info=self.tracking(image,target,request.get('backward',False),
                request.get('adapter',True),request.get('fd',False),request.get('visible_anchor_errors',False),
                request.get('rotation_indices'),request.get('qtarget_sha256'),request.get('prior_weight'))
        else:raise ValueError('Unknown worker operation')
        if reload_case:info['benchmark_case_reloaded']=True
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
