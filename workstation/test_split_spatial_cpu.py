"""SPLIT_SPATIAL CPU acceptance; no weights or GPU. Run on ws1 with numpy/Pillow/torch.

python -B workstation/test_split_spatial_cpu.py [--stdlib-only]
ALL PASSED is printed only by the complete numeric suite.
"""
from pathlib import Path
import ast,copy,importlib.util,json,os,sys,tempfile,types
from unittest.mock import patch
os.environ['CUDA_VISIBLE_DEVICES']=''
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if (HERE.parent/'project/runtime').is_dir() else HERE
sys.path[:0]=[str(ROOT/'project/runtime'),str(HERE)]

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def functions(path,names,scope):
    tree=ast.parse(path.read_text(encoding='utf-8'))
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    assert len(nodes)==len(names),(path,names)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),scope)
    return scope

def plan(case,options):
    # Execute the real argument/plan prelude, stopping before config/model I/O.
    tree=ast.parse(Path(case.__file__).read_text(encoding='utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    index=next(i for i,n in enumerate(fn.body) if isinstance(n,ast.Assign) and
               any(isinstance(t,ast.Name) and t.id=='configuration' for t in n.targets))
    fn.body=fn.body[:index]+ast.parse('return methods,guidance_steps,visible_spatial').body
    scope=dict(case.__dict__)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'plan','exec'),scope)
    with patch.object(sys,'argv',['run_case','--config','x','--case-dir','x','--output','x',*options]):
        return scope['main']()

def stdlib_tests(folder):
    case=load(ROOT/'project/run_case.py','split_spatial_case')
    manifest_path=ROOT/'inputs/split-spatial/cases.json'
    if not manifest_path.is_file():manifest_path=ROOT/'cases.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['split_spatial_groups']==list(case.SPLIT_SPATIAL_GROUPS)
    assert len(manifest['cases'])*2*len(case.SPLIT_SPATIAL_GROUPS)==32
    assert set(manifest['t4_teacher_source'].values())=={'input'}
    options=['--visible-pose-file','visible','--fixed-target-dir','targets',
             '--t4-teacher-source','input','--baseline-case','baseline']
    methods,steps,visible=plan(case,['--split-spatial-study',*options])
    assert visible and [m[0] for m in methods]==list(case.SPLIT_SPATIAL_GROUPS)
    assert all(s==(1,2,4,7,11,16,22,29,37,46) for label,s in steps.items() if not label.startswith('V4_'))
    assert steps['V4_frozen_direct_fullvis']==tuple(range(5,51,5))
    assert [m[1] for m in methods]==['spatial','spatial','direct_nrdf','direct_nrdf']
    assert case.SPLIT_SPATIAL_GROUPS['V4_frozen_direct_fullvis']==case.T4_GROUPS['T2h_frozen_direct']
    backup=next(ROOT.glob('_backup_before_20261119_*split_spatial/project/run_case.py'), ROOT/'missing_backup')
    if backup.is_file():
        old=load(backup,'before_split_spatial_case')
        for attr in ('METHODS','SOURCE_FREE_METHODS','DOSE_GROUPS','WASHOUT_GROUPS','FROZEN_GROUPS','T4_GROUPS','WINDOW_VARIANTS'):
            assert getattr(case,attr)==getattr(old,attr),attr
        for flags in ([],['--oracle-reproduction'],['--visible-direct-study'],['--fixed-shape-study'],
                      ['--dose-study'],['--washout-study'],['--frozen-teacher-study'],['--t4-study',*options]):
            assert plan(case,flags)==plan(old,flags),flags
        # Loss functions and legacy AdamW/Controller methods stay byte-for-byte AST identical.
        for filename,names in (('model.py',('spatial_loss','gaussian_blur')),('engine.py',('spatial_step','direct_step'))):
            def extracts(path):
                return {n.name:ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(path.read_text(encoding='utf-8')))
                        if isinstance(n,ast.FunctionDef) and n.name in names}
            assert extracts(ROOT/'project/runtime'/filename)==extracts(backup.parent/'runtime'/filename)
    print('PASS V1-V4 groups/32 trajectories/FRONT+EVERY5/input; legacy plans, constants and loss/Direct functions')
    scheduler_tests(folder)
    analysis_tests(folder)
    return case

