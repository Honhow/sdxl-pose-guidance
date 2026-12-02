"""CPU regression: real Controller routing/Direct, NumPy geometry; only numpy + torch.

Run: python workstation/test_frozen_cpu.py (or python test_frozen_cpu.py in a deployed batch).
No model assets or GPUs. Artifacts remain under agent/tmp/frozen_cpu_*/.
"""
from pathlib import Path
import ast,importlib.machinery,json,math,os,sys,tempfile,types
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['PYTHONDONTWRITEBYTECODE']='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if (HERE.parent/'project/runtime').is_dir() else HERE
sys.path[:0]=[str(ROOT/'project/runtime'),str(HERE)]


def host_tests():
    from select_gpu import load_host_config,memory_config,allocation_plan,InsufficientFreeMemory,GIB,choose
    tmp=ROOT/'agent/tmp';tmp.mkdir(parents=True,exist_ok=True)
    batch=Path(tempfile.mkdtemp(prefix='ws1_host_cpu_',dir=tmp))
    revision=json.loads((ROOT/'project/model_manifest.json').read_text())['model']['revision']
    legacy=load_host_config(batch,revision)
    expected=dict(dual_main_start=25.5,dual_worker_start=7.,study_main_start=28.,study_worker_start=10.,
        single_start=43.,allocation_min=24.5,allocation_shared_min=34.,allocation_reserve=1.5,
        allocation_shared_reserve=9.5,resource_guard_min=24.5,hybrik_start=5.,hybrik_limit=8.)
    assert legacy['memory_gib']==expected and legacy['environment']=={}
    home=Path('/home/haohong')
    assert legacy['paths']==dict(sdxl_snapshot=str((batch.parent/'hf_cache_web_colour/models--diffusers--stable-diffusion-xl-1.0-inpainting-0.1/snapshots'/revision).resolve()),
        spatial_head=str(home/'readout_guidance/weights_sdxl/readout_sdxl_spatial_pose.pt'),
        nrdf_checkpoint=str(home/'readout_guidance/readout_smpl/nrdf_dist_jit.pt'),
        hybrik_repo=str(home/'HybrIK'),conda_envs=str(home/'miniconda3/envs'))
    absent=batch/'missing.json'
    for shared,free,reserve,minimum in ((False,25,1.5,24.5),(True,43,9.5,34)):
        plan=allocation_plan(free*GIB,48*GIB,shared=shared,host_path=absent)
        assert plan['headroom_bytes']==reserve*GIB and plan['minimum_free_gib']==minimum
        try:allocation_plan((minimum-.01)*GIB,48*GIB,shared=shared,host_path=absent)
        except InsufficientFreeMemory:pass
        else:raise AssertionError('Insufficient memory accepted')
    source=ROOT/'inputs/ws1-frozen-rerun/host.json'
    if not source.is_file():source=ROOT/'host.json'  # deployed CPU test
    host=json.loads(source.read_text(encoding='utf-8')) if source.is_file() else dict(
        environment={'LD_LIBRARY_PATH':'/usr/lib/x86_64-linux-gnu'},memory_gib=dict(expected,
            dual_main_start=20,dual_worker_start=3,study_main_start=20,study_worker_start=3,single_start=22,
            allocation_min=19.2,allocation_shared_min=21.5,allocation_reserve=.5,allocation_shared_reserve=3.5,
            resource_guard_min=19.2,hybrik_start=3,hybrik_limit=3))
    path=batch/'host.json'
    path.write_text(json.dumps(host));ws1=load_host_config(batch,revision)
    assert ws1['environment']['LD_LIBRARY_PATH']=='/usr/lib/x86_64-linux-gnu'
    tree=ast.parse((HERE/'batch.py').read_text(encoding='utf-8'))
    constants={'READOUT_START_MIB','MAIN_START_MIB','WORKER_START_MIB','SHARED_START_MIB'}
    nodes=[n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name in {'gpu_mode','select_devices'}) or
        (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in constants for t in n.targets))]
    def scheduler(memory,study=True):
        scope=dict(ROOT=batch,MANIFEST={},SINGLE_GPU=False,READOUT_3D=False,FIXED_SHAPE=False,DOSE=study,
            MEMORY=memory,json=json)
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'batch_scheduler','exec'),scope)
        return scope['select_devices']
    select=scheduler(ws1['memory_gib'])
    def rows(a,b):return [dict(index=0,free_mib=a*1024,total_mib=24*1024),dict(index=1,free_mib=b*1024,total_mib=24*1024)]
    assert select(rows(12,23),'free_mib')==(1,0)
    assert select(rows(2,23),'free_mib')==(1,1)
    assert select(rows(2,21),'free_mib') is None
    (batch/'gpu_mode.json').write_text('{"mode":"dual"}')
    assert select(rows(2,23),'free_mib') is None
    (batch/'gpu_mode.json').write_text('{"mode":"single"}')
    assert select(rows(12,23),'free_mib')==(1,1)
    (batch/'gpu_mode.json').write_text('{"mode":"auto","gpus":[0]}')
    assert select(rows(12,23),'free_mib') is None
    assert select(rows(23,23),'free_mib')==(0,0)
    (batch/'gpu_mode.json').write_text('{"mode":"auto"}')
    oldselect=scheduler(legacy['memory_gib'])
    assert oldselect(rows(12,23),'free_mib') is None
    assert oldselect(rows(11,29),'free_mib')==(1,0)
    assert oldselect(rows(2,43),'free_mib')==(1,1)
    assert choose(rows(12,23),host_path=path)==dict(main=1,hybrik=0,shared=False)
    for shared,free,reserve in ((False,19.5,.5),(True,21.6,3.5)):
        plan=allocation_plan(free*GIB,24*GIB,shared=shared,host_path=path)
        assert plan['headroom_bytes']==reserve*GIB
    # Execute the real resource guard with a simulated CUDA inventory.
    import importlib.util
    spec=importlib.util.spec_from_file_location('real_resource_guard',ROOT/'project/runtime/resource_guard.py')
    resource_guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(resource_guard)
    previous_torch=sys.modules.get('torch');previous_env=os.environ.get('POSEGUIDANCE_HOST_CONFIG')
    try:
        os.environ['POSEGUIDANCE_HOST_CONFIG']=str(path)
        cuda=types.SimpleNamespace(mem_get_info=lambda i:(5*GIB,24*GIB),memory_allocated=lambda i:14*GIB,
            memory_reserved=lambda i:15*GIB)
        sys.modules['torch']=types.SimpleNamespace(cuda=cuda)
        resource_guard.check()
        cuda.mem_get_info=lambda i:(4*GIB,24*GIB)
        try:resource_guard.check()
        except RuntimeError as e:assert resource_guard.is_memory_error(e)
        else:raise AssertionError('Resource guard did not request retry')
    finally:
        if previous_torch is None:sys.modules.pop('torch',None)
        else:sys.modules['torch']=previous_torch
        if previous_env is None:os.environ.pop('POSEGUIDANCE_HOST_CONFIG',None)
        else:os.environ['POSEGUIDANCE_HOST_CONFIG']=previous_env
    print('PASS exact legacy host defaults/paths, ws1 budgets, dual/single/auto/allowed-GPU scheduling, resource retry')


