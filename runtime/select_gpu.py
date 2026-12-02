"""Prefer separate GPUs for two existing environments; never terminate other jobs."""
import argparse,json,math,os,subprocess,sys
from pathlib import Path
GIB=1024**3
SHARED_START_MIB=43*1024
SHARED_RESERVE_GIB=9.5  # HybrIK's 8 GiB allocator cap plus 1.5 GiB of overhead.
GPU_RETRY_EXIT=75

# All values are GiB. Keep the historical workstation2 defaults, including the
# stricter scheduler thresholds used by dose/frozen/readout studies.
DEFAULT_MEMORY_GIB=dict(dual_main_start=25.5, dual_worker_start=7.,
    study_main_start=28., study_worker_start=10., single_start=43.,
    allocation_min=24.5, allocation_shared_min=34., allocation_reserve=1.5,
    allocation_shared_reserve=9.5, resource_guard_min=24.5,
    hybrik_start=5., hybrik_limit=8.)


def _host_overrides(path):
    if not path.is_file():return {}
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or set(data)-{'paths','environment','memory_gib'}:
        raise ValueError(f'Invalid host configuration: {path}')
    return data


def memory_config(host_path=None):
    """Use an explicit batch host.json, or the path inherited by child processes."""
    path=host_path if host_path is not None else os.environ.get('POSEGUIDANCE_HOST_CONFIG')
    override=_host_overrides(Path(path)).get('memory_gib',{}) if path else {}
    if not isinstance(override,dict) or set(override)-set(DEFAULT_MEMORY_GIB):
        raise ValueError('Unknown host memory_gib setting')
    result=dict(DEFAULT_MEMORY_GIB,**override)
    for key,value in result.items():
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:
            raise ValueError(f'Invalid host memory_gib.{key}: {value!r}')
    return result


def load_host_config(root,revision):
    """Batch-local paths; absent host.json reproduces workstation2 verbatim."""
    root=Path(root).resolve();home=Path('/home/haohong');path=root/'host.json'
    data=_host_overrides(path)
    defaults=dict(sdxl_snapshot=str(root.parent/'hf_cache_web_colour/models--diffusers--stable-diffusion-xl-1.0-inpainting-0.1/snapshots'/revision),
        spatial_head=str(home/'readout_guidance/weights_sdxl/readout_sdxl_spatial_pose.pt'),
        nrdf_checkpoint=str(home/'readout_guidance/readout_smpl/nrdf_dist_jit.pt'),
        hybrik_repo=str(home/'HybrIK'),conda_envs=str(home/'miniconda3/envs'))
    paths=data.get('paths',{});environment=data.get('environment',{})
    if not isinstance(paths,dict) or set(paths)-set(defaults):raise ValueError('Unknown host paths setting')
    if any(not isinstance(v,str) or not v for v in paths.values()):raise ValueError('Host paths must be nonempty strings')
    if not isinstance(environment,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in environment.items()):
        raise ValueError('Host environment must map strings to strings')
    paths=dict(defaults,**{k:str((root/Path(v).expanduser()).resolve()) for k,v in paths.items()})
    return dict(paths=paths,environment=environment,memory_gib=memory_config(path))


class InsufficientFreeMemory(RuntimeError):
    pass


def choose(rows,request='auto',*,main_min_mib=None,worker_min_mib=None,host_path=None):
    memory=memory_config(host_path)
    if main_min_mib is None:main_min_mib=memory['dual_main_start']*1024
    if worker_min_mib is None:worker_min_mib=memory['dual_worker_start']*1024
    shared_start_mib=memory['single_start']*1024
    main=[r for r in rows if r['index'] in (0,1) and (request=='auto' or str(r['index'])==request) and r['free_mib']>=main_min_mib]
    if not main:raise RuntimeError(f'Need {main_min_mib/1024:g} GiB free for FP32 SDXL')
    a=max(main,key=lambda r:r['free_mib']);other=[r for r in rows if r['index']!=a['index'] and r['index'] in (0,1) and r['free_mib']>=worker_min_mib]
    if other:b=max(other,key=lambda r:r['free_mib'])
    elif a['free_mib']>=shared_start_mib:b=a
    else:raise RuntimeError(f'Need another GPU with {worker_min_mib/1024:g} GiB free, or {shared_start_mib/1024:g} GiB on the main GPU')
    return dict(main=a['index'],hybrik=b['index'],shared=a['index']==b['index'])
def allocation_plan(free,total,*,shared=None,host_path=None):
    if shared is None:
        shared=os.environ.get('HYBRIK_SHARED_GPU')=='1'
    memory=memory_config(host_path)
    reserve=int(memory['allocation_shared_reserve' if shared else 'allocation_reserve']*GIB)
    minimum=memory['allocation_shared_min' if shared else 'allocation_min']
    if free<minimum*GIB:
        raise InsufficientFreeMemory(f'After CUDA initialization {free/GIB:.2f} GiB is free; need {minimum:g} GiB for FP32 SDXL')
    limit=free-reserve
    return dict(initial_free_bytes=int(free),total_bytes=int(total),pytorch_allocator_limit_bytes=int(limit),
        fraction=limit/total,headroom_bytes=reserve,minimum_free_gib=minimum,shared_gpu=shared,note='No other process is stopped')
def main():
    p=argparse.ArgumentParser();p.add_argument('gpu',nargs='?',default='auto');a=p.parse_args()
    if a.gpu not in ('auto','0','1'):raise ValueError('Choose auto,0,1')
    raw=subprocess.run(['nvidia-smi','--query-gpu=index,memory.free,memory.total','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True).stdout
    rows=[dict(zip(('index','free_mib','total_mib'),map(int,s.strip().split(',')))) for s in raw.strip().splitlines()]
    print('GPU inventory: '+json.dumps(rows),file=sys.stderr);print(json.dumps(choose(rows,a.gpu)))
if __name__=='__main__':main()
