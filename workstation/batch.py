"""Run the two cases as one detached workstation job."""

from pathlib import Path
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'project/runtime'))
from select_gpu import GPU_RETRY_EXIT, load_host_config
from resource_guard import is_memory_error


BASE = ROOT.parent
HOME = Path('/home/haohong')
HOST = load_host_config(ROOT,json.loads((ROOT/'project/model_manifest.json').read_text())['model']['revision'])
if (ROOT/'host.json').is_file():
    os.environ.update(HOST['environment'])
    os.environ['POSEGUIDANCE_HOST_CONFIG']=str(ROOT/'host.json')
else:
    os.environ.pop('POSEGUIDANCE_HOST_CONFIG',None)
MEMORY = HOST['memory_gib']
ENVIRONMENTS = Path(HOST['paths']['conda_envs'])
MAIN_PYTHON = ENVIRONMENTS / 'readout_sdxl/bin/python'
EVAL_PYTHON = ENVIRONMENTS / 'readout/bin/python'
MANIFEST = json.loads((ROOT / 'cases.json').read_text())
WINDOW_STUDY = MANIFEST.get('window_study', False)
SOURCE_FREE = MANIFEST.get('source_free', False)
READOUT_3D = MANIFEST.get('readout_3d', False)
VISIBLE_DIRECT = MANIFEST.get('visible_direct', False)
FIXED_SHAPE = MANIFEST.get('fixed_shape', False)
SHAPE_CONTROL_CASES = set(MANIFEST.get('shape_control_cases', ()))
SINGLE_GPU = MANIFEST.get('single_gpu', False)
# Dose study: list of stages, each a list of group labels from run_case.DOSE_GROUPS; stage k runs on all cases before k+1.
DOSE_STAGES = [list(stage) for stage in MANIFEST.get('dose_stages', ())]
WASHOUT_GROUPS = list(MANIFEST.get('washout_groups', ()))
WASHOUT = bool(WASHOUT_GROUPS)
if WASHOUT:DOSE_STAGES = [WASHOUT_GROUPS]
FROZEN_GROUPS = list(MANIFEST.get('frozen_teacher_groups', ()))
FROZEN = bool(FROZEN_GROUPS)
if FROZEN:DOSE_STAGES = [FROZEN_GROUPS]
T4_GROUPS = list(MANIFEST.get('t4_groups', ()))
T4 = bool(T4_GROUPS)
if T4:DOSE_STAGES = [T4_GROUPS]
SPLIT_SPATIAL_GROUPS = list(MANIFEST.get('split_spatial_groups', ()))
SPLIT_SPATIAL = bool(SPLIT_SPATIAL_GROUPS)
if SPLIT_SPATIAL:
    if T4:raise ValueError('Choose t4_groups or split_spatial_groups')
    DOSE_STAGES = [SPLIT_SPATIAL_GROUPS]
READOUT_OCCLUDED_GROUPS = list(MANIFEST.get('readout_occluded_groups', ()))
READOUT_OCCLUDED = bool(READOUT_OCCLUDED_GROUPS)
if READOUT_OCCLUDED:
    if DOSE_STAGES:raise ValueError('Choose readout_occluded_groups or another study')
    if not MANIFEST.get('run_after'):raise ValueError('Occluded readout requires a same-host predecessor')
    DOSE_STAGES = [READOUT_OCCLUDED_GROUPS]
