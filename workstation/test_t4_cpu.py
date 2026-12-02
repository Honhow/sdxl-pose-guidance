"""T4 CPU acceptance. Full suite needs numpy, Pillow, torch; no model weights.

python workstation/test_t4_cpu.py [--stdlib-only]
Temporary outputs stay under agent/tmp. ALL PASSED is reserved for the full suite.
"""
from pathlib import Path
import ast,importlib.util,json,os,sys,tempfile,types
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['PYTHONDONTWRITEBYTECODE']='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if (HERE.parent/'project/runtime').is_dir() else HERE
sys.path[:0]=[str(ROOT/'project/runtime'),str(HERE)]

def load_case(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def stdlib_tests():
    case=load_case(ROOT/'project/run_case.py','t4_case')
    every=tuple(range(5,51,5));front=(1,2,4,7,11,16,22,29,37,46)
    assert len(case.T4_GROUPS)==6
    ws1={'model':{'snapshot':'/home/haohong/.cache/huggingface/hub/models/snapshots/id'}}
    ws2={'model':{'snapshot':'/mnt/seagate10tb/haohong/model'}}
    assert case.baseline_host(ws1)=='ws1auto' and case.baseline_host(ws2)=='ws2auto'
    assert case.baseline_host(dict(ws1,host_alias='ws2auto'))=='ws2auto'
    for label,cfg in case.T4_GROUPS.items():
        assert cfg[2]==(front if 'front' in label else every)
        assert cfg[0]==('spatial' if label.startswith('T4') else 'direct_nrdf')
    assert case.validate_guidance_steps('1,2,4,100')==(1,2,4,100)
    for text in ('0,5','2,1','1,1','101',''):
        try:case.validate_guidance_steps(text)
        except ValueError:pass
        else:raise AssertionError('Invalid guidance steps accepted')
    backup=ROOT/'_backup_before_20261118_t4_teacher_oracle/project/run_case.py'
    if backup.is_file():
        old=load_case(backup,'old_t4_case')
        for attr in ('METHODS','SOURCE_FREE_METHODS','DOSE_GROUPS','WASHOUT_GROUPS','FROZEN_GROUPS','WINDOW_VARIANTS'):
            assert getattr(case,attr)==getattr(old,attr),attr
        for oracle in (False,True):
            for reference in (None,Path('reference')):
                assert case.guidance_plan(reference,oracle)==old.guidance_plan(reference,oracle)
    manifest=ROOT/'inputs/t4/cases.json'
    if not manifest.is_file():manifest=ROOT/'cases.json'
    data=json.loads(manifest.read_text(encoding='utf-8'))
    assert data['t4_groups']==list(case.T4_GROUPS) and len(data['cases'])*2*len(data['t4_groups'])==48
    from select_gpu import load_host_config
    tmp=ROOT/'agent/tmp';tmp.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='t4_stdlib_',dir=tmp))
    legacy=case.measure_direct_prefix(5,{},folder/'missing_trace.npz',False)
    assert not legacy['identical'] and legacy['latent_max_abs_diff'] is None
    assert legacy['tensor_reference'].startswith('unavailable:')
    revision=json.loads((ROOT/'project/model_manifest.json').read_text())['model']['revision']
    host=load_host_config(folder,revision)
    assert host['memory_gib']['single_start']==43 and host['memory_gib']['hybrik_start']==5
    print('PASS exact T4 groups/steps, invalid lists, legacy plans/constants and host defaults')
    return folder,case


