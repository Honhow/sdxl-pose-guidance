"""Run paired pose-guidance trajectories on one image."""
from pathlib import Path
import argparse, gc, hashlib, json, os, shutil, subprocess, sys, time

PROJECT = Path(__file__).resolve().parent
ROOT = None
DEFAULT_GUIDANCE_STEPS=tuple(range(5,51,5))
METHODS=[('baseline','baseline',None),('spatial_adamw','spatial','adamw002'),
         ('spatial_reciprocal','spatial','reciprocal'),('spatial_exp002','spatial','exponential'),
         ('spatial_exp0','spatial','exponential_zero'),('only_nrdf','nrdf_only',None),
         ('direct_reciprocal','direct_nrdf','reciprocal'),
         ('direct_exp002','direct_nrdf','exponential'),('direct_exp0','direct_nrdf','exponential_zero')]
SEEDS=(100,101)
SOURCE_FREE_METHODS=[('baseline','baseline',None), ('only_nrdf','nrdf_only',None),
                     ('nrdf_readout','projection_nrdf','adamw002')]
WINDOW_METHODS=(('spatial_adamw','spatial','adamw002'), ('direct_reciprocal','direct_nrdf','reciprocal'))
WINDOW_ENDS=(50,100)
WINDOW_INTERVALS=(1,2)
WINDOW_VARIANTS=tuple((end, interval) for interval in WINDOW_INTERVALS for end in WINDOW_ENDS) + ((100,5),)
# Dose study (2026-11): how strongly and how often Direct NRDF must act to survive denoising.
# label: (engine method, Spatial schedule, guided sampling steps, Direct inner steps, visible-only Spatial support)
EVERY5=tuple(range(5,51,5))
DOSE_GROUPS={
    'C0_visible_spatial':      ('spatial',        'reciprocal', EVERY5,            1, True),
    'C1_direct_every5':        ('direct_nrdf',    'reciprocal', EVERY5,            1, True),
    'C2a_direct_each_5to50':   ('direct_nrdf',    'reciprocal', tuple(range(5,51)),1, True),
    'C2b_direct_each_1to50':   ('direct_nrdf',    'reciprocal', tuple(range(1,51)),1, True),
    'C3_direct_every5_inner4': ('direct_nrdf',    'reciprocal', EVERY5,            4, True),
    'C4_nrdf2d_each_5to50':    ('projection_nrdf','reciprocal', tuple(range(5,51)),1, False),
}
# HybrIK + NRDF teacher is recorded at these steps in every group (log only where no guidance computes it).
DOSE_PROBE_STEPS=EVERY5
WASHOUT_GROUPS={
    'B0_sdxl_baseline': ('baseline', None, (), 1, False),
    'W1_direct_every5': DOSE_GROUPS['C1_direct_every5'],
    'W3_direct_every5_inner4': DOSE_GROUPS['C3_direct_every5_inner4'],
}
FROZEN_GROUPS={
    'B0_sdxl_baseline': WASHOUT_GROUPS['B0_sdxl_baseline'],
    'T1_moving_direct': DOSE_GROUPS['C1_direct_every5'],
    'T2_frozen_direct': DOSE_GROUPS['C1_direct_every5'],
    'T3_frozen_openpose_spatial': DOSE_GROUPS['C1_direct_every5'],
}
FRONT=(1,2,4,7,11,16,22,29,37,46)
T4_GROUPS={
    'T1h_moving_direct': DOSE_GROUPS['C1_direct_every5'],
    'T1h_front': ('direct_nrdf','reciprocal',FRONT,1,True),
    'T2h_frozen_direct': DOSE_GROUPS['C1_direct_every5'],
    'T4a_fixed_every5': ('spatial','reciprocal',EVERY5,1,False),
    'T4b_fixed_front': ('spatial','reciprocal',FRONT,1,False),
    'T4c_fixed_front_blur': ('spatial','reciprocal',FRONT,1,False),
}
ROBUST_SPATIAL=dict(method='spatial',schedule='reciprocal',guided_steps=EVERY5,
    teacher_source='input',moving_spatial=False,direct_gate=None)
ROBUST_DIRECT=dict(ROBUST_SPATIAL,method='direct_nrdf')
T4_PROJECTION_GROUP='T4p_fixed_projection'
H3_PROJECTION_GROUP='H3p_moving_projection'
PROJECTION_GROUPS=(T4_PROJECTION_GROUP,H3_PROJECTION_GROUP)
TEACHER_TARGET_GROUPS={'T4r':'hybrik_raw','T4m':'b0_median','T4h':'humr_mode','T4d':'dposer_medoid'}
T4M_NRDF_GROUPS={'T4mn1':'b0_nrdf_then_median','T4mn2':'b0_median_then_nrdf'}
T4M_INPUT_GROUPS={'T4mi':'b0_input_median','T4min1':'b0_input_nrdf_then_median',
                  'T4min2':'b0_input_median_then_nrdf'}
T4M_TARGET_GROUPS={**T4M_NRDF_GROUPS,**T4M_INPUT_GROUPS}
H3M5_GROUP='H3m5'
H3M5_SOURCE='preview_window'
T4M_GROUP_SETS=(tuple(T4M_NRDF_GROUPS),tuple(T4M_TARGET_GROUPS),(*T4M_TARGET_GROUPS,H3M5_GROUP))
RASTER_TARGET_GROUPS={**TEACHER_TARGET_GROUPS,**T4M_TARGET_GROUPS}
RASTER_ONLY_SOURCES=frozenset(RASTER_TARGET_GROUPS.values())
HIDDEN_NRDF_GROUPS={
    f'{prefix}{rule}':dict(ROBUST_DIRECT,moving_spatial=True,flow=flow,teacher_rule=f'r{rule}')
    for prefix,flow in (('P','parallel'),('S','sequential')) for rule in range(3)
}
ROBUST_HYBRIK_GROUPS={
    'F3_tta_start': dict(ROBUST_SPATIAL,teacher_source='tta_start'),
    'F4_consensus_anchor': dict(ROBUST_SPATIAL,teacher_source='consensus_anchor'),
    'F34_tta_anchor': dict(ROBUST_SPATIAL,teacher_source='robust'),
    'D0_t4a_direct': ROBUST_DIRECT,
    'D2_t4a_gated_direct': dict(ROBUST_DIRECT,direct_gate='t4_input_visible'),
    'H3_t4a_moving_nrdf': dict(ROBUST_SPATIAL,moving_spatial=True),
    T4_PROJECTION_GROUP: dict(ROBUST_SPATIAL,teacher_source='projection'),
    H3_PROJECTION_GROUP: dict(ROBUST_SPATIAL,teacher_source='projection',moving_spatial=True),
    H3M5_GROUP: dict(ROBUST_SPATIAL,teacher_source=H3M5_SOURCE,moving_spatial=True),
    **{label:dict(ROBUST_SPATIAL,teacher_source=source) for label,source in RASTER_TARGET_GROUPS.items()},
    **HIDDEN_NRDF_GROUPS,
}
DEFAULT_ROBUST_GROUPS=tuple(label for label in ROBUST_HYBRIK_GROUPS
                            if label not in PROJECTION_GROUPS and label not in RASTER_TARGET_GROUPS
                            and label!=H3M5_GROUP and label not in HIDDEN_NRDF_GROUPS)
DEPTH_READOUT_R1_GROUPS={
    'Z0_depth_only': (False, 1.),
    'Z1_pose_depth': (True, 1.),
    'Z4_pose_depth_x4': (True, 4.),
}
DEPTH_READOUT_NORMALIZED_GROUPS={
    'Z1n_pose_depth_norm': (True, 1.),
    'Z4n_pose_depth_norm_x4': (True, 4.),
}
DEPTH_READOUT_GROUPS={**DEPTH_READOUT_R1_GROUPS,**DEPTH_READOUT_NORMALIZED_GROUPS}
DEPTH_DIRECT_GROUPS={
    'ZD1n_seq': 'direct_nrdf',
    'ZD1n_joint': 'direct_nrdf',
    'ZM1n_moving': 'spatial',
    'B0_readout': 'baseline',
}
KEYPOINT_GROUP='B0_keypoint'
KEYPOINT_STEPS=tuple(range(5,101,5))
OFFICIAL_RG_GROUPS={
    # The official window uses zero-based indices. The runner uses one-based steps.
    'O1_t4a_official': dict(schedule='official_adamw', steps=tuple(range(1,51)), depth=False, repeats=1),
    'O1s_t4a_official_skip5': dict(schedule='official_adamw', steps=tuple(range(6,51)), depth=False, repeats=1),
    'O2_z1n_official': dict(schedule='official_adamw', steps=tuple(range(1,51)), depth=True, repeats=1),
    'U1_t4a_recur3': dict(schedule='reciprocal', steps=EVERY5, depth=False, repeats=3),
    'U2_z1n_recur3': dict(schedule='reciprocal', steps=EVERY5, depth=True, repeats=3),
}
SPLIT_SPATIAL_GROUPS={
    'V1_split_l1': ('spatial','reciprocal',FRONT,1,False),
    'V2_split_l4': ('spatial','reciprocal',FRONT,1,False),
    'V3_direct_front_fullvis': ('direct_nrdf','reciprocal',FRONT,1,True),
    'V4_frozen_direct_fullvis': ('direct_nrdf','reciprocal',EVERY5,1,True),
}
SPLIT_SPATIAL_HIDDEN_WEIGHTS=dict(V1_split_l1=1.,V2_split_l4=4.,V3_direct_front_fullvis=0.,V4_frozen_direct_fullvis=0.)
READOUT_OCCLUDED_GROUPS={
    'R1_readout_occluded': dict(method='spatial',schedule='reciprocal',steps=FRONT),
    'R1b_b0final': dict(method='spatial',schedule='reciprocal',steps=FRONT,teacher_source='b0_final'),
    'R2_readout_occluded_direct': dict(method='direct_nrdf',schedule='reciprocal',steps=FRONT),
    'R2b_b0final': dict(method='direct_nrdf',schedule='reciprocal',steps=FRONT,teacher_source='b0_final'),
    'D1_direct_only': dict(method='nrdf_only',schedule=None,steps=FRONT),
    'D1b_b0final': dict(method='nrdf_only',schedule=None,steps=FRONT,teacher_source='b0_final'),
}
T4_TEACHER_SOURCES=('input','b0_final','b0_step20')