ROBUST_HYBRIK_GROUPS = list(MANIFEST.get('robust_hybrik_groups', ()))
ROBUST_HYBRIK = bool(ROBUST_HYBRIK_GROUPS)
TEACHER_TARGETS = False
T4M_NRDF = False
HIDDEN_NRDF = False
if ROBUST_HYBRIK:
    if DOSE_STAGES:raise ValueError('Choose robust_hybrik_groups or another study')
    sys.path.insert(0, str(ROOT / 'project'))
    from run_case import HIDDEN_NRDF_GROUPS, PROJECTION_GROUPS, T4M_GROUP_SETS, T4M_TARGET_GROUPS, TEACHER_TARGET_GROUPS
    host_alias = HOST['environment'].get('POSEGUIDANCE_HOST_ALIAS')
    TEACHER_TARGETS = bool(set(ROBUST_HYBRIK_GROUPS) & TEACHER_TARGET_GROUPS.keys())
    T4M_NRDF = bool(set(ROBUST_HYBRIK_GROUPS) & T4M_TARGET_GROUPS.keys())
    HIDDEN_NRDF = bool(set(ROBUST_HYBRIK_GROUPS) & HIDDEN_NRDF_GROUPS.keys())
    if HIDDEN_NRDF and ROBUST_HYBRIK_GROUPS != list(HIDDEN_NRDF_GROUPS):
        raise ValueError('Hidden NRDF requires all six new groups in a separate batch')
    if TEACHER_TARGETS and ROBUST_HYBRIK_GROUPS != list(TEACHER_TARGET_GROUPS):
        raise ValueError('Teacher targets require the four fixed Spatial groups in a separate batch')
    if T4M_NRDF and tuple(ROBUST_HYBRIK_GROUPS) not in T4M_GROUP_SETS:
        raise ValueError('T4m NRDF requires a complete set of fixed Spatial groups')
    if TEACHER_TARGETS or T4M_NRDF or HIDDEN_NRDF:
        allowed_hosts = ('ws2auto',)
    else:
        allowed_hosts = ('ws1auto', 'ws2auto') if set(ROBUST_HYBRIK_GROUPS) <= set(PROJECTION_GROUPS) else ('ws1auto',)
    if host_alias not in allowed_hosts:
        raise ValueError('Unsupported host for the selected Robust HybrIK groups: ' + repr(host_alias))
    DOSE_STAGES = [ROBUST_HYBRIK_GROUPS]
DEPTH_READOUT_GROUPS = list(MANIFEST.get('depth_readout_groups', ()))
DEPTH_READOUT = bool(DEPTH_READOUT_GROUPS)
DEPTH_DIRECT_GROUPS = list(MANIFEST.get('depth_direct_groups', ()))
DEPTH_DIRECT = bool(DEPTH_DIRECT_GROUPS)
KEYPOINT_STUDY = False
OFFICIAL_RG_GROUPS = list(MANIFEST.get('official_rg_groups', ()))
OFFICIAL_RG = bool(OFFICIAL_RG_GROUPS)
if DEPTH_READOUT or DEPTH_DIRECT or OFFICIAL_RG:
    if DOSE_STAGES or sum((DEPTH_READOUT, DEPTH_DIRECT, OFFICIAL_RG)) != 1:
        raise ValueError('The depth, depth/Direct and official RG studies require separate batches')
    host_alias = HOST['environment'].get('POSEGUIDANCE_HOST_ALIAS')
    if DEPTH_READOUT and host_alias != 'ws1auto':
        raise ValueError('The depth readout study requires ws1auto')
    if DEPTH_DIRECT and host_alias not in ('ws1auto', 'ws2auto'):
        raise ValueError('The depth/Direct study requires ws1auto or ws2auto')
    if OFFICIAL_RG and host_alias not in ('ws1auto', 'ws2auto'):
        raise ValueError('The official RG study requires ws1auto or ws2auto')
    sys.path.insert(0, str(ROOT / 'project'))
    from run_case import DEPTH_READOUT_GROUPS as SUPPORTED_DEPTH_GROUPS, OFFICIAL_RG_GROUPS as SUPPORTED_OFFICIAL_GROUPS
    if DEPTH_DIRECT:
        from run_case import DEPTH_DIRECT_GROUPS as SUPPORTED_DEPTH_DIRECT_GROUPS, KEYPOINT_GROUP
        groups, supported = DEPTH_DIRECT_GROUPS, SUPPORTED_DEPTH_DIRECT_GROUPS
        if KEYPOINT_GROUP in groups:
            if groups != [KEYPOINT_GROUP] or host_alias != 'ws2auto':
                raise ValueError('B0_keypoint requires a separate ws2auto batch')
            KEYPOINT_STUDY = True
            KEYPOINT_HEAD = Path(HOST['environment']['POSEGUIDANCE_KEYPOINT_HEAD'])
            supported = (KEYPOINT_GROUP,)
    elif OFFICIAL_RG:
        groups, supported = OFFICIAL_RG_GROUPS, SUPPORTED_OFFICIAL_GROUPS
    else:
        groups, supported = DEPTH_READOUT_GROUPS, SUPPORTED_DEPTH_GROUPS
    if len(set(groups)) != len(groups) or any(group not in supported for group in groups):
        raise ValueError('Invalid guidance groups in cases.json')
    DOSE_STAGES = [groups]
    if DEPTH_READOUT or DEPTH_DIRECT or any(SUPPORTED_OFFICIAL_GROUPS[group]['depth'] for group in OFFICIAL_RG_GROUPS):
        DEPTH_HEAD = Path(HOST['environment']['POSEGUIDANCE_DEPTH_HEAD'])
    else:
        DEPTH_HEAD = None