def prefix_tests(folder,case):
    import numpy as np
    import torch
    from PIL import Image
    root=folder/'prefix';root.mkdir()
    old=root/'old.png';new=root/'new.png';reference=root/'reference.npz';capture=root/'capture.npz'
    Image.new('RGB',(2,2),(10,20,30)).save(old)
    Image.new('RGB',(2,2),(11,24,30)).save(new)
    z=torch.tensor([1.,2.]);eps=torch.tensor([3.,4.])
    def compare(png,z,eps,host,reference_npz,capture_npz):
        return case.check_baseline_prefix(1,png,old,z,eps,reference_npz,capture_npz,
            initial_sha256='initial',cross_host=host!='ws1auto',current_host=host,reference_host='ws1auto')
    compare(old,z,eps,'ws1auto',root/'missing.npz',reference)
    missing=compare(new,z+.25,eps-.5,'ws2auto',root/'missing.npz',capture)
    assert missing['rgb_max_abs_diff']==4 and not missing['identical']
    assert missing['eps_max_abs_diff'] is None and missing['latent_max_abs_diff'] is None
    cross=compare(new,z+.25,eps-.5,'ws2auto',reference,capture)
    assert cross['latent_max_abs_diff']==.25 and cross['eps_max_abs_diff']==.5
    assert compare(old,z,eps,'ws1auto',reference,capture)['latent_max_abs_diff']==0
    for png,latent,epsilon in ((new,z,eps),(old,z+.25,eps),(old,z,eps-.5)):
        try:compare(png,latent,epsilon,'ws1auto',reference,capture)
        except RuntimeError:pass
        else:raise AssertionError('Same-host B0 mismatch accepted')
    print('PASS same-host strict prefix, cross-host RGB fallback and cross-host latent/epsilon maxima')

    def rotations(angle_deg):
        half_rad=np.deg2rad(angle_deg)/2
        return np.array([[np.cos(half_rad),np.sin(half_rad),0.,0.],[-1.,0.,0.,0.]])

    ctrl=types.SimpleNamespace(hybrik_steps=[{'qtarget':rotations(0.)}],
                              nrdf_guidance_steps=[5],targets=[{'qtarget':rotations(0.)}])
    for step in (5,6):
        trace=root/f'direct_{step:03d}.npz'
        reference_snapshot=case.direct_prefix_snapshot(ctrl,step,z,eps)
        np.savez_compressed(trace,**reference_snapshot)
        changed=types.SimpleNamespace(hybrik_steps=[{'qtarget':-rotations(.01)}],
                                    nrdf_guidance_steps=[5],targets=[{'qtarget':rotations(.14)}])
        snapshot=case.direct_prefix_snapshot(changed,step,z+2**-16,eps-2**-15)
        row=case.measure_direct_prefix(step,snapshot,trace,False)
        assert row['step']==step and not row['identical']
        assert row['latent_max_abs_diff']==2**-16 and row['eps_max_abs_diff']==2**-15
        np.testing.assert_allclose(row['teacher_max_joint_angle_deg'],.01,rtol=1e-9)
        if step==5:np.testing.assert_allclose(row['direct_teacher_max_joint_angle_deg'],.14,rtol=1e-9)
        else:assert row['direct_teacher_max_joint_angle_deg'] is None
    print('PASS small Direct prefix drift continues and records latent, epsilon and teacher angle maxima')