def render_projection_target(input_metadata, output_png):
    import numpy as np
    from PIL import Image
    from hybrik_service import render_pose
    from t4_geometry import normalized

    original=json.loads(input_metadata.read_text(encoding='utf-8'))
    points=original['teacher_points_px']
    if len(points)!=18 or any(
            point is not None and (len(point)!=2 or not np.isfinite(point).all())
            for point in points):
        raise ValueError('Invalid input teacher OpenPose18 projection: '+str(input_metadata))
    Image.fromarray(np.rint(render_pose(points)*255).astype(np.uint8)).save(output_png)
    metadata=dict(original,source='projection',points_px=points,points=normalized(points),
        source_step=0,assembly=None,input_target_json_sha256=sha(input_metadata),
        raster_sha256=sha(output_png))
    metadata.pop('angle_to_source',None)
    output_png.with_suffix('.json').write_text(json.dumps(metadata,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def stage_robust_targets(directory,inputs,groups):
    manifest=json.loads((directory/'prepare_complete.json').read_text(encoding='utf-8'))
    expected=manifest['t4a_target_sha256']
    files={}
    sources={group['teacher_source'] for group in groups}
    if 'projection' in sources:sources.add('input')
    raster_sources=sources & RASTER_ONLY_SOURCES
    for folder, recipes in (('teacher_targets',TEACHER_TARGET_GROUPS),('t4m_nrdf',T4M_TARGET_GROUPS)):
        selected=raster_sources & set(recipes.values())
        if not selected:continue
        prepared=directory/folder
        inventory=json.loads((prepared/'complete.json').read_text(encoding='utf-8'))['sha256']
        for source in sorted(selected):
            for seed in SEEDS:
                png=inputs/f't4_target_{source}_seed{seed}.png'
                for copy in (png,png.with_suffix('.json')):
                    original=prepared/f'seed{seed}'/f'target_{source}{copy.suffix}'
                    shutil.copyfile(original,copy)
                    if sha(copy)!=inventory[original.relative_to(prepared).as_posix()]:
                        raise ValueError('Copied fixed raster differs from preparation: '+str(original))
                files[source,seed]=(png,None)
    for source in sorted(sources-{'projection',H3M5_SOURCE}-raster_sources):
        for seed in SEEDS:
            folder=directory/f'seed{seed}'
            png=inputs/f't4_target_{source}_seed{seed}.png'
            teacher=inputs/f'teacher_{source}_seed{seed}.npz'
            for original,copy in ((folder/f'target_{source}.png',png),
                                  (folder/f'target_{source}.json',png.with_suffix('.json')),
                                  (folder/f'teacher_{source}.npz',teacher)):
                shutil.copyfile(original,copy)
                key=original.relative_to(directory).as_posix()
                if sha(copy)!=manifest['sha256'][key]:
                    raise ValueError('Copied robust teacher differs from preparation: '+key)
            if source=='input' and sha(png)!=expected[str(seed)]:
                raise ValueError('Step-zero input raster differs from historical T4a: '+str(png))
            files[source,seed]=(png,teacher)
    if 'projection' in sources:
        for seed in SEEDS:
            input_png,teacher=files['input',seed]
            png=inputs/f't4_target_projection_seed{seed}.png'
            render_projection_target(input_png.with_suffix('.json'),png)
            files['projection',seed]=(png,teacher)
    return files,expected


def robust_group_protocol(label,files,window_bones=None):
    group=ROBUST_HYBRIK_GROUPS[label]
    source=group['teacher_source']
    if label==H3M5_GROUP:
        from geometry import LANDMARKS
        from rotation_window import METHOD,WINDOW_SIZE
        mapping={op:smpl for smpl,op in LANDMARKS}
        joints=sorted({mapping[child] for _,child in window_bones})
        return dict(group,guided_steps=list(group['guided_steps']),
            initial_target_sha256={str(seed):None for seed in SEEDS},
            rotation_window=dict(size=WINDOW_SIZE,method=METHOD,smpl_joint_indices=joints,
                                 masked_bones=window_bones,observation_last_step=EVERY5[-1]))
    protocol=dict(group,guided_steps=list(group['guided_steps']),
        initial_target_sha256={str(seed):sha(files[source,seed][0]) for seed in SEEDS})
    if source in RASTER_ONLY_SOURCES:
        protocol['teacher_json_sha256']={str(seed):sha(files[source,seed][0].with_suffix('.json')) for seed in SEEDS}
    else:
        protocol['teacher_npz_sha256']={str(seed):sha(files[source,seed][1]) for seed in SEEDS}
    return protocol


def robust_teacher_identity(group,seed):
    if group['teacher_source']==H3M5_SOURCE:
        return {'rotation_window':group['rotation_window']}
    key='teacher_json_sha256' if group['teacher_source'] in RASTER_ONLY_SOURCES else 'teacher_npz_sha256'
    return {key:group[key][str(seed)]}


def configure_robust_hybrik(ctrl,group,files,seed,single,consensus):
    import numpy as np
    import torch
    from PIL import Image

    if group['teacher_source']==H3M5_SOURCE:
        ctrl.target=torch.full_like(ctrl.target,-.5)
        ctrl.spatial_support=None
        ctrl.spatial_blur_sigma=0.
        ctrl.fixed_spatial_target=False
        ctrl.robust_visible_points=(single,consensus)
        ctrl.robust_direct_gate=False
        ctrl.moving_spatial_target_hashes=[]
        ctrl.moving_spatial_window=group['rotation_window']
        return None
    png,teacher_path=files[group['teacher_source'],seed]
    metadata=json.loads(png.with_suffix('.json').read_text(encoding='utf-8'))
    raster_sha=sha(png)
    raster_only=group['teacher_source'] in RASTER_ONLY_SOURCES
    identity=robust_teacher_identity(group,seed)
    if (metadata['source']!=group['teacher_source'] or metadata['seed']!=seed or
            metadata['raster_sha256']!=raster_sha or group['initial_target_sha256'][str(seed)]!=raster_sha or
            next(iter(identity.values()))!=sha(png.with_suffix('.json') if raster_only else teacher_path)):
        raise ValueError('Robust teacher differs from protocol: '+str(png))
    with Image.open(png) as image:
        pixels=np.asarray(image.convert('RGB'),np.float32)/255
    if pixels.shape!=(128,128,3):raise ValueError('Fixed target must be a 128-grid RGB raster')
    ctrl.target=torch.from_numpy(pixels.transpose(2,0,1)[None]-.5).to(ctrl.target)
    ctrl.spatial_support=None
    ctrl.spatial_blur_sigma=0.
    ctrl.fixed_spatial_target=not group['moving_spatial']
    ctrl.robust_visible_points=(single,consensus)
    ctrl.robust_direct_gate=group['direct_gate'] is not None
    if group['moving_spatial']:
        ctrl.moving_spatial_target_hashes=[dict(step=0,source_step=0,sha256=raster_sha)]
        if group['teacher_source']=='projection':ctrl.moving_spatial_projection=True
    elif raster_only:
        if group['method']!='spatial' or group['direct_gate'] is not None or group['moving_spatial']:
            raise ValueError('Prepared teacher rasters require fixed Spatial guidance')
        ctrl.fixed_raster_only=True
    else:
        teacher=dict(metadata['teacher'],source_step=0,accepted_teacher_steps=0)
        ctrl.set_input_teacher(teacher_path,teacher,rotation_indices=list(range(21)))
    return png


def readout_occluded_teacher_sources(groups,default):
    sources={label:READOUT_OCCLUDED_GROUPS[label].get('teacher_source',default) for label in groups}
    if any(source not in T4_TEACHER_SOURCES for source in sources.values()):
        raise ValueError('Invalid occluded readout teacher source: '+str(sources))
    return sources


def required_readout_occluded_sources(sources):
    required=set(sources.values())
    if any(READOUT_OCCLUDED_GROUPS[label]['method'] in ('direct_nrdf','nrdf_only') for label in sources):
        required.add('input')  # The input pose defines the occluded rotations for both Direct teachers.
    return sorted(required)


def stage_readout_occluded_targets(directory,inputs,sources):
    files={}
    for source in required_readout_occluded_sources(sources):
        for seed in SEEDS:
            folder=directory/f'seed{seed}'
            png=inputs/f't4_target_{source}_seed{seed}.png'
            teacher=inputs/f'teacher_{source}_seed{seed}.npz'
            for original,copy in ((folder/f'target_{source}.png',png),
                                  (folder/f'target_{source}.json',png.with_suffix('.json')),
                                  (folder/f'teacher_{source}.npz',teacher)):
                shutil.copyfile(original,copy)
                if sha(original)!=sha(copy):raise ValueError('Copied T4 teacher file differs: '+str(original))
            files[source,seed]=(png,teacher)
    return files


def configure_readout_occluded(ctrl,files,source,seed,hidden):
    import numpy as np
    import torch
    from PIL import Image

    ctrl.readout_occluded_study=True
    ctrl.probe_steps=set(EVERY5)
    ctrl.record_hybrik_steps=True
    fixed_png,teacher_npz=files[source,seed]
    metadata=json.loads(fixed_png.with_suffix('.json').read_text(encoding='utf-8'))
    if (metadata['source']!=source or metadata['seed']!=seed or metadata['raster_sha256']!=sha(fixed_png)):
        raise ValueError('Fixed teacher metadata differs from selected source: '+str(fixed_png))
    prepared_teacher=metadata['teacher']
    teacher=dict(source_step=0,accepted_teacher_steps=0,
        raw_before=prepared_teacher['raw_before'],raw_after=prepared_teacher['raw_after'])
    rotation_reference=files['input',seed][1] if source!='input' and ctrl.method in ('direct_nrdf','nrdf_only') else None
    ctrl.set_input_teacher(teacher_npz,teacher,rotation_reference=rotation_reference)
    if ctrl.method!='nrdf_only':
        with Image.open(fixed_png) as image:
            pixels=np.asarray(image.convert('RGB'),np.float32)/255
        if pixels.shape!=(128,128,3):raise ValueError('Fixed target must be a 128-grid RGB raster')
        raster=torch.from_numpy(pixels.transpose(2,0,1)[None]-.5).to(ctrl.target)
        ctrl.target=torch.where(hidden,raster,ctrl.target)
        ctrl.spatial_support=hidden
        ctrl.fixed_spatial_target=True
    return fixed_png

def validate_guidance_steps(text):
    steps=tuple(int(s.strip()) for s in text.split(','))
    if not steps or steps!=tuple(sorted(set(steps))) or not all(1<=s<=100 for s in steps):
        raise ValueError('Guidance steps must be unique, increasing integers in 1..100')
    return steps


def guidance_plan(reference_case, oracle=False):
    if not oracle:
        return SOURCE_FREE_METHODS, {label: DEFAULT_GUIDANCE_STEPS if method != 'baseline' else ()
                                    for label, method, _ in SOURCE_FREE_METHODS}
    if reference_case is None:
        return METHODS, {label: DEFAULT_GUIDANCE_STEPS if method != 'baseline' else ()
                         for label, method, _ in METHODS}
    methods, steps = [], {}
    for label, method, schedule in WINDOW_METHODS:
        for end, interval in WINDOW_VARIANTS:
            variant = f'{label}_{end}_every{interval}'
            methods.append((variant, method, schedule))
            steps[variant] = tuple(range(interval, end + 1, interval))
    return methods, steps

def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def tensor_sha(value):return hashlib.sha256(value.detach().contiguous().cpu().numpy().tobytes()).hexdigest()


def baseline_host(protocol):
    if protocol.get('host_alias') in ('ws1auto','ws2auto'):
        return protocol['host_alias']
    # B0 predates explicit host metadata. Its archived snapshot path identifies the host.
    snapshot=protocol['model']['snapshot']
    if snapshot.startswith('/home/haohong/.cache/huggingface/hub/'):return 'ws1auto'
    if snapshot.startswith('/mnt/seagate10tb/haohong/'):return 'ws2auto'
    return None


def validate_keypoint_reference(folder, case):
    protocol=json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
    if (protocol['case']!=case or baseline_host(protocol)!='ws2auto'
            or protocol['depth_direct_study']['groups']['B0_readout']['method']!='baseline'):
        raise ValueError('Expected the ws2 B0_readout reference for '+case)
    records={}
    for seed in SEEDS:
        tag=f'B0_readout_seed{seed}'
        run=folder/'runs'/tag
        record=json.loads((run/'complete.json').read_text(encoding='utf-8'))
        if ((record['case'],record['tag'],record['label'],record['seed'],record['method'],record['steps'])
                !=(case,tag,'B0_readout',seed,'baseline',100) or record['active_guidance_steps']
                or any(record['observed'][key] for key in ('spatial_updates','direct_updates'))
                or sha(run/'final_composited.png')!=record['final_sha256']):
            raise ValueError('Invalid ws2 B0_readout reference: '+tag)
        records[seed]=record
    return protocol,records


def check_baseline_prefix(step, current_png, reference_png, latent, eps, reference_npz, capture_npz,
                          *, initial_sha256, cross_host, current_host, reference_host):
    import numpy as np
    from PIL import Image

    current_sha=sha(current_png)
    reference_sha=sha(reference_png)
    identical=current_sha==reference_sha
    if not cross_host and not identical:
        raise RuntimeError(f'T4 unguided B0 prefix differs at step {step}')
    result=dict(step=step,identical=identical,current_host=current_host,baseline_host=reference_host,
                cross_host=cross_host,latent_max_abs_diff=None,eps_max_abs_diff=None)
    actual=dict(latent=latent.detach().cpu().numpy(),eps=eps.detach().cpu().numpy())
    if cross_host:
        with Image.open(current_png) as current, Image.open(reference_png) as reference:
            delta=np.asarray(current.convert('RGB'),dtype=np.int16)-np.asarray(reference.convert('RGB'),dtype=np.int16)
        result['rgb_max_abs_diff']=int(np.abs(delta).max())
    if reference_npz.is_file():
        with np.load(reference_npz,allow_pickle=False) as reference:
            if (reference['raw_sha256'].item()!=reference_sha or reference['initial_sha256'].item()!=initial_sha256
                    or reference['host_alias'].item()!=reference_host):
                raise ValueError(f'B0 prefix tensor provenance differs at step {step}')
            for name,value in actual.items():
                expected=reference[name]
                if value.shape!=expected.shape or value.dtype!=expected.dtype or not np.isfinite(expected).all():
                    raise ValueError(f'Invalid B0 prefix reference tensor {name} at step {step}')
                result[name+'_max_abs_diff']=float(np.abs(value.astype(np.float64)-expected).max())
                if not cross_host and value.tobytes()!=expected.tobytes():
                    raise RuntimeError(f'T4 unguided B0 prefix {name} differs at step {step}')
        result['tensor_reference']='same-host unguided replay matched to archived B0 PNG'
    else:
        result['tensor_reference']='unavailable: archived B0 did not record prefix latent/eps'
    if not capture_npz.is_file():
        capture_npz.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(capture_npz,**actual,raw_sha256=current_sha,
                            initial_sha256=initial_sha256,host_alias=current_host or '')
    return result


def direct_prefix_snapshot(ctrl, step, moved, eps):
    """Capture the tensors passed to Euler and the teachers observed at this step."""
    snapshot=dict(latent=moved.detach().cpu().numpy(),eps=eps.detach().cpu().numpy(),
                  teacher_qtarget=ctrl.hybrik_steps[-1]['qtarget'])
    if ctrl.nrdf_guidance_steps[-1:]==[step]:
        snapshot['direct_teacher_qtarget']=ctrl.targets[-1]['qtarget']
    return snapshot


def measure_direct_prefix(step, snapshot, reference_path, png_identical):
    """Report drift against the moving teacher run without gating generation on equality."""
    result=dict(step=step,identical=png_identical,latent_max_abs_diff=None,eps_max_abs_diff=None,
                teacher_max_joint_angle_deg=None,direct_teacher_max_joint_angle_deg=None)
    if not reference_path.is_file():
        result['tensor_reference']='unavailable: moving Direct run did not save a prefix snapshot'
        return result

    import numpy as np
    from geometry import qangles

    with np.load(reference_path,allow_pickle=False) as reference:
        for name in ('latent','eps'):
            result[name+'_max_abs_diff']=float(np.abs(snapshot[name].astype(np.float64)-reference[name]).max())
        for name in ('teacher','direct_teacher'):
            key=name+'_qtarget'
            if key in snapshot and key in reference:
                result[name+'_max_joint_angle_deg']=float(qangles(snapshot[key],reference[key]).max())
    result['tensor_reference']='T1h_moving_direct, same seed and step'
    return result


def assert_nrdf_guidance(method, active_steps, observed, *, input_teacher=False):
    expected=list(active_steps) if method in ('direct_nrdf','nrdf_only','projection_nrdf','readout_nrdf_3d') else []
    assert observed['nrdf_guidance_steps']==expected, (observed['nrdf_guidance_steps'],expected)
    assert observed['nrdf_teacher_calls']==(0 if input_teacher else len(expected))


def select_reference_tensors(values, reference, *, use_reference=False):
    """Pin cross-host inputs to saved tensors; retain exact legacy validation."""
    import torch
    selected={};differences={}
    for key,value in values.items():
        expected=reference[key]
        if not use_reference:
            torch.testing.assert_close(value.cpu(),expected,rtol=0,atol=0)
            continue
        if value.shape!=expected.shape or value.dtype!=expected.dtype:
            raise ValueError(f'Reference tensor shape/dtype mismatch: {key}')
        actual=value.detach().cpu()
        if not bool(torch.isfinite(actual).all() and torch.isfinite(expected).all()):
            raise ValueError(f'Nonfinite reference comparison: {key}')
        differences[key]=float((actual.double()-expected.double()).abs().max())
        selected[key]=expected.to(device=value.device)
    return (selected,differences) if use_reference else (values,{})


def prepare_package(case_directory, oracle):
    package = ROOT / 'package'
    shutil.copytree(PROJECT / 'runtime', package, ignore=shutil.ignore_patterns('__pycache__'))
    (package / 'inputs').mkdir()
    inputs = ['available_rgb.png', 'mask.png']
    if oracle:
        inputs.extend(('target_pose.png', 'source_openpose.json'))
    for name in inputs:
        shutil.copyfile(case_directory / 'inputs' / name, package / 'inputs' / name)
    reference = json.loads((case_directory / 'reference.json').read_text(encoding='utf-8'))
    if not oracle:
        reference = {key: reference[key] for key in ('case', 'spatial_sha256', 'nrdf_sha256', 'hybrik_asset_sha256')}
    dump(package / 'reference.json', reference)
    shutil.copyfile(PROJECT / 'case_eval.py', ROOT / 'case_eval.py')
    return package


def restore_completed_run(previous, output, tag, expected):
    marker = previous / 'runs' / tag / 'complete.json'
    if not marker.is_file():
        return None
    record = json.loads(marker.read_text(encoding='utf-8'))
    if any(record.get(key) != value for key, value in expected.items()):
        raise ValueError(f'Completed run {tag} differs from the requested experiment')
    if sha(marker.parent / 'final_composited.png') != record['final_sha256']:
        raise ValueError(f'Completed run {tag} has a changed final image')
    frames = previous / 'frames' / tag
    if [row['step'] for row in json.loads((frames / 'manifest.json').read_text())] != list(range(1, 101)):
        raise ValueError(f'Completed run {tag} has an incomplete frame manifest')
    if not (previous / 'observations' / tag / 'complete.json').is_file():
        raise ValueError(f'Completed run {tag} has no observation record')
    for name in ('runs', 'frames', 'observations'):
        shutil.copytree(previous / name / tag, output / name / tag, copy_function=os.link)
    return record


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path, help='Local model and device configuration')
    parser.add_argument('--case-dir', required=True, type=Path, help='Case reference.json and inputs directory')
    parser.add_argument('--output', required=True, type=Path, help='A new output directory')
    parser.add_argument('--finite-difference', action='store_true', help='Check the first Direct gradient')
    parser.add_argument('--pose-python', default=sys.executable, help='Python with the cached CPU OpenPose installation')
    parser.add_argument('--oracle-reproduction', action='store_true', help='Explicitly reproduce historical full-source-skeleton experiments')
    parser.add_argument('--reference-conditioning', type=Path, help='Optional prior NPZ for exact conditioning parity')
    parser.add_argument('--reference-noise', type=Path, help='Optional prior NPZ with seed 100 under key B or 100')
    parser.add_argument('--noise-fields', type=Path, help='Optional paired NPZ with initial noise for seeds 100 and 101')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--collect-readout-3d', action='store_true', help='Collect features and HybrIK labels on one training image')
    mode.add_argument('--readout-3d-checkpoint', type=Path, help='Add 3D readout guidance with this trained head')
    mode.add_argument('--visible-direct-study', action='store_true', help='Compare visible Spatial AdamW and reciprocal RMS before Direct NRDF')
    mode.add_argument('--fixed-shape-study', action='store_true', help='Use visible Spatial RMS and fix the teacher SMPL shape from the masked RGB')
    mode.add_argument('--dose-study', action='store_true', help='Guidance frequency / inner-step / 2D-path study (groups C0-C4)')
    mode.add_argument('--washout-study', action='store_true', help='Direct retention with independent deterministic Euler controls')
    mode.add_argument('--frozen-teacher-study', action='store_true', help='Freeze pre-update step-20 teacher; compare Direct and OpenPose Spatial')
    mode.add_argument('--t4-study', action='store_true', help='HybrIK visible anchors and precomputed fixed Spatial teachers')
    mode.add_argument('--robust-hybrik-study',action='store_true',help='Consensus teacher and gated Direct')
    parser.add_argument('--robust-hybrik-groups',default=','.join(DEFAULT_ROBUST_GROUPS))
    mode.add_argument('--depth-readout-study',action='store_true',help='T4a with fixed SMPL depth guidance')
    mode.add_argument('--depth-direct-study',action='store_true',help='Z1n variants and unguided readout probe')
    parser.add_argument('--depth-readout-groups',help='Comma-separated groups for the selected depth study')
    parser.add_argument('--depth-head',type=Path,help='Official SDXL Spatial MiDaS checkpoint')
    parser.add_argument('--b0-readout-reference',type=Path,help='Archived ws2 B0_readout case for the keypoint probe')
    mode.add_argument('--official-rg-study',action='store_true',help='Masked official AdamW and Euler self-recurrence')
    parser.add_argument('--official-rg-groups',default=','.join(OFFICIAL_RG_GROUPS))
    mode.add_argument('--split-spatial-study', action='store_true', help='Full visible region and independently weighted hidden Spatial')
    mode.add_argument('--readout-occluded-study',action='store_true',help='Occluded readout and/or Direct toward a prepared T4 teacher')
    parser.add_argument('--readout-occluded-groups',default=','.join(READOUT_OCCLUDED_GROUPS))
    parser.add_argument('--split-spatial-groups',default=','.join(SPLIT_SPATIAL_GROUPS))
    parser.add_argument('--visible-support',choices=('skeleton_strokes','full_outside_mask'),default=None)
    parser.add_argument('--t4-groups',default=','.join(T4_GROUPS))
    parser.add_argument('--visible-pose-file',type=Path,help='Prepared visible anchors; default: CPU OpenPose visible_pose.json')
    parser.add_argument('--fixed-target-dir',type=Path,help='Contains seed100/target_SOURCE.json/.png and seed101/...')
    parser.add_argument('--t4-teacher-source',choices=T4_TEACHER_SOURCES)
    parser.add_argument('--baseline-case',type=Path,help='Read-only B0 case used for input and unguided-prefix checks')
    parser.add_argument('--guidance-steps',type=validate_guidance_steps,help='Explicit comma-separated steps for T4 study groups')
    parser.add_argument('--spatial-blur-sigma',type=float,help='Override T4c Gaussian sigma on the 128-grid (default 3)')
    parser.add_argument('--frozen-teacher-groups', default='T2_frozen_direct,T3_frozen_openpose_spatial')
    parser.add_argument('--washout-groups', default=','.join(WASHOUT_GROUPS))
    parser.add_argument('--dose-groups', default=','.join(DOSE_GROUPS), help='Comma-separated subset of: '+', '.join(DOSE_GROUPS))
    parser.add_argument('--fixed-shape-control', action='store_true', help='Include a matched per-preview shape control')
    parser.add_argument('--reuse-fixed-shape-runs', type=Path, help='Reuse completed trajectories from an interrupted fixed-shape case')
    parser.add_argument('--readout-3d-only', action='store_true', help='Run only the new 3D readout trajectories')
    parser.add_argument('--guidance-window-study-from', type=Path, metavar='REFERENCE_CASE',
                        help='Compare 50/100-step guidance windows with 1-, 2-, and 5-step update intervals using frozen inputs')
    return parser.parse_args()


def main(*, configure_controller=None, allow_hidden_subset=False):
    global ROOT
    args = arguments()
    study_reference = args.guidance_window_study_from
    if args.fixed_shape_control and not args.fixed_shape_study:
        raise SystemExit('--fixed-shape-control requires --fixed-shape-study.')
    previous = args.reuse_fixed_shape_runs
    if previous and (not args.fixed_shape_study or args.finite_difference):
        raise SystemExit('--reuse-fixed-shape-runs requires a fixed-shape study without a new finite difference check.')
    if args.readout_3d_only and args.readout_3d_checkpoint is None:
        raise SystemExit('--readout-3d-only requires a trained checkpoint.')
    if study_reference is not None and not args.oracle_reproduction:
        raise SystemExit('The historical guidance-window study requires --oracle-reproduction.')
    methods, guidance_steps = guidance_plan(study_reference, args.oracle_reproduction)
    t4={};split_spatial={}
    if args.visible_support is not None and not args.split_spatial_study:
        raise SystemExit('--visible-support requires --split-spatial-study')
    if args.split_spatial_study:
        if args.visible_support not in (None,'full_outside_mask'):
            raise SystemExit('SPLIT_SPATIAL requires full_outside_mask')
        if args.guidance_steps is not None or args.spatial_blur_sigma is not None:
            raise SystemExit('Split Spatial uses prescribed group schedules and unblurred MSE')
        if args.t4_teacher_source!='input':raise SystemExit('SPLIT_SPATIAL reuses the input teacher')
    if args.t4_study or args.split_spatial_study:
        if args.oracle_reproduction or study_reference is not None:
            raise SystemExit(('SPLIT_SPATIAL' if args.split_spatial_study else 'T4')+' uses only the masked input')
        group_table=SPLIT_SPATIAL_GROUPS if args.split_spatial_study else T4_GROUPS
        selected=[s.strip() for s in (args.split_spatial_groups if args.split_spatial_study else args.t4_groups).split(',')]
        if len(set(selected))!=len(selected) or any(s not in group_table for s in selected):
            raise SystemExit('Invalid --split-spatial-groups' if args.split_spatial_study else 'Invalid --t4-groups')
        if not all((args.visible_pose_file,args.fixed_target_dir,args.t4_teacher_source,args.baseline_case)):
            raise SystemExit(('SPLIT_SPATIAL' if args.split_spatial_study else 'T4')+' requires prepared visible pose, fixed targets, selected teacher source and B0 case')
        if args.spatial_blur_sigma is not None and (not __import__('math').isfinite(args.spatial_blur_sigma) or args.spatial_blur_sigma<0):
            raise SystemExit('Blur sigma must be finite and nonnegative')
        selected_groups={s:group_table[s] for s in group_table if s in selected}
        if args.split_spatial_study:split_spatial=selected_groups
        else:t4=selected_groups
        methods=[(s,c[0],c[1]) for s,c in selected_groups.items()]
        guidance_steps={s:args.guidance_steps or c[2] for s,c in selected_groups.items()}
    elif args.guidance_steps is not None or args.spatial_blur_sigma is not None:
        raise SystemExit('Explicit steps/blur options require --t4-study')
    depth_direct=args.depth_direct_study
    depth_study=args.depth_readout_study or depth_direct
    keypoint_study=depth_direct and args.depth_readout_groups==KEYPOINT_GROUP
    if keypoint_study and args.b0_readout_reference is None:
        raise SystemExit('B0_keypoint requires --b0-readout-reference')
    if args.b0_readout_reference is not None and not keypoint_study:
        raise SystemExit('--b0-readout-reference requires the B0_keypoint group')
    depth_groups={}
    if depth_study:
        if args.oracle_reproduction or not all((args.visible_pose_file,args.fixed_target_dir,args.baseline_case,args.depth_head)):
            raise SystemExit('Depth readout requires masked input, fixed T4a targets, B0 case and depth head')
        if args.t4_teacher_source not in (None,'input'):
            raise SystemExit('Depth readout requires the T4a input teacher')
        args.t4_teacher_source='input'
        supported={KEYPOINT_GROUP:'baseline'} if keypoint_study else DEPTH_DIRECT_GROUPS if depth_direct else DEPTH_READOUT_GROUPS
        default_groups=DEPTH_DIRECT_GROUPS if depth_direct else DEPTH_READOUT_R1_GROUPS
        selected=(args.depth_readout_groups.split(',') if args.depth_readout_groups is not None
                  else list(default_groups))
        if len(set(selected))!=len(selected) or any(label not in supported for label in selected):
            raise SystemExit('Invalid --depth-readout-groups')
        method,schedule,steps,_,_=T4_GROUPS['T4a_fixed_every5']
        if depth_direct:
            methods=[(label,supported[label],None if supported[label]=='baseline' else schedule) for label in selected]
            guidance_steps={label:() if method=='baseline' else steps for label,method,_ in methods}
            depth_groups=dict.fromkeys(selected,DEPTH_READOUT_NORMALIZED_GROUPS['Z1n_pose_depth_norm'])
        else:
            methods=[(label,method,schedule) for label in selected]
            guidance_steps={label:steps for label in selected}
            depth_groups={label:DEPTH_READOUT_GROUPS[label] for label in selected}
    official_rg={}
    if args.official_rg_study:
        if args.oracle_reproduction or not all((args.visible_pose_file,args.fixed_target_dir,args.baseline_case)):
            raise SystemExit('Official RG requires masked input, fixed T4a targets and B0 case')
        if args.t4_teacher_source not in (None,'input'):
            raise SystemExit('Official RG requires the T4a input teacher')
        args.t4_teacher_source='input'
        selected=args.official_rg_groups.split(',')
        if len(set(selected))!=len(selected) or any(label not in OFFICIAL_RG_GROUPS for label in selected):
            raise SystemExit('Invalid --official-rg-groups')
        official_rg={label:OFFICIAL_RG_GROUPS[label] for label in selected}
        depth_groups={label:DEPTH_READOUT_NORMALIZED_GROUPS['Z1n_pose_depth_norm']
                      for label,group in official_rg.items() if group['depth']}
        if depth_groups and args.depth_head is None:
            raise SystemExit('Official RG depth groups require --depth-head')
        methods=[(label,'spatial',group['schedule']) for label,group in official_rg.items()]
        guidance_steps={label:group['steps'] for label,group in official_rg.items()}
    robust=args.robust_hybrik_study
    hidden_nrdf=False
    if robust:
        if args.oracle_reproduction or not all((args.visible_pose_file,args.fixed_target_dir,args.baseline_case)):
            raise SystemExit('Robust HybrIK requires masked input, prepared targets and B0 case')
        selected=args.robust_hybrik_groups.split(',')
        if len(set(selected))!=len(selected) or any(label not in ROBUST_HYBRIK_GROUPS for label in selected):
            raise SystemExit('Invalid --robust-hybrik-groups')
        hidden_nrdf=bool(set(selected) & HIDDEN_NRDF_GROUPS.keys())
        if hidden_nrdf and (not set(selected)<=HIDDEN_NRDF_GROUPS.keys() or
                (not allow_hidden_subset and set(selected)!=HIDDEN_NRDF_GROUPS.keys())):
            raise SystemExit('Hidden NRDF requires P0/P1/P2/S0/S1/S2 in a separate study')
        methods=[(label,ROBUST_HYBRIK_GROUPS[label]['method'],ROBUST_HYBRIK_GROUPS[label]['schedule']) for label in selected]
        guidance_steps={label:ROBUST_HYBRIK_GROUPS[label]['guided_steps'] for label in selected}
    readout_occluded={}
    if args.readout_occluded_study:
        if args.oracle_reproduction or study_reference is not None:
            raise SystemExit('Occluded readout uses only the masked input')
        if not all((args.visible_pose_file,args.fixed_target_dir,args.baseline_case)):
            raise SystemExit('Occluded readout requires prepared T4 teachers, HybrIK crop and B0 case')
        selected=[s.strip() for s in args.readout_occluded_groups.split(',')]
        if len(set(selected))!=len(selected) or any(s not in READOUT_OCCLUDED_GROUPS for s in selected):
            raise SystemExit('Invalid --readout-occluded-groups')
        readout_occluded={s:cfg for s,cfg in READOUT_OCCLUDED_GROUPS.items() if s in selected}
        methods=[(s,cfg['method'],cfg['schedule']) for s,cfg in readout_occluded.items()]
        guidance_steps={s:cfg['steps'] for s,cfg in readout_occluded.items()}
        args.t4_teacher_source=args.t4_teacher_source or 'input'
        occluded_sources=readout_occluded_teacher_sources(readout_occluded,args.t4_teacher_source)
    dose = {}
    if args.dose_study:
        if args.oracle_reproduction:
            raise SystemExit('The dose study uses only the masked input.')
        selected = [name.strip() for name in args.dose_groups.split(',') if name.strip()]
        unknown = [name for name in selected if name not in DOSE_GROUPS]
        if unknown or not selected or len(set(selected)) != len(selected):
            raise SystemExit(f'Invalid --dose-groups {args.dose_groups!r}; known: {", ".join(DOSE_GROUPS)}')
        dose = {name: DOSE_GROUPS[name] for name in selected}
        methods = [(name, cfg[0], cfg[1]) for name, cfg in dose.items()]
        guidance_steps = {name: cfg[2] for name, cfg in dose.items()}
    washout = {}
    if args.washout_study:
        if args.oracle_reproduction or study_reference is not None:
            raise SystemExit('The washout study uses only the masked input, without window-study mode.')
        selected = [name.strip() for name in args.washout_groups.split(',') if name.strip()]
        if not selected or len(set(selected)) != len(selected) or any(name not in WASHOUT_GROUPS for name in selected):
            raise SystemExit('Invalid --washout-groups')
        washout = {name: WASHOUT_GROUPS[name] for name in WASHOUT_GROUPS if name in selected}
        methods = [(name, cfg[0], cfg[1]) for name, cfg in washout.items()]
        guidance_steps = {name: cfg[2] for name, cfg in washout.items()}
    frozen = {}
    if args.frozen_teacher_study:
        if args.oracle_reproduction or study_reference is not None:
            raise SystemExit('Frozen teacher study uses the masked input without window-study mode.')
        selected=[name.strip() for name in args.frozen_teacher_groups.split(',') if name.strip()]
        if not selected or len(set(selected))!=len(selected) or any(name not in FROZEN_GROUPS for name in selected):
            raise SystemExit('Invalid --frozen-teacher-groups')
        frozen={name:FROZEN_GROUPS[name] for name in FROZEN_GROUPS if name in selected}
        methods=[(name,cfg[0],cfg[1]) for name,cfg in frozen.items()]
        guidance_steps={name:cfg[2] for name,cfg in frozen.items()}
    prepared=t4 or split_spatial or readout_occluded or robust or depth_study or official_rg
    visible_spatial=args.visible_direct_study or args.fixed_shape_study or args.dose_study or args.washout_study or bool(frozen) or bool(t4 or split_spatial or robust or depth_study or official_rg)
    if visible_spatial and not (args.dose_study or args.washout_study or frozen or prepared):
        if args.oracle_reproduction:
            raise SystemExit('Visible Spatial uses only the masked input.')
        methods = [('visible_direct_adamw', 'direct_nrdf', 'adamw002'),
                   ('visible_direct_reciprocal', 'direct_nrdf', 'reciprocal')]
        if args.fixed_shape_study:
            methods = [('visible_direct_fixed_shape', 'direct_nrdf', 'reciprocal')]
            if args.fixed_shape_control:
                methods.insert(0, ('visible_direct_reciprocal', 'direct_nrdf', 'reciprocal'))
        guidance_steps = {label: DEFAULT_GUIDANCE_STEPS for label, _, _ in methods}
    if args.collect_readout_3d or args.readout_3d_checkpoint:
        if args.oracle_reproduction:
            raise SystemExit('3D readout uses the masked-input-only protocol.')
        if args.readout_3d_checkpoint:
            method_3d = ('nrdf_readout_3d', 'readout_nrdf_3d', None)
            methods = [method_3d] if args.readout_3d_only else [*methods, method_3d]
            if args.readout_3d_only:
                guidance_steps = {}
            guidance_steps['nrdf_readout_3d'] = DEFAULT_GUIDANCE_STEPS
    configuration = args.config.resolve()
    settings = json.loads(configuration.read_text(encoding='utf-8'))

    def local_path(value):
        return str((configuration.parent / Path(value).expanduser()).resolve())

    model_manifest = json.loads((PROJECT / 'model_manifest.json').read_text(encoding='utf-8'))
    sys.path.insert(0,str(PROJECT/'runtime'))
    from select_gpu import load_host_config
    sys.path.pop(0)
    host_path=configuration.parent/'host.json'
    host=load_host_config(configuration.parent,model_manifest['model']['revision'])
    # Inherit this exact batch configuration in copied runtime modules and workers.
    if host_path.is_file():
        os.environ['POSEGUIDANCE_HOST_CONFIG']=str(host_path)
        os.environ.update(host['environment'])
        settings.update({k:host['paths'][k] for k in ('sdxl_snapshot','spatial_head','nrdf_checkpoint')})
        repo=Path(host['paths']['hybrik_repo'])
        settings['hybrik'].update(repo=str(repo),python=str(Path(host['paths']['conda_envs'])/'hybrik/bin/python'),
            config=str(repo/'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
            checkpoint=str(repo/'pretrained_models/hybrik_hrnet.pth'))
    else:
        os.environ.pop('POSEGUIDANCE_HOST_CONFIG',None)
    MODEL = dict(model_manifest['model'], snapshot=local_path(settings['sdxl_snapshot']))
    CONFIG = model_manifest['scheduler']
    HYBRIK_ASSET = {key: local_path(settings['hybrik'][key]) for key in ('repo', 'python', 'config', 'checkpoint')}
    HYBRIK_ASSET['nrdf_checkpoint'] = local_path(settings['nrdf_checkpoint'])
    if args.fixed_shape_study:
        HYBRIK_ASSET['fixed_visible_shape'] = True
    main_gpu = str(settings['main_gpu'])
    WORKER_GPU = str(settings['worker_gpu'])
    if not main_gpu.isdecimal() or not WORKER_GPU.isdecimal():
        raise ValueError('main_gpu and worker_gpu must be CUDA device indices')
    shared_gpu = int(main_gpu) == int(WORKER_GPU)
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
    import numpy as np
    import torch
    from PIL import Image
    from diffusers import AutoPipelineForInpainting, EulerDiscreteScheduler

    sys.path.insert(0, str(PROJECT/'runtime'))
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory, allocation_plan
    sys.path.pop(0)
    try:
        free, total = torch.cuda.mem_get_info(0)
        budget = allocation_plan(free, total, shared=shared_gpu,host_path=host_path)
        torch.cuda.set_per_process_memory_fraction(budget['fraction'], 0)
    except RuntimeError as error:
        can_retry = args.collect_readout_3d or args.readout_3d_checkpoint or args.fixed_shape_study or args.dose_study or args.washout_study or args.frozen_teacher_study or args.t4_study or args.split_spatial_study or args.readout_occluded_study or robust or depth_study or official_rg
        if can_retry and (isinstance(error, InsufficientFreeMemory) or is_memory_error(error)):
            print(f'GPU STARTUP RETRY: {error}', file=sys.stderr, flush=True)
            raise SystemExit(GPU_RETRY_EXIT) from error
        raise
    output.mkdir()
    ROOT = output
    package = prepare_package(case_directory, args.oracle_reproduction)
    dump(ROOT/'discovery.json',dict(selected=HYBRIK_ASSET))
    if args.visible_pose_file:
        shutil.copyfile(args.visible_pose_file,package/'inputs/visible_pose.json')
    elif not args.oracle_reproduction:
        subprocess.run([args.pose_python, str(package / 'visible_pose.py'), str(package / 'inputs')],
                       env=dict(os.environ, CUDA_VISIBLE_DEVICES=''), check=True)
    sys.path.insert(0, str(package))
    from common import read_json,write_json
    from low_memory import cuda_sampling_class
    from sequential_cfg import install as install_cfg
    from model import load_head,forward,fixed_rgb_target
    from engine import Controller
    from spatial_update import install
    from native_runtime import render
    from service_client import Client
    install(Controller)
    dump(ROOT/'memory_plan.json', dict(budget, main_gpu=int(main_gpu), worker_gpu=int(WORKER_GPU)))
    print(f'GPU PLAN: SDXL={main_gpu}, HybrIK={WORKER_GPU}, shared={shared_gpu}, reserve={budget["headroom_bytes"]/2**30:g} GiB', flush=True)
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
    depth_head=load_head(args.depth_head,pipe,shared_hooks=hooks,depth=True) if depth_groups else None
    keypoint_head=None
    if keypoint_study:
        keypoint_head=load_head(Path(host['environment']['POSEGUIDANCE_KEYPOINT_HEAD']).expanduser(),
                                pipe,shared_hooks=hooks,keypoint=True)
    with np.load(local_path(settings['frozen_text_conditions']), allow_pickle=False) as z:
        common={k:torch.from_numpy(z[k].copy()).to('cuda',dtype=torch.float32) for k in ('context','text_embeds','time_ids')}
    image=Image.open(package/'inputs/available_rgb.png').convert('RGB');mask=Image.open(package/'inputs/mask.png').convert('L')
    rgb=np.asarray(image);missing=np.asarray(mask)>127;assert (rgb[missing]==0).all()
    fields={}
    reference_records = None
    if study_reference is None:
        for seed in SEEDS:
            generator=torch.Generator(device='cuda').manual_seed(seed)
            fields[str(seed)]=torch.randn((1,4,128,128),device='cuda',dtype=torch.float32,generator=generator)
        if args.noise_fields:
            with np.load(args.noise_fields, allow_pickle=False) as saved:
                for seed in SEEDS:
                    field = saved[str(seed)]
                    if field.shape != (1,4,128,128) or not np.isfinite(field).all():
                        raise ValueError(f'Invalid noise field for seed {seed}')
                    fields[str(seed)] = torch.from_numpy(field.copy()).to('cuda', dtype=torch.float32)
        # Fix VAE sampling once per image, independently of the noise varied in the study.
        preparation=torch.Generator(device='cuda').manual_seed(100)
        torch.randn((1,4,128,128),device='cuda',dtype=torch.float32,generator=preparation)
        with torch.no_grad():
            image_tensor=pipe.image_processor.preprocess(image,height=1024,width=1024).to('cuda',dtype=torch.float32)
            binary=pipe.mask_processor.preprocess(mask,height=1024,width=1024).to('cuda',dtype=torch.float32)
            common['mask'],common['masked_image_latent']=pipe.prepare_mask_latents(binary,image_tensor*(binary<.5),1,1024,1024,torch.float32,'cuda',preparation,True)
    else:
        prior = read_json(study_reference / 'protocol.json')
        assert prior['case'] == reference['case'] and prior['steps'] == 100 and prior['seeds'] == list(SEEDS)
        assert prior['input_sha256'] == sha(package / 'inputs/available_rgb.png')
        with np.load(study_reference / 'frozen_conditioning.npz', allow_pickle=False) as saved:
            common = {key: torch.from_numpy(saved[key].copy()).to('cuda', dtype=torch.float32)
                      for key in ('context', 'text_embeds', 'time_ids', 'mask', 'masked_image_latent')}
        assert {key: tensor_sha(value) for key, value in common.items()} == prior['conditioning_sha256']
        with np.load(study_reference / 'package/inputs/noise_fields.npz', allow_pickle=False) as saved:
            fields = {str(seed): torch.from_numpy(saved[str(seed)].copy()).to('cuda', dtype=torch.float32) for seed in SEEDS}
        reference_records = {record['seed']: record for record in read_json(study_reference / 'complete.json')['records']
                             if record['label'] == 'baseline'}
        for seed in SEEDS:
            assert fields[str(seed)].shape == (1,4,128,128)
            assert tensor_sha(fields[str(seed)].half().float()) == reference_records[seed]['noise_sha256']
    reference_inputs={}
    if args.reference_conditioning:
        with np.load(args.reference_conditioning, allow_pickle=False) as saved:
            expected={key:torch.from_numpy(saved[key].copy()) for key in common}
        common,differences=select_reference_tensors(common,expected,use_reference=host_path.is_file())
        if host_path.is_file():
            reference_inputs['conditioning']=dict(source=str(args.reference_conditioning.resolve()),
                source_sha256=sha(args.reference_conditioning),policy='use_saved_tensors',max_abs_diff=differences)
    if args.reference_noise:
        with np.load(args.reference_noise, allow_pickle=False) as saved:
            key = 'B' if 'B' in saved else '100'
            expected={'100':torch.from_numpy(saved[key].copy())}
        selected,differences=select_reference_tensors({'100':fields['100']},expected,use_reference=host_path.is_file())
        fields['100']=selected['100']
        if host_path.is_file():
            reference_inputs['noise']=dict(source=str(args.reference_noise.resolve()),
                source_sha256=sha(args.reference_noise),policy='use_saved_tensors',max_abs_diff=differences)
    # Save and hash the inputs actually used, after applying any cross-host references.
    np.savez_compressed(package/'inputs/noise_fields.npz',**{key:value.cpu().numpy() for key,value in fields.items()})
    np.savez_compressed(ROOT/'frozen_conditioning.npz',**{k:v.detach().cpu().numpy() for k,v in common.items()})
    noise={seed:fields[str(seed)].half().float() for seed in SEEDS}
    available=torch.from_numpy(rgb.copy().transpose(2,0,1)).cuda().float()[None]/255
    pixelmask=torch.from_numpy(missing.astype(np.float32)).cuda()[None,None]
    target=torch.zeros((1,3,128,128),device='cuda')-.5
    spatial_support=None
    if readout_occluded:
        from model import spatial_region_masks
        _,occluded_support=spatial_region_masks(pixelmask)
    if visible_spatial:
        from hybrik_service import render_pose
        points=read_json(package/'inputs/visible_pose.json')['points']
        visible=[None if p is None else (p['x']*1024,p['y']*1024) for p in points]
        raster=render_pose(visible,missing)
        target=torch.from_numpy(raster.transpose(2,0,1)[None]-.5).cuda()
        # Exclude any 128-grid cell overlapping the occlusion, even at its boundary.
        hidden=missing.reshape(128,8,128,8).any(axis=(1,3))
        support=(raster.max(axis=2)>.04)&~hidden
        if split_spatial:
            from model import spatial_region_masks
            outside,_=spatial_region_masks(pixelmask)
            support=outside[0,0].cpu().numpy()
            if not np.array_equal(support,~hidden):raise ValueError('Spatial region pooling mismatch')
        spatial_support=torch.from_numpy(support[None,None]).cuda()
        Image.fromarray((support*255).astype(np.uint8)).save(ROOT/'visible_spatial_support.png')
        print('VISIBLE SPATIAL SUPPORT',int(support.sum()),flush=True)
    if args.oracle_reproduction:
        target=torch.from_numpy((np.asarray(Image.open(package/'inputs/target_pose.png').convert('RGB').resize((128,128)),np.float32)/255-.5).transpose(2,0,1))[None].cuda()
    dump(ROOT/'protocol.json',dict(case=ANN+'/'+MODE,seeds=list(SEEDS),methods=methods,trajectories=len(SEEDS)*len(methods),
        strength=1.,missing_rgb=[0,0,0],steps=100,cfg=7.5,prompt='frozen empty text',model=MODEL,
        readout_target=('visible OpenPose strokes on black-masked RGB' if visible_spatial else
                        'full-source oracle' if args.oracle_reproduction else 'current NRDF teacher projected into 2D'),
        visible_spatial_support_pixels=None if spatial_support is None else int(spatial_support.sum()),
        pose_anchor_input='full-source oracle' if args.oracle_reproduction else 'OpenPose on black-masked RGB',
        spatial_only_optimizer='Original fresh AdamW lr .02, betas (.9,.999), eps 1e-8, weight_decay 0',
        fixed_visible_shape=args.fixed_shape_study,
        fixed_visible_shape_methods=['visible_direct_fixed_shape'] if args.fixed_shape_study else [],
        direct_schedules=(['RMS 1/s'] if args.fixed_shape_study else ['AdamW 0.02','RMS 1/s'] if args.visible_direct_study else
                          ['1/s','0.02**((s-1)/49)','(0.02**((s-1)/49)-.02)/.98'] if args.oracle_reproduction else []),
        active_steps=list(DEFAULT_GUIDANCE_STEPS) if study_reference is None and not dose else None,
        dose_study=dict(groups={name: dict(method=cfg[0], spatial_schedule=cfg[1], guided_steps=list(cfg[2]),
                                           direct_inner_steps=cfg[3], visible_only_spatial_support=cfg[4])
                                for name, cfg in dose.items()},
                        probe_steps=list(DOSE_PROBE_STEPS),
                        probe='HybrIK + RDFGrad teacher on the pre-update decoded preview; log only when the group does not build it') if dose else None,
        active_steps_by_method=guidance_steps, guidance_window_study=study_reference is not None,
        source_skeleton_used=args.oracle_reproduction,
        reused_archived_noise_and_conditioning=study_reference is not None,
        direct_initial_eta=.02,direct_line_search_trials=12,teacher='RDFGrad',teacher_initial_eta=.05,teacher_steps=20,
        only_nrdf_means='No Spatial correction; HybrIK to RDFGrad teacher to quaternion tracking VJP into latent',
        shared_VAE_conditioning_per_image=True,latent_noise_FP16_rounded=True,computation='FP32 IEEE',hidden_RGB_used=False,
        RGB_content_repair_enabled=False,RGB_harmonization_display_only=True,
        recording='All 100 raw RGB, composite RGB and readout frames; 40-60 each step for RGB OpenPose',
        conditioning_sha256={k:tensor_sha(v) for k,v in common.items()},input_sha256=sha(package/'inputs/available_rgb.png')))
    if reference_inputs:
        protocol=read_json(ROOT/'protocol.json')
        protocol['reference_inputs']=reference_inputs
        dump(ROOT/'protocol.json',protocol)
    baseline_records={};fixed_targets={}
    if prepared:
        protocol=read_json(ROOT/'protocol.json');prior=read_json(args.baseline_case/'protocol.json')
        current_host=host['environment'].get('POSEGUIDANCE_HOST_ALIAS') or baseline_host(protocol)
        reference_host=baseline_host(prior)
        cross_host=bool(current_host and reference_host and current_host!=reference_host)
        protocol['host_alias']=current_host
        protocol['baseline_prefix_policy']=dict(baseline_host=reference_host,cross_host=cross_host,
            png_comparison='record RGB difference' if cross_host else 'exact SHA256',
            tensor_state='pre-Euler latent and CFG epsilon')
        for key in ('case','steps','cfg','strength','input_sha256','conditioning_sha256','seeds'):
            if protocol[key]!=prior[key]:raise ValueError('T4 B0 reference mismatch: '+key)
        # The same pinned weights live at different absolute paths on ws1/ws2.
        # Every local weight was SHA256-verified above before loading the pipeline.
        if ({k:v for k,v in protocol['model'].items() if k!='snapshot'} !=
            {k:v for k,v in prior['model'].items() if k!='snapshot'}):
            raise ValueError('T4 B0 reference mismatch: model identity')
        for seed in SEEDS:
            record=read_json(args.baseline_case/'runs'/f'B0_sdxl_baseline_seed{seed}'/'complete.json')
            if record['method']!='baseline' or record['active_guidance_steps'] or record['observed']['spatial_updates'] or record['observed']['direct_updates']:
                raise ValueError('B0 is not an unguided SDXL reference')
            baseline_records[seed]=record
            if record['noise_sha256']!=tensor_sha(noise[seed]):raise ValueError('B0 noise mismatch')
            if sha(args.baseline_case/'runs'/record['tag']/'final_composited.png')!=record['final_sha256']:
                raise ValueError('B0 final image changed')
            if not (readout_occluded or robust):
                source=args.fixed_target_dir/f'seed{seed}'/f'target_{args.t4_teacher_source}.png'
                fixed_targets[seed]=source
                for suffix in ('.png','.json'):
                    original=source.with_suffix(suffix);dest=package/'inputs'/f't4_target_seed{seed}{suffix}'
                    shutil.copyfile(original,dest)
        if readout_occluded:
            occluded_files=stage_readout_occluded_targets(args.fixed_target_dir,package/'inputs',occluded_sources)
        protocol.update(readout_target='T4: seed-specific precomputed fixed target / HybrIK visible anchors',
            pose_anchor_input='HybrIK on black-masked available_rgb.png; dilated mask excluded',active_steps=None,
            t4_study=dict(groups={s:dict(method=method,guided_steps=list(guidance_steps[s])) for s,method,_ in methods},
                teacher_source=args.t4_teacher_source,baseline_case=str(args.baseline_case),
                visible_pose_sha256=sha(package/'inputs/visible_pose.json'),
                fixed_target_sha256={str(s):sha(p) for s,p in fixed_targets.items()},
                blur_sigma=3. if args.spatial_blur_sigma is None else args.spatial_blur_sigma,
                observation='HybrIK/NRDF every step on pre-guidance preview, isolated RNG; never used by fixed Spatial'))
        if depth_study or official_rg:
            historical=read_json(args.fixed_target_dir/'protocol.json')['t4_study']
            study=protocol.pop('t4_study')
            for key in ('fixed_target_sha256','visible_pose_sha256'):
                if study[key]!=historical[key]:raise ValueError('T4a reference mismatch: '+key)
            study['blur_sigma']=0.
            if depth_groups:
                study.update(depth_head=depth_head[2],teacher_npz_sha256={},
                    alignment='Detached conditional channel mean on visible body; one fit before the update',
                    normalization='Inverse camera depth min-max over rendered body to [-1,1]; RGB MSE per CFG branch, summed')
            for label,(pose_enabled,depth_weight) in depth_groups.items():
                group=study['groups'][label]
                group.update(pose_weight=int(pose_enabled),depth_weight=depth_weight)
                if depth_direct or official_rg or label in DEPTH_READOUT_NORMALIZED_GROUPS:group['normalize_gradients']=True
            if depth_groups:
                for seed in SEEDS:
                    original=args.fixed_target_dir/f'seed{seed}'/'teacher_input.npz'
                    destination=package/'inputs'/f'depth_teacher_seed{seed}.npz'
                    shutil.copyfile(original,destination)
                    study['teacher_npz_sha256'][str(seed)]=sha(destination)
            if keypoint_study:
                reference_path=args.b0_readout_reference.resolve()
                reference_protocol,keypoint_reference=validate_keypoint_reference(reference_path,protocol['case'])
                for key in ('host_alias','case','steps','cfg','strength','input_sha256','conditioning_sha256','seeds','model'):
                    if reference_protocol[key]!=protocol[key]:
                        raise ValueError('ws2 B0_readout reference mismatch: '+key)
                reference_study=reference_protocol['depth_direct_study']
                for key in ('fixed_target_sha256','teacher_npz_sha256','depth_head'):
                    if reference_study[key]!=study[key]:
                        raise ValueError('ws2 B0_readout depth calibration mismatch: '+key)
                for seed,record in keypoint_reference.items():
                    if any(record[key]!=baseline_records[seed][key] for key in ('initial_sha256','noise_sha256')):
                        raise ValueError('ws2 B0_readout latent initialization mismatch')
                study.update(keypoint_head=keypoint_head[2],readout_recording=dict(
                    steps=list(KEYPOINT_STEPS),dtype='float16',state='pre-Euler, before scheduler update',
                    cfg_order=['unconditional','conditional'],heads=['pose','depth','keypoint']),
                    baseline_final_reference=dict(case_dir=str(reference_path),host='ws2auto',label='B0_readout',
                        final_sha256={str(seed):record['final_sha256'] for seed,record in keypoint_reference.items()}),
                    probe_geometry_sha256={str(seed):sha(reference_path/'depth_checks'/f'probe_geometry_seed{seed}.npz')
                        for seed in SEEDS})
            elif depth_direct:
                from t4_geometry import pixels
                staged=package/'inputs'
                robust_files={('input',seed):(staged/f't4_target_seed{seed}.png',
                                              staged/f'depth_teacher_seed{seed}.npz') for seed in SEEDS}
                consensus_file=staged/'consensus_hybrik.json'
                shutil.copyfile(args.fixed_target_dir/consensus_file.name,consensus_file)
                single_anchors=pixels(read_json(staged/'visible_pose.json')['points'])
                robust_anchors=read_json(consensus_file)['visible_points_px']
                direct_config={
                    label:robust_group_protocol('H3_t4a_moving_nrdf' if label=='ZM1n_moving' else 'D0_t4a_direct',robust_files)
                    for label in depth_groups if label!='B0_readout'}
                study.update(readout_recording=dict(steps=list(EVERY5),dtype='float16',
                    state='pre-update',cfg_order=['unconditional','conditional']),
                    consensus_sha256=sha(consensus_file),direct_configuration=direct_config)
            if official_rg:
                for label,group in official_rg.items():
                    study['groups'][label].update(schedule=group['schedule'], recurrence=group['repeats'],
                        pose_weight=1, depth_weight=depth_groups[label][1] if label in depth_groups else 0.)
                study.update(adamw=dict(lr=.02,weight_decay=0.,fresh_each_step=True),
                    adaptation='Guidance and recurrence re-noising act inside the latent mask',
                    step_numbering='guided_steps are one-based sampling steps; scheduler_step_index is zero-based')
                protocol.update(official_rg_study=study,readout_target='Fixed T4a pose with optional Z1n inverse SMPL depth')
            elif depth_direct:
                protocol.update(depth_direct_study=study,readout_target=(
                    'Unguided SDXL with read-only RGB pose, depth and keypoint heads' if keypoint_study
                    else 'Z1n depth and pose, with per-group Direct or moving targets'))
            else:
                protocol.update(depth_readout_study=study,readout_target='Fixed T4a pose and aligned inverse SMPL depth')
        if split_spatial:
            study=protocol.pop('t4_study')
            study.pop('blur_sigma')
            for label,group in study['groups'].items():
                group.update(visible_weight=1.,hidden_weight=SPLIT_SPATIAL_HIDDEN_WEIGHTS[label])
                if label=='V4_frozen_direct_fullvis':group.update(freeze_step=20,freeze_state='pre-update observation')
            study.update(visible_support='full_outside_mask',normalization='RGB mean per region, sum over CFG branches',
                component_observations='before/after Spatial, before Direct; hidden term diagnostic only in V3/V4')
            protocol.update(split_spatial_study=study,readout_target='SPLIT_SPATIAL: HybrIK visible raster outside mask; fixed input teacher inside mask')
        if readout_occluded:
            study=protocol.pop('t4_study')
            study.pop('blur_sigma')
            study.pop('fixed_target_sha256')
            for label,group in study['groups'].items():
                source=occluded_sources[label]
                group.update(visible_weight=0.,hidden_weight=0. if group['method']=='nrdf_only' else 1.,
                    direct=group['method'] in ('direct_nrdf','nrdf_only'),teacher_source=source,
                    fixed_target_sha256={str(seed):sha(occluded_files[source,seed][0]) for seed in SEEDS},
                    teacher_npz_sha256={str(seed):sha(occluded_files[source,seed][1]) for seed in SEEDS})
            study.update(normalization='RGB mean over occluded cells per CFG branch, summed over branches',
                direct_rotation_reference='T4 input uv0 for both teacher sources',
                observation='HybrIK pre-guidance estimate each step; fixed quaternions at all Direct updates')
            protocol.update(readout_occluded_study=study,readout_target='Fixed T4 teacher per group inside the occlusion',
                pose_anchor_input='Cached HybrIK crop on black-masked RGB', spatial_only_optimizer='Masked RMS 1/s')
        if hidden_nrdf:
            from engine import frozen_rotation_joints
            from plan import LINE_SCALES,LR,TEACHER_STEPS,TEACHER_ETA,VISIBLE_WEIGHT,VISIBLE_SLACK_PX,VISIBLE_SCALE_PX
            from t4_geometry import pixels
            robust_files,_=stage_robust_targets(args.fixed_target_dir,package/'inputs',HIDDEN_NRDF_GROUPS.values())
            single_anchors=pixels(read_json(package/'inputs/visible_pose.json')['points'])
            rotation_sets=[]
            for seed in SEEDS:
                with np.load(robust_files['input',seed][1],allow_pickle=False) as archive:
                    rotation_sets.append(frozen_rotation_joints(archive['uv0'],missing,fallback=False))
            occluded_rotations=rotation_sets[0]
            if not occluded_rotations or any(rotations!=occluded_rotations for rotations in rotation_sets):
                raise ValueError('Expected one nonempty occluded rotation set across seeds')
            study=protocol.pop('t4_study')
            study.pop('teacher_source')
            study.pop('fixed_target_sha256')
            study.update(groups={label:dict(HIDDEN_NRDF_GROUPS[label],guided_steps=list(guidance_steps[label]))
                                 for label,_,_ in methods},
                input_rotation_indices=occluded_rotations,
                rotation_reference_sha256={str(seed):sha(robust_files['input',seed][1]) for seed in SEEDS},
                spatial_optimizer='Whole-image masked latent RMS 1/s',direct_inner_steps=1,
                direct_lr=LR,direct_line_scales=LINE_SCALES,
                nrdf=dict(steps=TEACHER_STEPS,eta=TEACHER_ETA,visible_weight=VISIBLE_WEIGHT,
                          visible_slack_px=VISIBLE_SLACK_PX,visible_scale_px=VISIBLE_SCALE_PX),
                observation='Teacher previews composite available RGB outside the mask before HybrIK')
            protocol.update(hidden_nrdf_study=study,readout_target='Moving NRDF projection stitched to the T4 input anchors')
        elif robust:
            from plan import VISIBLE_SLACK_PX
            from t4_geometry import ROBUST_TRUST_PX,pixels
            robust_files,t4a_target_sha256=stage_robust_targets(args.fixed_target_dir,package/'inputs',
                [ROBUST_HYBRIK_GROUPS[label] for label,_,_ in methods])
            consensus_file=package/'inputs/consensus_hybrik.json'
            shutil.copyfile(args.fixed_target_dir/consensus_file.name,consensus_file)
            robust_anchors=read_json(consensus_file)['visible_points_px']
            single_anchors=pixels(read_json(package/'inputs/visible_pose.json')['points'])
            study=protocol.pop('t4_study')
            study.pop('teacher_source')
            study.pop('fixed_target_sha256')
            window_bones=None
            if H3M5_GROUP in guidance_steps:
                window_bones=read_json(args.fixed_target_dir/'seed100/target_input.json')['masked_bones']
                if window_bones!=read_json(args.fixed_target_dir/'seed101/target_input.json')['masked_bones']:
                    raise ValueError('H3m5 requires one masked joint set for both seeds')
            study.update(groups={label:robust_group_protocol(label,robust_files,window_bones) for label,_,_ in methods},
                t4a_target_sha256=t4a_target_sha256,blur_sigma=0.,
                consensus_sha256=sha(consensus_file),visible_slack_px=VISIBLE_SLACK_PX,
                trust_threshold_px=ROBUST_TRUST_PX,
                trust_rule='Median Euclidean deviation on each reference\'s visible OpenPose18 joints <= threshold',
                observation='Pre-guidance HybrIK/NRDF, with separate deviations from the T4 input and consensus anchors',
                moving_target='H3 stitches the current pre-guidance NRDF projection onto the T4 input anchors',
                direct_gate='D2 gates on T4 input anchors before Spatial; Direct runs after Spatial',
                direct_rotation_indices=list(range(21)))
            if H3_PROJECTION_GROUP in study['groups']:
                study['moving_projection_target']='H3p renders the full current pre-guidance NRDF projection'
            protocol.update(robust_hybrik_study=study,readout_target='Whole-image Spatial targets specified per group')
        dump(ROOT/'protocol.json',protocol)
    if washout:
        protocol=read_json(ROOT/'protocol.json')
        from hybrik_service import JOINTS3D_COORDINATES
        protocol.update(active_steps=None, recording='All 100 RGB/readout/OpenPose frames and pre-update HybrIK + NRDF',
            washout_study=dict(groups={name:dict(method=cfg[0],spatial_schedule=cfg[1],guided_steps=list(cfg[2]),
                direct_inner_steps=cfg[3],visible_only_spatial_support=cfg[4]) for name,cfg in washout.items()},
                probe_steps=list(EVERY5),hybrik_steps=list(range(1,101)),horizon=5,k=list(range(1,6)),
                retained='(L_cf(k) - L_g(k)) / (L_pre - L_post); k=0 is 1; denominator <= 0 gives null',
                preview='x - sigma * epsilon at the current pre-guidance timestep; pre/post Direct are after Spatial',
                scheduler='EulerDiscreteScheduler, epsilon prediction, s_churn=0; independent scheduler state',
                direct_check=dict(relative_tolerance=1e-2,on_failure='record and warn; continue generation',
                    denominator='L_pre - L_post measured by the probe itself'),
                baseline=dict(latent_update='moved=origin at every step; no readout guidance',
                    native_check_steps=[1,50,100],relative_tolerance=1e-4,
                    relative_definition='max(abs(eps-native)) / max(max(abs(eps)), max(abs(native)), 1e-12)',
                    on_failure='record and warn; continue generation'),
                joints3d_coordinates=JOINTS3D_COORDINATES))
        dump(ROOT/'protocol.json',protocol)
    if frozen:
        protocol=read_json(ROOT/'protocol.json')
        from hybrik_service import JOINTS3D_COORDINATES
        protocol.update(active_steps=None,recording='All 100 RGB/readout/OpenPose and pre-update HybrIK/NRDF including 3D',
            frozen_teacher_study=dict(groups={name:dict(method=cfg[0],spatial_schedule=cfg[1],guided_steps=list(cfg[2]),
                direct_inner_steps=cfg[3],frozen_channel={'T2_frozen_direct':'Direct',
                    'T3_frozen_openpose_spatial':'full-image Spatial'}.get(name)) for name,cfg in frozen.items()},
                freeze_step=20,teacher='qtarget from target_for(nrdf=True) on step 20 before any update; immutable thereafter',
                prefix='T1/T2/T3 steps 1-19 identical to C1/W1; B0 is unguided throughout',
                t3='Current OpenPose root/lengths rotated by signed projected frozen-minus-current bone angles; reconnect distal chain',
                t3_rotations='Masked rotation joints at freeze time, same mask-parent rule as analyze_dose; current camera/shape/root',
                fallback='Nearest visible ancestor; teacher projection direction/length scaled by visible shoulder/hip/trunk ratios',
                openpose=dict(model='lllyasviel/ControlNet',device='cpu',include_hand=False,include_face=False,
                    association='pose_helpers.choose_pose with visible_pose anchors',extra_gpu_memory_bytes=0,
                    execution='Persistent CPU subprocess using --pose-python; isolated from SDXL environment'),
                reused_groups={k:v for k,v in {'B0_sdxl_baseline':'washout_20261117_1558/B0_sdxl_baseline',
                    'T1_moving_direct':'washout_20261117_1558/W1_direct_every5'}.items() if k not in frozen},
                baseline=dict(latent_update='Assert unchanged every step',native_epsilon='Exact equality every step using native sequential CFG'),
                joints3d_coordinates=JOINTS3D_COORDINATES))
        dump(ROOT/'protocol.json',protocol)
    if previous:
        if read_json(previous/'protocol.json') != read_json(ROOT/'protocol.json'):
            raise ValueError('The saved case protocol differs from the current case')
        if sha(previous/'package/inputs/mask.png') != sha(package/'inputs/mask.png'):
            raise ValueError('The saved case mask differs from the current case')
        if (previous/'ipc').is_dir():
            shutil.copytree(previous/'ipc', ROOT/'ipc', copy_function=os.link)
    def scheduler(count):
        pipe.scheduler=EulerDiscreteScheduler.from_config(CONFIG);pipe.scheduler.set_timesteps(count,device='cuda');return pipe.scheduler
    pose_head_3d = None
    if args.collect_readout_3d or args.readout_3d_checkpoint:
        from readout_3d import collect, load
        signature = dict(model_revision=MODEL['revision'], spatial_sha256=spec['checkpoint_sha256'],
                         text_sha256=sha(local_path(settings['frozen_text_conditions'])))
        bbox = read_json(package/'inputs/visible_pose.json')['bbox']
        if args.collect_readout_3d:
            seed = int(hashlib.sha256(reference['case'].encode()).hexdigest()[:8], 16)
            generator = torch.Generator(device='cuda').manual_seed(seed)
            training_noise = torch.randn(noise[100].shape, device='cuda', generator=generator).half().float()
            client = Client(ROOT, HYBRIK_ASSET, WORKER_GPU)
            try:
                collect(pipe, scheduler(100), head, hooks, spec['use_emb'], common, available, pixelmask,
                        training_noise, bbox, client, ROOT, signature, DEFAULT_GUIDANCE_STEPS)
            finally:
                client.close();hooks.close()
            return
        pose_head_3d = load(args.readout_3d_checkpoint, head.output_head[0].in_channels, signature, 'cuda')
        dump(ROOT/'readout_3d_checkpoint.json', dict(sha256=sha(args.readout_3d_checkpoint), extractor=signature))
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
    client=Client(ROOT,HYBRIK_ASSET,WORKER_GPU);records=[];first_direct_checked=False
    moving_direct_label, frozen_direct_label = 'T1h_moving_direct', 'T2h_frozen_direct'
    compare_direct_prefix = moving_direct_label in t4 and frozen_direct_label in t4
    try:
        if keypoint_study:
            geometry_folder=ROOT/'depth_checks'
            geometry_folder.mkdir()
            for seed in SEEDS:
                name=f'probe_geometry_seed{seed}.npz'
                shutil.copyfile(reference_path/'depth_checks'/name,geometry_folder/name)
        elif depth_groups:
            from depth_readout import prepare_checks
            depth_geometry=prepare_checks(ROOT,package,client,pipe,scheduler,hooks,depth_head,common,
                noise,available,rgb,missing,baseline_records,args.baseline_case,study,tensor_sha,
                save_probe_geometry=depth_direct)
        for seed in SEEDS:
            execution=sorted(methods,key=lambda x:x[0]!='only_nrdf') if seed==100 else methods
            for label,method,schedule in execution:
                torch.manual_seed(100);torch.cuda.manual_seed_all(100)
                tag = f'{label}_seed{seed}'
                if keypoint_study:
                    native_scheduler=scheduler(100)
                s = scheduler(100)
                z = noise[seed].clone() * s.init_noise_sigma
                if keypoint_study:
                    native_z=z.clone()
                initial = tensor_sha(z)
                active_steps = guidance_steps[label]
                baseline_prefix=[]
                moving_frozen_prefix=[]
                if prepared and initial!=baseline_records[seed]['initial_sha256']:raise ValueError('B0 initial latent mismatch')
                if previous:
                    target_identity={}
                    if robust and (label in PROJECTION_GROUPS or label in RASTER_TARGET_GROUPS or label==H3M5_GROUP):
                        group=study['groups'][label]
                        initial_target=group['initial_target_sha256'][str(seed)]
                        target_identity=dict(initial_target_sha256=initial_target,
                            fixed_target_sha256=None if group['moving_spatial'] else initial_target,
                            **robust_teacher_identity(group,seed))
                    record = restore_completed_run(previous, ROOT, tag, dict(
                        case=ANN+'/'+MODE, tag=tag, label=label, method=method, schedule=schedule, seed=seed,
                        initial_sha256=initial, noise_sha256=tensor_sha(noise[seed]), active_guidance_steps=list(active_steps),
                        steps=100, recorded_frames=100, **target_identity,
                    ))
                    if record is not None:
                        records.append(record)
                        dump(ROOT/'progress.json', records)
                        print('REUSED COMPLETED TRAJECTORY', tag, flush=True)
                        continue
                dest=ROOT/'runs'/tag;dest.mkdir(parents=True,exist_ok=True)
                observer=ROOT/'observations'/tag;ctrl=Controller(pipe,head,hooks,spec,common,available,pixelmask,target,client,method,observer)
                if configure_controller is not None:configure_controller(ctrl)
                if args.fixed_shape_study:
                    ctrl.use_fixed_shape=label=='visible_direct_fixed_shape'
                ctrl.spatial_support=spatial_support
                if dose:
                    ctrl.direct_inner_steps=dose[label][3]
                    ctrl.probe_steps=set(DOSE_PROBE_STEPS)
                    if not dose[label][4]:ctrl.spatial_support=None  # projected NRDF raster covers the whole body
                if washout:
                    ctrl.direct_inner_steps=washout[label][3]
                    ctrl.probe_steps=set(EVERY5)
                    ctrl.record_hybrik_steps=True
                    if method=='baseline':ctrl.baseline_native_check_steps={1,50,100}
                    if method!='baseline':ctrl.washout_horizon=5
                if frozen:
                    ctrl.direct_inner_steps=1;ctrl.probe_steps=set(EVERY5);ctrl.record_hybrik_steps=True
                    if label in ('T2_frozen_direct','T3_frozen_openpose_spatial'):
                        ctrl.frozen_teacher_mode='direct' if label.startswith('T2') else 'spatial'
                    ctrl.openpose_python=args.pose_python
                if keypoint_study:
                    ctrl.keypoint_head=keypoint_head
                    ctrl.keypoint_steps=KEYPOINT_STEPS
                    ctrl.depth_head=depth_head
                    ctrl.pose_guidance=True
                elif t4 or robust or depth_study or official_rg:
                    ctrl.t4_study=True;ctrl.probe_steps=set(EVERY5);ctrl.record_hybrik_steps=True
                    if label=='T2h_frozen_direct':ctrl.frozen_teacher_mode='direct'
                    if (t4 and label.startswith('T4')) or official_rg or depth_groups.get(label,(False,0.))[0]:
                        source=package/'inputs'/f't4_target_seed{seed}.png'
                        ctrl.target=fixed_rgb_target(source).cuda()
                        ctrl.spatial_support=None;ctrl.fixed_spatial_target=True
                        ctrl.spatial_blur_sigma=(3. if args.spatial_blur_sigma is None else args.spatial_blur_sigma) if label=='T4c_fixed_front_blur' else 0.
                    if hidden_nrdf:
                        ctrl.record_hybrik_steps=False
                        ctrl.spatial_support=None
                        ctrl.spatial_blur_sigma=0.
                        ctrl.direct_inner_steps=1
                        ctrl.initialize_hidden_teacher(study['groups'][label],single_anchors,occluded_rotations,available)
                    elif robust:
                        robust_group=study['groups'][label]
                        fixed_png=configure_robust_hybrik(ctrl,robust_group,robust_files,seed,single_anchors,robust_anchors)
                    if label in depth_groups:
                        ctrl.depth_head=depth_head
                        ctrl.depth_geometry=depth_geometry[seed]
                        ctrl.pose_guidance,ctrl.depth_weight=depth_groups[label]
                        ctrl.normalize_depth_gradients=study['groups'][label].get('normalize_gradients',False)
                        ctrl.spatial_support=None
                    if depth_direct:
                        from depth_direct import geometry_hash
                        from depth_readout import limb_geometry
                        ctrl.depth_direct_mode=label
                        if label!='B0_readout':
                            fixed_png=configure_robust_hybrik(ctrl,direct_config[label],robust_files,seed,
                                single_anchors,robust_anchors)
                        if label=='ZM1n_moving':
                            target_metadata=read_json(fixed_png.with_suffix('.json'))
                            _,ctrl.depth_direct_limb=limb_geometry(target_metadata['masked_bones'])
                            with np.load(robust_files['input',seed][1],allow_pickle=False) as teacher:
                                ctrl.depth_direct_fixed_qtarget=teacher['qtarget']
                            ctrl.moving_spatial_target_hashes[0].update(
                                depth_target_sha256=geometry_hash(ctrl.depth_geometry),angle_to_fixed_teacher_deg=0.,
                                qtarget_sha256=hashlib.sha256(ctrl.depth_direct_fixed_qtarget.tobytes()).hexdigest())
                if split_spatial:
                    ctrl.split_spatial_study=True;ctrl.probe_steps=set(EVERY5);ctrl.record_hybrik_steps=True
                    source=package/'inputs'/f't4_target_seed{seed}.png'
                    pixels=np.asarray(Image.open(source).convert('RGB'),np.float32)/255
                    if pixels.shape!=(128,128,3):raise ValueError('Fixed target must be a 128-grid RGB raster')
                    ctrl.spatial_visible_target=target
                    ctrl.spatial_hidden_target=torch.from_numpy(pixels.transpose(2,0,1)[None]-.5).cuda()
                    ctrl.spatial_outside=spatial_support
                    ctrl.spatial_hidden_weight=SPLIT_SPATIAL_HIDDEN_WEIGHTS[label]
                    ctrl.direct_inner_steps=1
                    if label=='V4_frozen_direct_fullvis':ctrl.frozen_teacher_mode='direct'
                    if method=='spatial':
                        ctrl.target=torch.where(spatial_support,target,ctrl.spatial_hidden_target)
                        ctrl.fixed_spatial_target=True
                if readout_occluded:
                    teacher_source=occluded_sources[label]
                    fixed_png=configure_readout_occluded(ctrl,occluded_files,teacher_source,seed,occluded_support)
                if method=='readout_nrdf_3d':
                    ctrl.pose_head_3d,ctrl.pose_bbox=pose_head_3d,bbox
                ctrl.expected_steps=100;ctrl.visible_gate_slack_px=None
                ctrl.spatial_optimizer='adamw' if schedule=='adamw002' else 'rms';ctrl.spatial_step_size=.02;ctrl.spatial_schedule=schedule
                if official_rg:
                    ctrl.spatial_recurrence=official_rg[label]['repeats']
                    ctrl.trajectory_seed=seed
                    if schedule=='official_adamw':ctrl.spatial_optimizer=schedule
                if method in ('direct_nrdf','nrdf_only'):
                    original=ctrl.direct_step;checked=[False]
                    check_this = args.finite_difference and not first_direct_checked
                    def direct(*args,**kwargs):
                        first=not checked[0];kwargs.update(check=first and check_this,keep=first)
                        answer=original(*args,**kwargs)
                        if first:checked[0]=True;print('DIRECT CHAIN READY',tag,'FD',check_this,flush=True)
                        return answer
                    ctrl.direct_step=direct
                timestep_values = s.timesteps.tolist()
                ctrl.guidance_timesteps = {int(round(timestep_values[step-1])) for step in active_steps}
                assert len(ctrl.guidance_timesteps) == len(active_steps)
                if reference_records is not None:
                    assert initial == reference_records[seed]['initial_sha256']
                step50_sha = None
                frames=ROOT/'frames'/tag;frames.mkdir(parents=True,exist_ok=True);manifest=[];start=time.perf_counter()
                print('START',ANN,MODE,tag,flush=True)
                for i,t in enumerate(s.timesteps):
                    with torch.no_grad(),torch.autocast('cuda',enabled=False):
                        s.scale_model_input(z,t)
                        native_eps=None
                        if method=='baseline' and (depth_direct or frozen or (washout and i+1 in ctrl.baseline_native_check_steps)):
                            # Native sequential CFG reference, independent of readout/head evaluation.
                            if keypoint_study:
                                scaled=native_scheduler.scale_model_input(torch.cat((native_z,native_z)),t)
                            else:
                                scaled=s.scale_model_input(torch.cat((z,z)),t)
                            sample=torch.cat((scaled,common['mask'],common['masked_image_latent']),dim=1).to(pipe.unet.dtype)
                            raw=pipe.unet(sample,t,encoder_hidden_states=common['context'],
                                added_cond_kwargs={k:common[k] for k in ('text_embeds','time_ids')},return_dict=False)[0]
                            u,c=raw.chunk(2);native_eps=(u+7.5*(c-u)).float()
                        moved,eps=ctrl(i,t,z,native_eps)
                        if (depth_direct or frozen) and method=='baseline':
                            torch.testing.assert_close(moved,z,rtol=0,atol=0)
                        sigma=s.sigmas[s.step_index].to(moved);preview,_=render(pipe,moved-sigma*eps)
                        preview.save(frames/f'raw_{i:03d}.png');Image.composite(preview,image,mask).save(frames/f'composite_{i:03d}.png')
                        if prepared and i+1<min(active_steps,default=5):
                            old=args.baseline_case/'frames'/baseline_records[seed]['tag']/f'raw_{i:03d}.png'
                            prefix_path=Path('baseline_prefix')/f'seed{seed}'/f'step_{i+1:03d}.npz'
                            check=check_baseline_prefix(i+1,frames/f'raw_{i:03d}.png',old,moved,eps,
                                args.baseline_case/prefix_path,ROOT/prefix_path,initial_sha256=initial,
                                cross_host=cross_host,current_host=current_host,reference_host=reference_host)
                            baseline_prefix.append(check)
                            if cross_host:print('B0 PREFIX',tag,json.dumps(check),flush=True)
                        if compare_direct_prefix and i+1<20 and label in (moving_direct_label,frozen_direct_label):
                            step=i+1
                            snapshot=direct_prefix_snapshot(ctrl,step,moved,eps)
                            moving_tag=f'{moving_direct_label}_seed{seed}'
                            reference_path=ROOT/'runs'/moving_tag/'prefreeze_trace'/f'step_{step:03d}.npz'
                            if label==moving_direct_label:
                                reference_path.parent.mkdir(exist_ok=True)
                                np.savez_compressed(reference_path,**snapshot)
                            else:
                                moving_png=ROOT/'frames'/moving_tag/f'raw_{i:03d}.png'
                                identical=sha(frames/f'raw_{i:03d}.png')==sha(moving_png)
                                drift=measure_direct_prefix(step,snapshot,reference_path,identical)
                                moving_frozen_prefix.append(drift)
                                print('DIRECT PREFIX',tag,json.dumps(drift),flush=True)
                        shutil.copyfile(observer/'spatial_readout'/f'step_{i:03d}.png',frames/f'readout_{i:03d}.png')
                        manifest.append(dict(index=i,step=i+1,timestep=float(t),kind='decoded clean estimate'))
                        z=s.step(eps,t,moved).prev_sample
                        if keypoint_study:
                            native_z=native_scheduler.step(native_eps,t,native_z).prev_sample
                            torch.testing.assert_close(z,native_z,rtol=0,atol=0)
                        if i==49:
                            step50_sha = tensor_sha(z)
                            np.savez_compressed(dest/'latent_after_step_050.npz',latent=z.cpu().numpy(),next_step_index=np.array(50),timesteps=s.timesteps.cpu().numpy(),sigmas=s.sigmas.cpu().numpy())
                    if i==0 or (i+1)%5==0:print('STEP',tag,i+1,round(time.perf_counter()-start,1),flush=True)
                    hooks.clear()
                with torch.no_grad():raw,decode=render(pipe,z)
                raw.save(dest/'final_raw.png');composite=Image.composite(raw,image,mask);composite.save(dest/'final_composited.png')
                if depth_direct and method=='baseline':
                    actual=dest/'final_composited.png'
                    if keypoint_study:
                        reference=reference_path/'runs'/keypoint_reference[seed]['tag']/'final_composited.png'
                    else:
                        reference=args.baseline_case/'runs'/baseline_records[seed]['tag']/'final_composited.png'
                    comparison=dict(byte_identical=actual.read_bytes()==reference.read_bytes(),
                        final_sha256=sha(actual),reference_sha256=sha(reference),reference=str(reference),
                        exact_native_eps_checks=100,exact_no_latent_update_checks=100)
                    if keypoint_study:
                        comparison.update(reference_host='ws2auto',reference_label='B0_readout',exact_native_euler_latent_checks=100)
                    dump(dest/'baseline_final_comparison.json',comparison)
                    if not comparison['byte_identical']:
                        print('WARNING',tag,'final PNG differs from archived B0',flush=True)
                if prepared:
                    final_rgb=np.asarray(composite,np.float32).transpose(2,0,1)/255
                    observation_options={'render_target':False} if readout_occluded else {}
                    with ctrl.observation():
                        final_arrays,final_info,_=client.call('target',final_rgb,
                            nrdf=False,include_t4_points=True,**observation_options)
                    np.savez_compressed(observer/'final_hybrik.npz',**final_arrays)
                    dump(observer/'final_hybrik.json',final_info)
                    if not keypoint_study and (robust or depth_study or official_rg):
                        with ctrl.observation():
                            consensus_arrays,consensus_info,_=client.call('robust_target',final_rgb)
                        np.savez_compressed(observer/'final_hybrik_consensus.npz',**consensus_arrays)
                        dump(observer/'final_hybrik_consensus.json',dict(consensus_info,image_sha256=sha(dest/'final_composited.png')))
                raw.save(frames/'raw_099.png');composite.save(frames/'composite_099.png');manifest[-1]['kind']='actual final output'
                for entry in manifest:
                    i=entry['index'];entry.update(raw_sha256=sha(frames/f'raw_{i:03d}.png'),composite_sha256=sha(frames/f'composite_{i:03d}.png'))
                dump(frames/'manifest.json',manifest)
                assert np.array_equal(np.asarray(composite)[~missing],rgb[~missing])
                ctrl.finish();observed=read_json(observer/'complete.json')
                assert [row['index']+1 for row in ctrl.rows if row['active']] == list(active_steps)
                assert observed['spatial_updates']==(len(active_steps) if method in ('spatial','direct_nrdf','projection_nrdf') else 0)
                direct_steps=active_steps
                if robust and not hidden_nrdf:
                    direct_steps=[r['index']+1 for r in ctrl.rows if r['direct_scheduled'] and not r['direct_skipped']]
                if hidden_nrdf:
                    assert_nrdf_guidance(method,active_steps,observed)
                elif depth_direct and label=='ZM1n_moving':
                    assert_nrdf_guidance('projection_nrdf',active_steps,observed)
                elif robust and robust_group['moving_spatial']:
                    assert_nrdf_guidance('projection_nrdf',active_steps,observed)
                else:
                    assert_nrdf_guidance(method,direct_steps,observed,input_teacher=bool(readout_occluded or robust or depth_direct))
                if method in ('direct_nrdf','nrdf_only') and label!='ZD1n_joint' and check_this and direct_steps:
                    assert checked[0];first_direct_checked=True
                record=dict(case=ANN+'/'+MODE,tag=tag,label=label,method=method,seed=seed,schedule=schedule,steps=100,
                    initial_sha256=initial,noise_sha256=tensor_sha(noise[seed]),wall_seconds=time.perf_counter()-start,
                    observed=observed,recorded_frames=100,active_guidance_steps=active_steps,
                    step50_latent_sha256=step50_sha,final_sha256=sha(dest/'final_composited.png'))
                if prepared:
                    if not (readout_occluded or robust):fixed_png=package/'inputs'/f't4_target_seed{seed}.png'
                    record.update(baseline_prefix_checks=baseline_prefix,baseline_source=str(args.baseline_case),
                        moving_frozen_prefix_checks=moving_frozen_prefix,
                        fixed_target_sha256=sha(fixed_png) if getattr(ctrl,'fixed_spatial_target',False) else None)
                if readout_occluded:
                    record.update(teacher_source=teacher_source,teacher_npz_sha256=ctrl.input_teacher_sha256)
                if readout_occluded and method in ('direct_nrdf','nrdf_only'):
                    record.update(direct_input_qtarget_sha256=ctrl.input_qtarget_sha256,
                        direct_input_teacher_npz_sha256=ctrl.input_teacher_sha256)
                if hidden_nrdf:
                    initial_teacher=observer/'hidden_teachers/step_000.npz'
                    record.update(teacher_rule=study['groups'][label]['teacher_rule'],flow=study['groups'][label]['flow'],
                        input_teacher_sha256=sha(initial_teacher),direct_attempted_steps=direct_steps,
                        input_rotation_indices=occluded_rotations)
                elif robust:
                    trust_rows=ctrl.rows
                    if label==H3M5_GROUP:
                        trust_rows=ctrl.rows[:robust_group['rotation_window']['observation_last_step']]
                    record.update(teacher_source=robust_group['teacher_source'],
                        **robust_teacher_identity(robust_group,seed),
                        initial_target_sha256=sha(fixed_png) if fixed_png is not None else None,
                        trusted_fraction=sum(r['trusted'] for r in trust_rows)/len(trust_rows),
                        consensus_trusted_fraction=sum(r['consensus_trusted'] for r in trust_rows)/len(trust_rows),
                        direct_attempted_steps=direct_steps,
                        direct_skipped_steps=[r['index']+1 for r in ctrl.rows if r['direct_skipped']])
                    if method=='direct_nrdf':
                        record['direct_input_qtarget_sha256']=ctrl.input_qtarget_sha256
                if label in depth_groups and not keypoint_study:
                    record.update(pose_weight=int(ctrl.pose_guidance),depth_weight=ctrl.depth_weight,
                        teacher_npz_sha256=study['teacher_npz_sha256'][str(seed)])
                    if ctrl.normalize_depth_gradients:record['normalize_gradients']=True
                if depth_direct:
                    recorded_steps=list(KEYPOINT_STEPS if keypoint_study else EVERY5)
                    if sorted(int(p.stem.split('_')[1]) for p in (observer/'readout_npz').glob('step_*.npz'))!=recorded_steps:
                        raise ValueError('Missing pre-update readout snapshots: '+tag)
                    record['readout_steps']=recorded_steps
                    if not keypoint_study:record['initial_depth_target_sha256']=geometry_hash(depth_geometry[seed])
                    if method=='direct_nrdf':record['direct_input_qtarget_sha256']=ctrl.input_qtarget_sha256
                    if method=='baseline':record['baseline_final_comparison']=comparison
                if official_rg:
                    record['spatial_recurrence']=ctrl.spatial_recurrence
                dump(dest/'complete.json',record);records.append(record);dump(ROOT/'progress.json',records)
                print('TRAJECTORY COMPLETE',tag,'seconds',round(record['wall_seconds'],1),flush=True)
                del ctrl;gc.collect();torch.cuda.empty_cache()
        for seed in SEEDS:assert len({r['initial_sha256'] for r in records if r['seed']==seed})==1
        prefix_pairs=[]
        if study_reference is not None:
            by_run = {(r['label'], r['seed']): r for r in records}
            old_step50 = read_json(study_reference / 'historical_step50.json')
            for label, _, _ in WINDOW_METHODS:
                for seed in SEEDS:
                    for interval in WINDOW_INTERVALS:
                        short, long = (by_run[(f'{label}_{end}_every{interval}', seed)] for end in WINDOW_ENDS)
                        prefix_pairs.append(dict(method=label, seed=seed, interval=interval, identical_step50_latent=(
                            short['step50_latent_sha256'] == long['step50_latent_sha256'])))
                    old_sha = old_step50[f'{label}_seed{seed}']
                    full = by_run[(f'{label}_100_every5', seed)]
                    prefix_pairs.append(dict(method=label, seed=seed, interval=5, historical_50_step_control=True,
                                             identical_step50_latent=(old_sha == full['step50_latent_sha256'])))
        dump(ROOT/'complete.json',dict(records=records,trajectories=len(SEEDS)*len(methods),all_known_RGB_exact=True,all_100_frames_saved=True,
            step50_pair_checks=prefix_pairs,
            actual_full_chain_fd_checks=int(first_direct_checked),RGB_content_repair_enabled=False))
    finally:
        if 'ctrl' in locals():ctrl.close_frozen_openpose()
        client.close();hooks.close()
        if depth_head is not None and depth_head[1] is not hooks:depth_head[1].close()

if __name__=='__main__':
    try:main()
    except BaseException as error:
        import traceback
        if ROOT is not None:
            dump(ROOT / 'failure.json', {'traceback': traceback.format_exc(), 'error': str(error)})
        raise