def analysis_tests(folder):
    """Real per-step analyzer, with inference arrays replaced by simple stand-ins."""
    tag='V1_split_l1_seed100'
    source=folder/'analysis_fixture';(source/'observations'/tag).mkdir(parents=True)
    data=dict(indices=list(range(100)),uv0=[None]*100,uvtarget=[None]*100,qtarget=[None]*100)
    info=dict(spatial_before=12.,spatial_after=13.,spatial_visible_before=4.,spatial_visible_after=3.,
        spatial_hidden_before=8.,spatial_hidden_after=10.,spatial_visible_weight=1.,spatial_hidden_weight=1.)
    def read(path):
        if path.name=='pose_complete.json':return dict(results=[dict(tag=tag,frames=[dict(step=s,selected_body_keypoints=None) for s in range(1,101)])])
        if path.name=='fixed_target_hashes.json':return [dict(step=s,sha256='fixed') for s in range(1,101)]
        return info if path.name=='step_000.json' else {}
    scope=dict(npz=lambda path:data,uv_points=lambda uv:None,pixels=lambda p:None,
        direction_errors=lambda *args:dict(mean_deg=None,matched=0),
        dose=types.SimpleNamespace(read_json=read,quat_angle=lambda *args:types.SimpleNamespace(mean=lambda:0.)))
    functions(HERE/'analyze_t4.py',('analyze_steps',),scope)
    rows=scope['analyze_steps'](source,tag,dict(points_px=None,masked_bones=[]),'case','V1_split_l1',100,'test',components=True)
    assert len(rows)==100
    assert rows[0]['spatial_visible_drop']==1. and rows[0]['spatial_visible_drop_pct']==25.
    assert rows[0]['spatial_hidden_drop']==-2. and rows[0]['spatial_hidden_drop_pct']==-25.
    assert rows[1]['spatial_visible_before'] is None
    print('PASS real per-step analyzer: visible/hidden drops, increases and null unguided values')