if '--host-only' in sys.argv:
    host_tests();print('HOST CHECKS PASSED');raise SystemExit(0)

import numpy as np
import torch

def module(name,**values):
    mod=types.ModuleType(name);mod.__spec__=importlib.machinery.ModuleSpec(name,loader=None)
    mod.__dict__.update(values);sys.modules[name]=mod;return mod

class Image:
    def __init__(self,array):self.array=np.asarray(array)
    def save(self,path):Path(path).write_bytes(self.array.tobytes())
module('PIL',Image=module('PIL.Image',fromarray=Image),__path__=[])
def forward(pipe,value,t,*args,**kwargs):return .1*value,torch.cat((value[:,:3],value[:,:3]))
module('model',forward=forward,spatial_loss=lambda r,t,s=None:(r-t).square().mean())
module('monitoring',spatial_monitor=lambda *args:{})
module('resource_guard',check=lambda:None)
from engine import Controller,openpose_turn_target,frozen_projection,frozen_bones
from geometry import fk,qmat,project,PARENTS


def reference_input_tests():
    import importlib.util
    spec=importlib.util.spec_from_file_location('case_reference_test',ROOT/'project/run_case.py')
    case=importlib.util.module_from_spec(spec);spec.loader.exec_module(case)
    reference={key:torch.arange(6,dtype=torch.float32).reshape(2,3)/8 for key in
        ('context','text_embeds','time_ids','mask','masked_image_latent')}
    computed={key:value.clone() for key,value in reference.items()}
    computed['masked_image_latent']+=4.1e-4
    try:case.select_reference_tensors(computed,reference)
    except AssertionError:pass
    else:raise AssertionError('Legacy conditioning mismatch accepted')
    selected,differences=case.select_reference_tensors(computed,reference,use_reference=True)
    for key,value in selected.items():assert torch.equal(value,reference[key])
    assert 4e-4<differences['masked_image_latent']<4.2e-4
    assert all(differences[key]==0 for key in reference if key!='masked_image_latent')
    unchanged,report=case.select_reference_tensors(reference,reference)
    assert unchanged is reference and report=={}
    assert not torch.equal(computed['masked_image_latent'],reference['masked_image_latent'])
    for invalid in (torch.zeros(1),torch.full((2,3),float('nan')),reference['mask'].double()):
        try:case.select_reference_tensors(computed,dict(reference,mask=invalid),use_reference=True)
        except ValueError:pass
        else:raise AssertionError('Invalid reference accepted')
    noise,report=case.select_reference_tensors({'100':torch.ones(2)}, {'100':torch.zeros(2)},use_reference=True)
    assert torch.equal(noise['100'],torch.zeros(2)) and report=={'100':1.}
    assert case.tensor_sha(selected['masked_image_latent'])==case.tensor_sha(reference['masked_image_latent'])
    print('PASS saved conditioning/noise selection, per-tensor differences, exact legacy checks, invalid references')