DOSE = bool(DOSE_STAGES)
TRAJECTORIES_PER_CASE = 2 * sum(map(len, DOSE_STAGES)) if DOSE else 4 if VISIBLE_DIRECT else 2 if READOUT_3D or FIXED_SHAPE else 6 if SOURCE_FREE else 20 if WINDOW_STUDY else 18
TRAJECTORIES = TRAJECTORIES_PER_CASE * len(MANIFEST['cases']) + 2 * len(SHAPE_CONTROL_CASES)
READOUT_START_MIB = int(MEMORY['study_main_start'] * 1024)
MAIN_START_MIB = READOUT_START_MIB if READOUT_3D or FIXED_SHAPE or DOSE else int(MEMORY['dual_main_start']*1024)
WORKER_START_MIB = int(MEMORY['study_worker_start' if READOUT_3D or FIXED_SHAPE or DOSE else 'dual_worker_start']*1024)
SHARED_START_MIB = int(MEMORY['single_start']*1024)


class GPUStartupRetry(RuntimeError):
    pass


def write(name, data):
    path = ROOT / name
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def gpu_memory():
    rows = subprocess.check_output(['nvidia-smi', '--query-gpu=index,memory.total,memory.free',
                                    '--format=csv,noheader,nounits'], text=True)
    return [dict(zip(('index', 'total_mib', 'free_mib'), map(int, line.split(','))))
            for line in rows.splitlines() if line.strip()]


def gpu_mode():
    """Read gpu_mode.json at every scheduling attempt, so the mode can be changed while the batch waits or runs.

    {"mode": "auto" | "dual" | "single", "gpus": [0, 1]}
      auto   - two GPUs if possible, otherwise share one GPU at host.json's threshold (default 43 GiB)
      dual   - only two GPUs
      single - only one GPU (SDXL + HybrIK share it)
      gpus   - optional list of GPU indices this batch may use
    """
    default = dict(mode='single' if SINGLE_GPU else MANIFEST.get('gpu_mode', 'auto'), gpus=[0, 1])
    path = ROOT / 'gpu_mode.json'
    try:
        data = dict(default, **json.loads(path.read_text())) if path.is_file() else default
    except (ValueError, TypeError) as error:
        print('IGNORING INVALID gpu_mode.json:', error, flush=True)
        data = default
    if data['mode'] not in ('auto', 'dual', 'single'):
        print('IGNORING UNKNOWN GPU MODE', data['mode'], flush=True)
        data = default
    data['gpus'] = [int(g) for g in data.get('gpus') or [0, 1]]
    return data


def select_devices(gpus, available):
    setting = gpu_mode()
    allowed = [gpu for gpu in gpus if gpu['index'] in setting['gpus']]
    main_min = MAIN_START_MIB
    worker_min = WORKER_START_MIB
    if setting['mode'] in ('auto', 'dual'):
        main = [gpu for gpu in allowed if gpu[available] >= main_min]
        if main:
            a = max(main, key=lambda gpu: gpu[available])
            other = [gpu for gpu in allowed if gpu['index'] != a['index'] and gpu[available] >= worker_min]
            if other:
                return a['index'], max(other, key=lambda gpu: gpu[available])['index']
    if setting['mode'] in ('auto', 'single'):
        single = [gpu for gpu in allowed if gpu[available] >= SHARED_START_MIB]
        if single:
            index = max(single, key=lambda gpu: gpu[available])['index']
            return index, index
    return None