def numeric_tests(folder,case):
    import numpy as np
    import torch
    import torch.nn.functional as F
    from t4_geometry import openpose18,visible_points,stitch,FACE_VERTICES,FACE_OPENPOSE,BODY_EDGES,direction_errors
    from geometry import LANDMARKS
    uv=np.arange(48,dtype=float).reshape(24,2)+30;face=np.arange(10,dtype=float).reshape(5,2)+10
    op=openpose18(uv,face)
    for sj,j in LANDMARKS:np.testing.assert_array_equal(op[j],uv[sj])
    np.testing.assert_array_equal(op[1],(uv[16]+uv[17])/2)
    np.testing.assert_array_equal(op[list(FACE_OPENPOSE)],face)
    assert FACE_VERTICES==(332,6260,2800,4071,583) and op.shape==(18,2)
    mask=np.zeros((100,100),bool);mask[40:60,40:60]=True
    points=np.tile([10.,10.],(18,1));points[:5]=[[50,50],[32,50],[31,50],[68,50],[-1,50]]
    visible=visible_points(points,mask)
    assert visible[0] is None and visible[1] is None and visible[2] is not None and visible[3] is not None and visible[4] is None
    teacher=op.copy();visible=[(p*2+[100,120]).tolist() for p in teacher]
    for j in (3,4,6,7,9,10,12,13):visible[j]=None
    target,meta=stitch(visible,teacher)
    assert abs(meta['scale']-2)<1e-12
    for j,p in enumerate(visible):
        if p is not None:np.testing.assert_array_equal(target[j],p)
    for record in meta['attachments']:
        a,b=record['parent'],record['child']
        np.testing.assert_allclose(np.asarray(target[b])-target[a],2*(teacher[b]-teacher[a]),atol=1e-12)
    assert direction_errors(target,teacher,BODY_EDGES)['mean_deg']<1e-5
    # Load the real loss functions without importing the trained head dependencies.
    tree=ast.parse((ROOT/'project/runtime/model.py').read_text(encoding='utf-8'))
    scope=dict(torch=torch,F=F)
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('gaussian_blur','spatial_loss')]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'real_spatial_loss','exec'),scope)
    loss=scope['spatial_loss'];blur=scope['gaussian_blur']
    torch.manual_seed(43);r=torch.randn(2,3,16,16,requires_grad=True);t=torch.randn(1,3,16,16)
    expected=(r.float()-t).square().mean((1,2,3)).sum()
    assert torch.equal(loss(r,t,blur_sigma=0),expected) and blur(r,0) is r
    g=torch.autograd.grad(loss(r,t,blur_sigma=3),r)[0]
    assert torch.isfinite(g).all() and float(g.norm())>0
    constant=torch.ones(1,3,16,16)
    torch.testing.assert_close(blur(constant,3),constant)
    print('PASS 18-point mapping, mesh IDs, 8px mask filtering, fixed anchors, connected scaled bones, sigma=0 exact loss and blur gradient')
    # Real Controller and real RMS update; only model inference and teacher logging are replaced.
    model=types.ModuleType('model');model.spatial_loss=loss
    model.forward=lambda pipe,z,*a,**kw:(z*.1,torch.cat((z[:,:3],z[:,:3])))
    sys.modules['model']=model
    monitoring=types.ModuleType('monitoring');monitoring.spatial_monitor=lambda *args:{};sys.modules['monitoring']=monitoring
    from engine import Controller
    from spatial_update import install
    install(Controller)
    class Hooks:
        def clear(self):pass
    q=np.tile([1.,0,0,0],(24,1))
    for label in ('T4a_fixed_every5','T4b_fixed_front','T4c_fixed_front_blur'):
        scheduler=types.SimpleNamespace(step_index=0,sigmas=torch.ones(100));pipe=types.SimpleNamespace(scheduler=scheduler)
        common=dict(mask=torch.ones(2,1,16,16),masked_image_latent=None,context=None,text_embeds=None,time_ids=None)
        target=torch.randn(1,3,16,16)
        ctrl=Controller(pipe,None,Hooks(),dict(use_emb=False),common,None,torch.ones(1,1,16,16),target,None,'spatial',folder/label)
        ctrl.t4_study=True;ctrl.fixed_spatial_target=True;ctrl.record_hybrik_steps=True;ctrl.expected_steps=100
        ctrl.spatial_support=None;ctrl.spatial_optimizer='rms';ctrl.spatial_step_size=.02;ctrl.spatial_schedule='reciprocal'
        ctrl.spatial_blur_sigma=3 if label.endswith('blur') else 0
        steps=case.T4_GROUPS[label][2];ctrl.guidance_timesteps={1001-10*s for s in steps};ctrl.probe_steps=set(case.EVERY5)
        calls=[]
        def teacher(*args,**kwargs):
            assert not torch.is_grad_enabled();calls.append(scheduler.step_index)
            arrays=dict(q24=q,q0=q[1:22],qtarget=q[1:22],uv0=uv,uvtarget=uv,root=np.zeros(3),
                focal=np.ones(2),principal=np.zeros(2),beta=np.zeros(10),hybrik_maxvals=np.ones(29),
                joints3d_hybrik=np.zeros((24,3)),joints3d_teacher=np.zeros((24,3)))
            return None,arrays,dict(raw_before=1.,raw_after=.9),None
        ctrl.target_for=teacher
        z=torch.randn(1,4,16,16)
        for i in range(100):
            scheduler.step_index=i
            with torch.no_grad():z,_=ctrl(i,torch.tensor(1001-10*(i+1)),z,None)
        ctrl.finish()
        assert calls==list(range(100))  # one log-only teacher per step, none inside Spatial
        assert [r['index']+1 for r in ctrl.rows if r['active']]==list(steps)
        assert len({r['sha256'] for r in ctrl.fixed_target_hashes})==1
        assert all(r['direct_updates']==0 for r in ctrl.rows)
    print('PASS real fixed-target Controller/RMS: schedules, immutable 100-step hashes, zero Direct, isolated teacher observations')