def geometry_tests():
    uv=np.zeros((24,2));uv[12]=[0,-10];uv[16]=[10,0];uv[18]=[20,0];uv[20]=[30,0]
    uv[17]=[-10,0];uv[1]=[5,20];uv[2]=[-5,20]
    points=[None]*18
    for op,xy in {1:[100,80],5:[120,100],6:[150,100],7:[180,100],2:[80,100],11:[110,140],8:[90,140]}.items():points[op]=xy
    bones=[(16,18),(18,20)]
    target,record=openpose_turn_target(points,points,uv,uv,bones)
    for a,b in zip(target,points):
        if b is not None:np.testing.assert_allclose(a,b)
        else:assert a is None
    teacher=uv.copy();teacher[18]=uv[16]+[0,10];teacher[20]=teacher[18]+[0,10]
    target,record=openpose_turn_target(points,points,uv,teacher,bones)
    np.testing.assert_allclose(target[6],[120,130],atol=1e-12)
    np.testing.assert_allclose(target[7],[120,160],atol=1e-12)
    for a,b in ((5,6),(6,7)):assert abs(np.linalg.norm(np.array(target[b])-target[a])-30)<1e-10
    moved,meta=openpose_turn_target(points,points,uv*3+[50,80],teacher*3+[50,80],bones)
    np.testing.assert_allclose(moved[7],target[7]);assert meta['bones']==record['bones']
    missing=points.copy();missing[6]=None;missing[7]=None
    target,meta=openpose_turn_target(missing,points,uv,teacher,bones)
    assert meta['fallback'];np.testing.assert_allclose(target[6],np.array(points[5])+meta['scale']*(teacher[18]-teacher[16]))
    np.testing.assert_allclose(target[7],np.array(target[6])+meta['scale']*(teacher[20]-teacher[18]))
    missing[5]=None;visible=points.copy();visible[5]=None
    target,meta=openpose_turn_target(missing,visible,uv,teacher,bones)
    assert meta['fallback_details'][0]['reason']=='missing ancestor'
    np.testing.assert_allclose(target[5],np.array(points[1])+meta['scale']*(teacher[16]-teacher[12]))
    # Exact projection helper uses the current camera/root and replaces only selected rotations.
    rest=np.zeros((24,3))
    for j in range(1,24):rest[j]=rest[PARENTS[j]]+[.02,.03,.01]
    q24=np.tile([1.,0,0,0],(24,1));qbar=q24[1:22].copy();qbar[15]=[math.cos(.2),0,0,math.sin(.2)]
    geo=dict(q24=q24,rest=rest,root=[0,0,3],focal=[1000,1000],principal=[512,512])
    expected=q24.copy();expected[16]=qbar[15]
    np.testing.assert_allclose(frozen_projection(geo,qbar,[15]),project(fk(rest,qmat(expected)),geo['root'],geo['focal'],geo['principal'])[0])
    assert frozen_bones([12])==[(16,18),(18,20)]  # collar -> shoulder/elbow (baseball)
    print('PASS geometry, scale/translation invariance, connected fallback, projection')