def model_config(devices):
    model = json.loads((ROOT / 'project/model_manifest.json').read_text())['model']
    snapshot = Path(HOST['paths']['sdxl_snapshot'])
    hybrik = Path(HOST['paths']['hybrik_repo'])
    config = dict(sdxl_snapshot=str(snapshot),
                  spatial_head=HOST['paths']['spatial_head'],
                  nrdf_checkpoint=HOST['paths']['nrdf_checkpoint'],
                  frozen_text_conditions=str(ROOT / 'text_conditions.npz'),
                  main_gpu=devices[0], worker_gpu=devices[1],
                  hybrik=dict(repo=str(hybrik), python=str(ENVIRONMENTS / 'hybrik/bin/python'),
                              config=str(hybrik / 'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                              checkpoint=str(hybrik / 'pretrained_models/hybrik_hrnet.pth')))
    paths = [MAIN_PYTHON, EVAL_PYTHON, *(snapshot / file for file in model['files'])]
    paths.extend(Path(config[key]) for key in ('spatial_head', 'nrdf_checkpoint', 'frozen_text_conditions'))
    paths.extend(Path(config['hybrik'][key]) for key in ('python', 'config', 'checkpoint'))
    if (DEPTH_READOUT or DEPTH_DIRECT or OFFICIAL_RG) and DEPTH_HEAD is not None:paths.append(DEPTH_HEAD)
    if KEYPOINT_STUDY:paths.append(KEYPOINT_HEAD)
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(path)
    return config


def check_space():
    minimum_gib = max(20, (TRAJECTORIES + 2) // 3)
    if shutil.disk_usage(BASE).free < minimum_gib * 2**30:
        raise RuntimeError(f'Need {minimum_gib} GiB free for frames and pose GIFs')


def depth_direct_references(case):
    if KEYPOINT_STUDY:
        from analyze_depth_readout import validate_depth_references
        from run_case import validate_keypoint_reference
        reference, targets, _ = validate_depth_references(ROOT, case)
        archived = ROOT / 'reference_b0_readout' / case.replace('/', '_')
        validate_keypoint_reference(archived, case)
    else:
        from analyze_depth_direct import validate_references
        reference, targets, _, _, _ = validate_references(ROOT, case)
        archived = None
    return reference, targets, archived


def dependency_status():
    name=MANIFEST.get('run_after')
    if name is None:return None
    if not isinstance(name,str) or not name or name in ('.','..') or '/' in name or '\\' in name:
        raise ValueError('run_after must name a sibling batch')
    previous=BASE/name
    if previous.resolve()==ROOT.resolve():raise ValueError('Batch cannot run after itself')
    if any((previous/marker).is_file() for marker in ('complete.json','failure.json')):return None
    return dict(reason='waiting for run_after batch '+name+' (complete.json or failure.json)',
                run_after=name,dependency_directory=str(previous))


def queue_lock_path():
    # Existing batches keep their historical locks; new dependency queues coexist
    # with those processes and still serialize their own duplicate submissions.
    if SPLIT_SPATIAL or MANIFEST.get('run_after') is not None:return ROOT/'queue.lock'
    name=('dose_queue.lock' if DOSE else 'fixed_shape_queue.lock' if FIXED_SHAPE else
          'visible_direct_queue.lock' if VISIBLE_DIRECT else 'readout_3d_queue.lock' if READOUT_3D else
          'source_free_queue.lock' if SOURCE_FREE else 'readout_window_queue.lock' if WINDOW_STUDY else
          'public_tennis_surf_queue.lock')
    return BASE/name


def start():
    dependency_status()  # Validate dependency before detaching.
    if T4 or SPLIT_SPATIAL:
        from prepare_t4_targets import validate_baseline,validate_prepared
        for name in MANIFEST['cases']:
            source=MANIFEST.get('t4_teacher_source',{}).get(name)
            if source is None:raise ValueError('Review T4 overlays and select t4_teacher_source: '+name)
            validate_baseline(ROOT,name);validate_prepared(ROOT,name,source)
    if READOUT_OCCLUDED:
        from prepare_t4_targets import validate_readout_occluded,validate_baseline
        for name in MANIFEST['cases']:
            validate_baseline(ROOT,name)
            validate_readout_occluded(ROOT,name,HOST['environment'].get('POSEGUIDANCE_HOST_ALIAS'),MANIFEST)
    if ROBUST_HYBRIK:
        from prepare_robust_hybrik import validate_baseline,validate_robust_prepared
        for name in MANIFEST['cases']:
            if HIDDEN_NRDF:
                from analyze_hidden_nrdf import validate_references
                validate_references(ROOT,name)
                continue
            validate_baseline(ROOT,name)
            targets=validate_robust_prepared(ROOT,name)
            if TEACHER_TARGETS:
                from prepare_teacher_targets import validate_teacher_targets
                validate_teacher_targets(targets,name)
            if T4M_NRDF:
                from prepare_t4m_nrdf import validate_nrdf_targets
                validate_nrdf_targets(targets,name,ROBUST_HYBRIK_GROUPS)
    if DEPTH_READOUT:
        from analyze_depth_readout import validate_depth_references
        for name in MANIFEST['cases']:
            validate_depth_references(ROOT,name)
    if DEPTH_DIRECT:
        for name in MANIFEST['cases']:
            depth_direct_references(name)
    if OFFICIAL_RG:
        from analyze_official_rg import validate_official_references
        for name in MANIFEST['cases']:
            validate_official_references(ROOT, name)
    check_space()
    gpus = gpu_memory()
    capable = select_devices(gpus, 'total_mib')
    if capable is None:
        raise RuntimeError(f'Workstation GPU capacity is insufficient: {gpus}')
    model_config(capable)
    with queue_lock_path().open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (ROOT / 'batch.log').open('w') as log:
            child = subprocess.Popen([MAIN_PYTHON, '-u', '-B', __file__, '--wait-and-run'], cwd=ROOT,
                                     stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                     pass_fds=(lock.fileno(),), start_new_session=True)
        receipt = dict(root=str(ROOT), pid=child.pid, launched_epoch=time.time(),
                       cases=MANIFEST['cases'], generation_commit=MANIFEST['commit'],
                       trajectories=TRAJECTORIES, steps=100, seeds=[100, 101], status='queued',
                       window_study=WINDOW_STUDY, source_free=SOURCE_FREE, readout_3d=READOUT_3D,
                       training_images=MANIFEST.get('training_images',0), single_gpu_requested=SINGLE_GPU,
                       dual_main_start_mib=MAIN_START_MIB,fixed_shape=FIXED_SHAPE,
                       dose_stages=DOSE_STAGES,
                       shared_gpu_fallback_mib=SHARED_START_MIB,
                       gpu_memory_at_submission=gpus)
        write('launch.json', receipt)
        print('LAUNCHED ' + json.dumps(receipt), flush=True)


def wait_and_run():
    while True:
        dependency=dependency_status()
        if dependency is not None:
            write('waiting.json',dict(dependency,checked_epoch=time.time()))
            time.sleep(60)
            continue
        with (BASE / 'launcher.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                status = dict(reason='another experiment holds the launcher lock')
            else:
                gpus = gpu_memory()
                devices = select_devices(gpus, 'free_mib')
                if devices is not None:
                    check_space()
                    write('config.local.json', model_config(devices))
                    write('running.json', dict(main_gpu=devices[0], worker_gpu=devices[1], gpu_mode=gpu_mode(),
                                               shared_gpu=devices[0] == devices[1], started_epoch=time.time()))
                    (ROOT / 'waiting.json').unlink(missing_ok=True)
                    try:
                        run()
                    except GPUStartupRetry as error:
                        status = dict(reason=str(error), gpu_memory=gpu_memory())
                    else:
                        return
                    finally:
                        (ROOT / 'running.json').unlink(missing_ok=True)
                else:
                    setting = gpu_mode()
                    need = {'dual': f'{MAIN_START_MIB/1024:g} GiB on one GPU and {WORKER_START_MIB/1024:g} GiB on the other',
                            'single': f'{SHARED_START_MIB/1024:g} GiB on one GPU'}
                    reason = ('waiting for ' + (need[setting['mode']] if setting['mode'] != 'auto' else need['dual'] + ', or ' + need['single'])
                              + f" (mode {setting['mode']}, GPUs {setting['gpus']})")
                    status = dict(reason=reason, gpu_mode=setting, gpu_memory=gpus)
        write('waiting.json', dict(status, checked_epoch=time.time()))
        time.sleep(60)


def run_generation(command, env, log, dest):
    result = subprocess.run(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode and (READOUT_3D or FIXED_SHAPE or DOSE):
        failure=dest/'failure.json'
        error=json.loads(failure.read_text()).get('error','') if failure.is_file() else ''
        retry=result.returncode==GPU_RETRY_EXIT or is_memory_error(error) or 'Need5GiB free for HybrIK' in error
        if retry:
            if dest.exists():
                history=ROOT/'gpu_retry_history'
                history.mkdir(exist_ok=True)
                dest.rename(history/f'{dest.name}_{time.time_ns()}')
            raise GPUStartupRetry('CUDA memory unavailable; waiting to retry '+dest.name)
    result.check_returncode()


def fit_readout(env):
    path = ROOT / 'readout_3d_split.json'
    splits = json.loads(path.read_text())
    cases = splits['train'] + splits['validation']
    assert len(cases) == len(set(cases)) == MANIFEST['training_images']
    samples = ROOT / 'training_outputs'
    checkpoint = ROOT / 'readout_3d.pt'
    validation_path = checkpoint.with_suffix('.json')
    if checkpoint.is_file() and validation_path.is_file():
        return checkpoint
    with (ROOT / 'training.log').open('a') as log:
        for index, name in enumerate(cases):
            dest = samples/name
            if (dest/'readout_3d_samples.json').is_file() and (dest/'readout_3d_samples.npz').is_file():
                continue
            write('training_progress.json', dict(stage='collecting', complete=index, total=len(cases), case=name))
            print('COLLECT', name, file=log, flush=True)
            run_generation([MAIN_PYTHON, '-u', '-B', ROOT/'project/run_case.py', '--config', ROOT/'config.local.json',
                            '--case-dir', ROOT/'training_cases'/name, '--output', dest,
                            '--pose-python', EVAL_PYTHON, '--collect-readout-3d'],env,log,dest)
        write('training_progress.json', dict(stage='fitting', complete=len(cases), total=len(cases)))
        subprocess.run([MAIN_PYTHON, '-u', '-B', ROOT/'project/train_readout_3d.py', samples, path, checkpoint],
                       cwd=ROOT, env=dict(env,CUDA_VISIBLE_DEVICES=''), stdout=log, stderr=subprocess.STDOUT, check=True)
    validation = json.loads(validation_path.read_text())
    write('training_progress.json', dict(stage='trained', complete=len(cases), total=len(cases),
                 validation=validation['best'], constant_pose_mean_deg=validation['constant_pose_mean_deg']))
    return checkpoint


def run_dose(env):
    done = []
    for stage_index, groups in enumerate(DOSE_STAGES, 1):
        for name in MANIFEST['cases']:
            key = f'stage{stage_index}/{name}'
            dest = ROOT / 'outputs' / f'stage{stage_index}' / name.replace('/', '_')
            if (dest / 'pose_complete.json').is_file():
                done.append(key)
                continue
            print('START', key, ','.join(groups), flush=True)
            case = ROOT / 'cases' / name
            command = [MAIN_PYTHON, '-u', '-B', ROOT / 'project/run_case.py', '--config', ROOT / 'config.local.json',
                       '--case-dir', case, '--output', dest, '--pose-python', EVAL_PYTHON,
                       '--noise-fields', case / 'inputs/noise_fields.npz',
                       '--reference-conditioning', case / 'frozen_conditioning.npz',
                       '--depth-direct-study' if DEPTH_DIRECT else '--official-rg-study' if OFFICIAL_RG else '--depth-readout-study' if DEPTH_READOUT else '--robust-hybrik-study' if ROBUST_HYBRIK else '--readout-occluded-study' if READOUT_OCCLUDED else '--split-spatial-study' if SPLIT_SPATIAL else '--t4-study' if T4 else '--frozen-teacher-study' if FROZEN else '--washout-study' if WASHOUT else '--dose-study',
                       '--official-rg-groups' if OFFICIAL_RG else '--depth-readout-groups' if DEPTH_READOUT or DEPTH_DIRECT else '--robust-hybrik-groups' if ROBUST_HYBRIK else '--readout-occluded-groups' if READOUT_OCCLUDED else '--split-spatial-groups' if SPLIT_SPATIAL else '--t4-groups' if T4 else '--frozen-teacher-groups' if FROZEN else '--washout-groups' if WASHOUT else '--dose-groups', ','.join(groups)]
            if T4 or SPLIT_SPATIAL:
                from prepare_t4_targets import validate_prepared,validate_baseline
                source=MANIFEST.get('t4_teacher_source',{}).get(name)
                if source is None:raise ValueError('T4 teacher has not been selected: '+name)
                targets=validate_prepared(ROOT,name,source);reference=validate_baseline(ROOT,name)
                command.extend(['--visible-pose-file',targets/'visible_pose_hybrik.json',
                    '--fixed-target-dir',targets,'--t4-teacher-source',source,'--baseline-case',reference])
                if SPLIT_SPATIAL:command.extend(['--visible-support','full_outside_mask'])
            if READOUT_OCCLUDED:
                from prepare_t4_targets import validate_readout_occluded,validate_baseline
                targets=validate_readout_occluded(ROOT,name,HOST['environment'].get('POSEGUIDANCE_HOST_ALIAS'),MANIFEST)
                reference=validate_baseline(ROOT,name)
                command.extend(['--visible-pose-file',targets/'visible_pose_hybrik.json',
                    '--fixed-target-dir',targets,'--baseline-case',reference,
                    '--t4-teacher-source',MANIFEST['t4_teacher_source'][name]])
            if ROBUST_HYBRIK:
                if HIDDEN_NRDF:
                    from analyze_hidden_nrdf import validate_references
                    reference,_,_,targets=validate_references(ROOT,name)
                else:
                    from prepare_robust_hybrik import validate_robust_prepared,validate_baseline
                    targets=validate_robust_prepared(ROOT,name)
                    reference=validate_baseline(ROOT,name)
                command.extend(['--visible-pose-file',targets/'visible_pose_hybrik.json',
                    '--fixed-target-dir',targets,'--baseline-case',reference])
            if DEPTH_READOUT:
                from analyze_depth_readout import validate_depth_references
                reference,targets,_=validate_depth_references(ROOT,name)
                command.extend(['--visible-pose-file',targets/'visible_pose_hybrik.json',
                    '--fixed-target-dir',targets,'--baseline-case',reference,'--depth-head',DEPTH_HEAD])
            if DEPTH_DIRECT:
                reference,targets,archived=depth_direct_references(name)
                command.extend(['--visible-pose-file',targets/'visible_pose_hybrik.json',
                    '--fixed-target-dir',targets,'--baseline-case',reference,'--depth-head',DEPTH_HEAD])
                if archived is not None:
                    command.extend(['--b0-readout-reference',archived])
            if OFFICIAL_RG:
                from analyze_official_rg import validate_official_references
                reference,targets,_,_=validate_official_references(ROOT,name)
                command.extend(['--visible-pose-file',targets/'visible_pose_hybrik.json',
                    '--fixed-target-dir',targets,'--baseline-case',reference])
                if DEPTH_HEAD is not None:command.extend(['--depth-head',DEPTH_HEAD])
            dest.parent.mkdir(parents=True, exist_ok=True)
            with (ROOT / f'stage{stage_index}_{dest.name}.generation.log').open('a') as log:
                run_generation(command, env, log, dest)
            generation = json.loads((dest / 'complete.json').read_text())
            assert generation['trajectories'] == 2 * len(groups)
            assert all(row['initial_sha256'] == MANIFEST['initial_hashes'][name][str(row['seed'])] for row in generation['records'])
            shutil.copyfile(ROOT / 'evaluate_uncorrected.py', dest / 'evaluate_uncorrected.py')
            if T4 or SPLIT_SPATIAL or READOUT_OCCLUDED or ROBUST_HYBRIK or DEPTH_READOUT or DEPTH_DIRECT or OFFICIAL_RG:
                evaluator=dest/'evaluate_uncorrected.py';source=evaluator.read_text()
                if source.count('def dump(path,data):')!=1:raise RuntimeError('Unexpected evaluator insertion point')
                source=source.replace('def dump(path,data):',
                    'LABELS.update('+repr({label:label.replace('_',' ') for label in groups})+')\n\ndef dump(path,data):')
                evaluator.write_text(source)
            if FROZEN:
                # Labels are added only to the generated evaluator; historical evaluator stays unchanged.
                evaluator=dest/'evaluate_uncorrected.py'
                source=evaluator.read_text()
                if source.count('def dump(path,data):')!=1:raise RuntimeError('Unexpected evaluator label insertion point')
                source=source.replace('def dump(path,data):',
                    "LABELS.update({'T1_moving_direct':'T1 Moving Direct','T2_frozen_direct':'T2 Frozen Direct','T3_frozen_openpose_spatial':'T3 Frozen OpenPose Spatial'})\n\ndef dump(path,data):")
                evaluator.write_text(source)
            with (ROOT / f'stage{stage_index}_{dest.name}.pose.log').open('w') as log:
                subprocess.run([EVAL_PYTHON, '-u', '-B', dest / 'evaluate_uncorrected.py', *(['--all-steps'] if WASHOUT or FROZEN or T4 or SPLIT_SPATIAL or READOUT_OCCLUDED or ROBUST_HYBRIK or DEPTH_READOUT or DEPTH_DIRECT or OFFICIAL_RG else [])], cwd=ROOT,
                               env=dict(env, CUDA_VISIBLE_DEVICES=''), stdout=log, stderr=subprocess.STDOUT, check=True)
            evaluation = json.loads((dest / 'pose_complete.json').read_text())
            assert len(evaluation['results']) == 2 * len(groups)
            done.append(key)
            write('progress.json', dict(completed=done, stages=DOSE_STAGES))
    write('complete.json', dict(cases=done, trajectories=TRAJECTORIES, colour_correction_applied=False))


def run():
    done = []
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    if DOSE:
        return run_dose(env)
    checkpoint = fit_readout(env) if READOUT_3D else None
    resume_path = ROOT / 'fixed_shape_resume.json'
    resume = json.loads(resume_path.read_text()) if FIXED_SHAPE and resume_path.is_file() else {}
    for name in MANIFEST['cases']:
        print('START', name, flush=True)
        expected = TRAJECTORIES_PER_CASE + (2 if name in SHAPE_CONTROL_CASES else 0)
        dest = ROOT / 'outputs' / name.replace('/', '_')
        reference = ROOT / 'reference_cases' / dest.name
        case = reference / 'package' if WINDOW_STUDY else ROOT / 'cases' / name
        command = [MAIN_PYTHON, '-u', '-B', ROOT / 'project/run_case.py',
                   '--config', ROOT / 'config.local.json', '--case-dir', case, '--output', dest]
        if WINDOW_STUDY:
            command.extend(['--oracle-reproduction', '--guidance-window-study-from', reference])
        elif SOURCE_FREE:
            command.extend(['--pose-python', EVAL_PYTHON, '--noise-fields', case / 'inputs/noise_fields.npz'])
            if READOUT_3D:
                command.extend(['--readout-3d-checkpoint', checkpoint, '--readout-3d-only',
                                '--reference-conditioning', case / 'frozen_conditioning.npz'])
            elif VISIBLE_DIRECT:
                command.extend(['--visible-direct-study','--reference-conditioning',case/'frozen_conditioning.npz'])
            elif FIXED_SHAPE:
                command.extend(['--fixed-shape-study','--reference-conditioning',case/'frozen_conditioning.npz'])
                if name in SHAPE_CONTROL_CASES:
                    command.append('--fixed-shape-control')
                if name in resume:
                    previous = (ROOT / resume[name]).resolve(strict=True)
                    if not previous.is_relative_to(ROOT / 'recovery_history') or previous.name != dest.name:
                        raise ValueError('Unexpected archived fixed-shape case')
                    command.extend(['--reuse-fixed-shape-runs', previous])
        else:
            command.append('--oracle-reproduction')
        if (READOUT_3D or FIXED_SHAPE) and (dest/'pose_complete.json').is_file():
            done.append(name)
            continue
        with (ROOT / f'{dest.name}.generation.log').open('a' if READOUT_3D or FIXED_SHAPE else 'w') as log:
            run_generation(command,env,log,dest)
        generation = json.loads((dest / 'complete.json').read_text())
        assert generation['trajectories'] == expected
        if READOUT_3D or VISIBLE_DIRECT or FIXED_SHAPE:
            assert all(row['initial_sha256']==MANIFEST['initial_hashes'][name][str(row['seed'])] for row in generation['records'])
        if FIXED_SHAPE:
            if name not in SHAPE_CONTROL_CASES:
                assert hashlib.sha256((dest/'visible_spatial_support.png').read_bytes()).hexdigest()==MANIFEST['support_hashes'][name]
            assert (dest/'fixed_visible_shape.json').is_file()
        shutil.copyfile(ROOT / 'evaluate_uncorrected.py', dest / 'evaluate_uncorrected.py')
        with (ROOT / f'{dest.name}.pose.log').open('w') as log:
            subprocess.run([EVAL_PYTHON, '-u', '-B', dest / 'evaluate_uncorrected.py'], cwd=ROOT,
                           env=dict(env, CUDA_VISIBLE_DEVICES=''), stdout=log,
                           stderr=subprocess.STDOUT, check=True)
        evaluation = json.loads((dest / 'pose_complete.json').read_text())
        assert len(evaluation['results']) == expected and evaluation['focus_steps'] == list(range(40, 61))
        done.append(name)
        write('progress.json', dict(completed=done, trajectories=TRAJECTORIES_PER_CASE*len(done)+2*len(SHAPE_CONTROL_CASES.intersection(done))))
    write('complete.json', dict(cases=done, trajectories=TRAJECTORIES, colour_correction_applied=False))


if __name__ == '__main__':
    try:
        wait_and_run() if sys.argv[1:] == ['--wait-and-run'] else start()
    except BaseException:
        write('failure.json', dict(traceback=traceback.format_exc()))
        raise