def scheduler_tests(folder):
    scope=dict(Path=Path,json=json,ROOT=folder/'new',BASE=folder,MANIFEST={'run_after':'prior'},SPLIT_SPATIAL=True)
    scope['ROOT'].mkdir()
    functions(HERE/'batch.py',('dependency_status','queue_lock_path','wait_and_run'),scope)
    assert scope['queue_lock_path']()==scope['ROOT']/'queue.lock'
    scope.update(SPLIT_SPATIAL=False,DOSE=True,FIXED_SHAPE=False,VISIBLE_DIRECT=False,READOUT_3D=False,SOURCE_FREE=True,WINDOW_STUDY=False)
    scope['MANIFEST']={};assert scope['queue_lock_path']()==folder/'dose_queue.lock'
    scope.update(SPLIT_SPATIAL=True)
    for invalid in ('../prior','/prior','..','new','a\\b'):
        scope['MANIFEST']={'run_after':invalid}
        try:scope['dependency_status']()
        except ValueError:pass
        else:raise AssertionError(invalid)
    class Lock:
        LOCK_EX=1;LOCK_NB=2
        def flock(self,*args):pass
    for marker in ('complete.json','failure.json'):
        prior=folder/marker.replace('.json','');prior.mkdir()
        scope['MANIFEST']={'run_after':prior.name};assert scope['dependency_status']() is not None
        calls=[];statuses=[]
        def sleep(seconds):
            assert seconds==60 and calls==[]
            assert 'run_after' in statuses[-1][1]['reason']
            (prior/marker).write_text('{}')
        def gpu():
            assert (prior/marker).is_file();calls.append('GPU');return []
        def run():calls.append('RUN')
        scope.update(fcntl=Lock(),time=types.SimpleNamespace(time=lambda:0,sleep=sleep),
            write=lambda name,data:statuses.append((name,data)),gpu_memory=gpu,
            select_devices=lambda *args:(0,1),check_space=lambda:None,model_config=lambda *args:{},
            gpu_mode=lambda:{},run=run,GPUStartupRetry=type('Retry',(Exception,),{}))
        scope['wait_and_run']()
        assert calls==['GPU','RUN'] and scope['dependency_status']() is None
    # On Linux also prove the new queue lock coexists with the old live T4 lock.
    if sys.platform!='win32':
        import fcntl
        with (folder/'dose_queue.lock').open('a') as old,scope['queue_lock_path']().open('a') as new:
            fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(new,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with scope['queue_lock_path']().open('a') as duplicate:
                try:fcntl.flock(duplicate,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:pass
                else:raise AssertionError('Duplicate queue not protected')
    print('PASS real wait loop: no GPU before dependency; auto-start after complete OR failure; separate queue locks')

def numeric_tests(folder,case):
    import numpy as np
    import torch
    import torch.nn.functional as F
    scope=functions(ROOT/'project/runtime/model.py',
        ('gaussian_blur','spatial_loss','spatial_region_masks','split_spatial_loss'),dict(torch=torch,F=F))
    loss=scope['spatial_loss'];split=scope['split_spatial_loss']
    pixelmask=torch.zeros(1,1,1024,1024);pixelmask[:,:,13:711,17:697]=1
    outside,hidden=scope['spatial_region_masks'](pixelmask)
    expected=pixelmask.bool().reshape(1,1,128,8,128,8).any(5).any(3)
    assert torch.equal(hidden,expected) and not (hidden&outside).any() and (hidden|outside).all()
    torch.manual_seed(19)
    r=torch.randn(2,3,128,128,requires_grad=True);visible=torch.randn(1,3,128,128);teacher=torch.randn_like(visible)
    for weight in (0.,1.,4.):
        total,v,h=split(r,visible,teacher,outside,weight)
        ve=(r-visible).square().expand(2,3,128,128).masked_select(outside.expand_as(r)).reshape(2,-1).mean(1).sum()
        he=(r-teacher).square().masked_select(hidden.expand_as(r)).reshape(2,-1).mean(1).sum()
        torch.testing.assert_close(v,ve);torch.testing.assert_close(h,he)
        torch.testing.assert_close(total,ve+weight*he)
        g=torch.autograd.grad(total,r,retain_graph=True)[0]
        assert torch.isfinite(g).all()
        if not weight:
            assert torch.equal(total,loss(r,visible,outside))
            assert not g.masked_select(hidden.expand_as(g)).any()
    # Extra visible-region strokes are penalized even where the target is black.
    black=torch.full_like(visible,-.5);extra=black.expand_as(r).clone()
    y,x=outside[0,0].nonzero()[0].tolist();extra[:,:,y,x]=.5
    assert split(extra,black,teacher,outside,0.)[1]>0
    for all_hidden in (False,True):
        o,h=scope['spatial_region_masks'](torch.full_like(pixelmask,float(all_hidden)))
        assert torch.isfinite(split(r,visible,teacher,o,4.)[0])
    print('PASS touching-cell masks/complement; independent means; lambda=0 exact outside loss/gradient; false strokes; empty regions')
    # Real Controller and RMS, substituting only trained inference/teacher service.
    model=types.ModuleType('model');model.spatial_loss=loss;model.split_spatial_loss=split
    model.forward=lambda pipe,z,*a,**kw:(z*.1,torch.cat((z[:,:3],z[:,:3])))
    monitor=types.ModuleType('monitoring');monitor.spatial_monitor=lambda *args:{}
    resources=types.ModuleType('resource_guard');resources.check=lambda:None
    with patch.dict(sys.modules,{'model':model,'monitoring':monitor,'resource_guard':resources}):
        engine=load(ROOT/'project/runtime/engine.py','split_spatial_engine')
        update=load(ROOT/'project/runtime/spatial_update.py','split_spatial_update');update.install(engine.Controller)
        q=np.tile([1.,0,0,0],(24,1));uv=np.arange(48).reshape(24,2).astype(float)
        arrays=dict(q24=q,q0=q[1:22],qtarget=q[1:22],uv0=uv,uvtarget=uv,root=np.zeros(3),
            focal=np.ones(2),principal=np.zeros(2),beta=np.zeros(10),hybrik_maxvals=np.ones(29),
            joints3d_hybrik=np.zeros((24,3)),joints3d_teacher=np.zeros((24,3)),rest=np.zeros((24,3)))
        groups={**case.SPLIT_SPATIAL_GROUPS,**{k:v for k,v in case.T4_GROUPS.items() if v[0]=='direct_nrdf'}}
        for label,cfg in groups.items():
            scheduler=types.SimpleNamespace(step_index=0,sigmas=torch.ones(100))
            common=dict(mask=torch.zeros(2,1,16,16),masked_image_latent=None,context=None,text_embeds=None,time_ids=None)
            common['mask'][:,:,4:12,4:12]=1
            target=torch.randn(1,3,16,16);fixed=torch.randn_like(target)
            ctrl=engine.Controller(types.SimpleNamespace(scheduler=scheduler),None,types.SimpleNamespace(clear=lambda:None),
                dict(use_emb=False),common,None,torch.ones(1,1,16,16),target,None,cfg[0],folder/label)
            ctrl.split_spatial_study=label in case.SPLIT_SPATIAL_GROUPS
            ctrl.t4_study=label in case.T4_GROUPS
            ctrl.record_hybrik_steps=True;ctrl.expected_steps=100;ctrl.probe_steps=set(case.EVERY5)
            ctrl.spatial_support=~common['mask'][:1].bool()
            if ctrl.split_spatial_study:
                ctrl.spatial_outside=ctrl.spatial_support
                ctrl.spatial_visible_target=target;ctrl.spatial_hidden_target=fixed
                ctrl.spatial_hidden_weight=case.SPLIT_SPATIAL_HIDDEN_WEIGHTS[label]
            frozen_direct=label in ('T2h_frozen_direct','V4_frozen_direct_fullvis')
            if frozen_direct:ctrl.frozen_teacher_mode='direct'
            if cfg[0]=='spatial':
                ctrl.target=torch.where(ctrl.spatial_outside,target,fixed);ctrl.fixed_spatial_target=True
            ctrl.spatial_optimizer='rms';ctrl.spatial_step_size=.02;ctrl.spatial_schedule='reciprocal'
            ctrl.guidance_timesteps={1001-10*s for s in cfg[2]};calls=[];direct_calls=[]
            def teacher(*args,**kwargs):
                calls.append(scheduler.step_index)
                return None,dict(arrays,teacher_step=np.array(scheduler.step_index+1)),dict(raw_before=1.,raw_after=.9),None
            ctrl.target_for=teacher
            teacher_steps=[];frozen_ids=[]
            def direct_once(z,t,sigma,geometry,target_path,check,keep):
                direct_calls.append(scheduler.step_index);teacher_steps.append(int(geometry['teacher_step']))
                if frozen_direct and scheduler.step_index+1>=20:
                    assert target_path==ctrl.folder/'frozen_teacher.npz'
                    assert not geometry['qtarget'].flags.writeable
                    frozen_ids.append(id(geometry))
                return z,dict(accepted=False,rgb_gradient={},fd=None,gradient_norm=0.,lr=0.,trials=[],before=1.,after=1.)
            ctrl._direct_once=direct_once  # Exercise real Direct selection and freeze methods.
            z=torch.randn(1,4,16,16)
            for i in range(100):
                scheduler.step_index=i
                with torch.no_grad():z,_=ctrl(i,torch.tensor(1001-10*(i+1)),z,None)
            ctrl.finish()
            observed=json.loads((ctrl.folder/'complete.json').read_text())
            case.assert_nrdf_guidance(cfg[0],cfg[2],observed)
            expected_probes=set(case.EVERY5)-set(cfg[2]) if cfg[0]=='direct_nrdf' else set(case.EVERY5)
            assert observed['log_only_target_records']==len(expected_probes)
            assert observed['hybrik_target_calls']==len(expected_probes)+observed['nrdf_teacher_calls']
            active=[r for r in ctrl.rows if r['active']]
            assert [r['index']+1 for r in active]==list(cfg[2])
            assert direct_calls==([] if cfg[0]=='spatial' else [s-1 for s in cfg[2]])
            assert len(calls)==100+(3 if frozen_direct else len(direct_calls))
            if frozen_direct:
                assert teacher_steps==[5,10,15,20,20,20,20,20,20,20]
                assert len(set(frozen_ids))==1
                assert json.loads((ctrl.folder/'frozen_teacher.json').read_text())['pre_update']
                assert int(ctrl.frozen_teacher[0]['teacher_step'])==20
            elif cfg[0]=='direct_nrdf':assert teacher_steps==list(cfg[2])
            assert all(r['direct_updates']==0 for r in ctrl.rows)
            if cfg[0]=='spatial':assert len(ctrl.fixed_target_hashes)==100 and len({r['sha256'] for r in ctrl.fixed_target_hashes})==1
            for row in active:
                if not ctrl.split_spatial_study:continue
                info=json.loads((ctrl.folder/f"step_{row['index']:03d}.json").read_text())
                for when in ('before','after'):
                    expected=info['spatial_visible_'+when]+ctrl.spatial_hidden_weight*info['spatial_hidden_'+when]
                    assert abs(info['spatial_'+when]-expected)<1e-4
                    assert row['spatial_visible_'+when]==info['spatial_visible_'+when]
    print('PASS real Controller completion, FRONT/EVERY5 NRDF uses and probes for T1h/T1h_front/T2h/V3/V4, fixed targets and immutable freeze')

def main():
    tmp=ROOT/'agent/tmp';tmp.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='split_spatial_cpu_',dir=tmp))
    case=stdlib_tests(folder)
    if '--stdlib-only' in sys.argv:print('STDLIB CHECKS PASSED');return
    numeric_tests(folder,case)
    print('Artifacts:',folder);print('ALL PASSED')

if __name__=='__main__':main()