class Hooks:
    def clear(self):pass
class VAE:
    config=types.SimpleNamespace(scaling_factor=1)
    def decode(self,value,**kwargs):return (value[:,:3],)
class Client:
    def __init__(self,folder):self.folder=folder;self.counter=0;self.tracks=[]
    def call(self,operation,image,**options):
        if operation=='target':
            self.counter+=1;angle=float(image.mean())*.02
            q=np.tile([1.,0,0,0],(21,1)).astype(np.float32)
            qt=np.tile([math.cos(angle),math.sin(angle),0,0],(21,1)).astype(np.float32)
            geo=dict(q0=q,qtarget=qt,q24=np.tile([1.,0,0,0],(24,1)),rest=np.zeros((24,3)),
                uv0=np.ones((24,2)),uvtarget=np.ones((24,2)),root=np.array([0,0,3]),focal=np.ones(2),
                principal=np.ones(2),beta=np.zeros(10),hybrik_maxvals=np.ones(29),joints3d_hybrik=np.zeros((24,3)),
                joints3d_teacher=np.ones((24,3)),target_raster=np.full((2,2,3),.5,np.float32),
                known_smpl_indices=np.array([0]),known_anchors_px=np.ones((1,2)))
            path=self.folder/f'worker_{self.counter}.npz';np.savez(path,**geo)
            return geo,dict(raw_before=1.,raw_after=.5,accepted_teacher_steps=1),path
        assert operation=='track'
        path=Path(options['target']);self.tracks.append(path)
        with np.load(path) as z:goal=float(z['qtarget'][0,1])
        loss=(image-goal).square().mean();arrays={}
        if options.get('backward'):arrays['rgb_gradient']=(2*(image-goal)/image.numel()).detach().numpy()[0]
        return arrays,dict(loss=float(loss.detach())),None