def preparation_manifest_tests(folder):
    """Run the complete prepared_case control flow, stubbing inference and pixels.

    In particular, run all teacher/overlay loops before the real completion write.
    This checks orchestration and JSON/hashes, not image or model numerics.
    """
    from unittest.mock import patch
    previous_path=sys.path[:]
    prep=load_case(HERE/'prepare_t4_targets.py','t4_prepare_manifest_test')
    points=[[100.+j,200.+j] for j in range(18)]
    class Array:
        def __init__(self,shape):self.shape=shape
        def __truediv__(self,value):return self
        def __mul__(self,value):return self
        def __gt__(self,value):return self
        def __getitem__(self,key):return []
        def transpose(self,*args):return self
        def astype(self,*args):return self
        def tolist(self):return points
    class Picture:
        def __init__(self,mode='RGB',size=(1024,1024)):self.mode,self.size=mode,size
        def convert(self,mode):return Picture(mode,self.size)
        def putalpha(self,*args):pass
        def paste(self,*args):pass
        def save(self,path):Path(path).write_bytes(f'pixel stub {self.mode} {self.size}'.encode())
    class Draw:
        def line(self,*args,**kwargs):pass
        def ellipse(self,*args,**kwargs):pass
        def text(self,*args,**kwargs):pass
    def stub_module(name,**values):
        module=types.ModuleType(name);module.__dict__.update(values);return module
    calls=[];closed=[]
    class Client:
        def __init__(self,*args):pass
        def call(self,operation,image,**kwargs):
            assert operation=='target' and kwargs['include_t4_points']
            calls.append(kwargs['nrdf'])
            return dict(openpose0=Array((18,2)),openposetarget=Array((18,2))),dict(stub=True),None
        def close(self):closed.append(True)
    modules={
        'numpy':stub_module('numpy',float32='float32',uint8='uint8',rint=lambda x:x,any=lambda x:False,
            asarray=lambda im,*args:Array((im.size[1],im.size[0]) + (() if im.mode=='L' else (3,))),
            savez_compressed=lambda path,**kwargs:Path(path).write_bytes(b'array stub')),
        'PIL':stub_module('PIL',Image=types.SimpleNamespace(open=lambda path:Picture(),
            new=lambda mode,size,*args:Picture(mode,size),fromarray=lambda array:Picture(size=(array.shape[1],array.shape[0])),
            alpha_composite=lambda a,b:a),ImageDraw=types.SimpleNamespace(Draw=lambda image:Draw())),
        't4_geometry':stub_module('t4_geometry',visible_points=lambda *args:points,pixels=lambda p:points,
            normalized=lambda ps:[dict(x=p[0]/1024,y=p[1]/1024) for p in ps],
            stitch=lambda *args:(points,dict(scale=1.)),masked_bones=lambda *args:[[2,3]],
            direction_errors=lambda *args:dict(mean_deg=0.),EDGES=((2,3),(3,4)),FACE_VERTICES=(332,6260,2800,4071,583)),
        'select_gpu':stub_module('select_gpu',load_host_config=lambda *args:dict(paths=dict(
            hybrik_repo='/hybrik',conda_envs='/envs',nrdf_checkpoint='/nrdf'))),
        'service_client':stub_module('service_client',Client=Client),
        'hybrik_service':stub_module('hybrik_service',render_pose=lambda points:Array((128,128,3))),
        'analyze_dose':stub_module('analyze_dose',load_source=lambda root,name:None if '430225' in name else points),
    }
    project=folder/'prepare_project';(project/'runtime').mkdir(parents=True)
    (project/'runtime/stub.py').write_text('# No model assets used\n')
    (project/'model_manifest.json').write_text('{"model":{"revision":"test"}}')
    cases=('ann_430225/lower_right_region','ann_477320/arm','ann_422536/arm','ann_450790/leg')
    try:
        with patch.dict(sys.modules,modules),patch.object(prep,'PROJECT',project),patch.object(
            prep,'validate_baseline',lambda root,name:root/'reference_b0'/name.replace('/','_')):
            for host in ('ws1auto','ws2auto'):
                root=folder/host;prep.write(root/'preparation_host.json',dict(host_alias=host))
                for name in cases:
                    case=root/'cases'/name;reference=root/'reference_b0'/name.replace('/','_')
                    prep.write(case/'reference.json',dict(case=name))
                    for filename in ('available_rgb.png','mask.png'):
                        path=case/'inputs'/filename;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'input stub')
                    prep.write(reference/'package/inputs/visible_pose.json',dict(bbox=[0,0,1024,1024]))
                    for seed in (100,101):
                        for relative in (f'runs/B0_sdxl_baseline_seed{seed}/final_composited.png',
                                         f'frames/B0_sdxl_baseline_seed{seed}/composite_019.png'):
                            path=reference/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'B0 stub')
                    calls.clear();closed.clear();prep.prepared_case(root,name,0)
                    dest=root/'targets'/name;complete=prep.read(dest/'prepare_complete.json')
                    assert complete['source_host']==host and complete['source_hostname']==prep.socket.gethostname()
                    assert complete['case']==name and len(complete['sha256'])==15
                    assert calls==[False,True,True,True,True,True] and len(closed)==2
                    for seed in (100,101):
                        for source in ('input','b0_final','b0_step20'):
                            record=prep.read(dest/f'seed{seed}'/f'target_{source}.json')
                            assert record['source']==source and record['seed']==seed
                    prep.validate_prepared(root,name,'input',source_host=host)
    finally:sys.path[:]=previous_path
    print('PASS full prepared_case through completion JSON: both hosts, four cases, both seeds, teacher/overlay loops and file hashes (inference/pixels stubbed)')

def main():
    folder,case=stdlib_tests()
    preparation_manifest_tests(folder)
    if '--stdlib-only' in sys.argv:print('STDLIB CHECKS PASSED');return
    numeric_tests(folder,case);prefix_tests(folder,case);print('Artifacts:',folder);print('ALL PASSED')

if __name__=='__main__':main()