class Fixture(Controller):
    def spatial_step(self,origin,t,sigma,target):
        self.spatial_calls.append((int(self.pipe.scheduler.step_index)+1,self.spatial_support))
        return origin-.001,dict(spatial_before=1.,spatial_after=.9,gradient_mask_rms=1.,spatial_actual_update_rms=.001,spatial_step_size=.001)
    def frozen_spatial_target(self,origin,t,sigma,geometry,step):
        # Image/detector substitute only; real Controller freeze, scheduling, full-support routing run below.
        assert self.frozen_teacher[2].is_file()
        return torch.zeros_like(self.target),dict(step=step,uv_teacher=geometry['uv0'].tolist())
    def freeze_teacher(self,arrays,teacher):
        self.freeze_origin=self.last_origin.clone()
        super().freeze_teacher(arrays,teacher)
    def __call__(self,i,t,z,eps):
        self.last_origin=z.clone()
        return super().__call__(i,t,z,eps)

def trajectory(out,mode):
    folder=out/mode;folder.mkdir();client=Client(folder)
    scheduler=types.SimpleNamespace(step_index=0,sigmas=torch.ones(100))
    pipe=types.SimpleNamespace(scheduler=scheduler,vae=VAE())
    common=dict(mask=torch.ones(2,1,2,2),masked_image_latent=None,context=None,text_embeds=None,time_ids=None)
    ctrl=Fixture(pipe,None,Hooks(),dict(use_emb=False),common,torch.zeros(1,3,2,2),torch.ones(1,1,2,2),
        torch.zeros(1,3,2,2),client,'baseline' if mode=='baseline' else 'direct_nrdf',folder)
    ctrl.spatial_support=object();ctrl.spatial_calls=[];ctrl.expected_steps=100
    ctrl.record_hybrik_steps=True;ctrl.probe_steps=set(range(5,51,5));ctrl.guidance_timesteps=ctrl.probe_steps
    if mode=='baseline':ctrl.guidance_timesteps=set()
    if mode in ('direct','spatial'):ctrl.frozen_teacher_mode=mode
    z=torch.full((1,4,2,2),.3);states=[];track_steps={}
    for i in range(100):
        scheduler.step_index=i;before=len(client.tracks)
        moved,eps=ctrl(i,i+1,z,.1*z if mode=='baseline' else None)
        if mode=='baseline' or i+1>=51:assert torch.equal(moved,z)
        if mode in ('direct','spatial') and i==19:assert torch.equal(ctrl.freeze_origin,z)
        z=moved-.01*eps;states.append(z.clone());track_steps[i+1]=client.tracks[before:]
    ctrl.finish()
    assert len(ctrl.hybrik_steps)==100 and len(ctrl.spatial_calls)==(0 if mode=='baseline' else 10)
    if mode in ('moving','baseline'):assert not hasattr(ctrl,'frozen_teacher_mode')
    if mode=='baseline':assert not client.tracks and all(r['latent_update_norm']==0 for r in ctrl.rows)
    if mode=='direct':
        frozen=folder/'frozen_teacher.npz';saved=frozen.read_bytes()
        for step in range(20,51,5):assert track_steps[step] and set(track_steps[step])=={frozen}
        assert frozen.read_bytes()==saved
        with np.load(frozen) as z:np.testing.assert_array_equal(z['qtarget'],ctrl.hybrik_steps[19]['qtarget'])
    if mode=='spatial':
        assert all(support is None for step,support in ctrl.spatial_calls if step>=20)
        assert all(not paths for step,paths in track_steps.items() if step>=20)
        assert sum(r['direct_updates'] for r in ctrl.rows)==3
    return states,ctrl

def main():
    host_tests()
    reference_input_tests()
    geometry_tests()
    tmp=ROOT/'agent/tmp';tmp.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='frozen_cpu_',dir=tmp))
    trajectory(out,'baseline')
    moving,_=trajectory(out,'moving');direct,_=trajectory(out,'direct');spatial,_=trajectory(out,'spatial')
    for a,b,c in zip(moving[:19],direct[:19],spatial[:19]):assert torch.equal(a,b) and torch.equal(a,c)
    print('PASS byte-identical prefix, freeze before update, immutable Direct target, single global T3 Spatial, no guidance 51-100')
    print('Artifacts:',out)
    print('ALL PASSED')

if __name__=='__main__':main()
