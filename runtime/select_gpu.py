"""Prefer separate GPUs for two existing environments; never terminate other jobs."""
import argparse,json,os,subprocess,sys
GIB=1024**3
def choose(rows,request='auto'):
    main=[r for r in rows if r['index'] in (0,1) and (request=='auto' or str(r['index'])==request) and r['free_mib']>=41728]
    if not main:raise RuntimeError('Need40.75GiB free for FP32 SDXL repair run; waiting does not stop any other job')
    a=max(main,key=lambda r:r['free_mib']);other=[r for r in rows if r['index']!=a['index'] and r['index'] in (0,1) and r['free_mib']>=7168]
    if other:b=max(other,key=lambda r:r['free_mib'])
    elif a['free_mib']>=44032:b=a
    else:raise RuntimeError('Need another GPU with7GiB free,or43GiB on the main GPU; no job stopped')
    return dict(main=a['index'],hybrik=b['index'],shared=a['index']==b['index'])
def allocation_plan(free,total):
    reserve=6*GIB if os.environ.get('HYBRIK_SHARED_GPU')=='1' else int(1.5*GIB)
    if free<34*GIB:raise RuntimeError('Need34GiB free for FP32 SDXL after CUDA initialization')
    limit=free-reserve
    return dict(initial_free_bytes=int(free),total_bytes=int(total),pytorch_allocator_limit_bytes=int(limit),
        fraction=limit/total,headroom_bytes=reserve,minimum_free_gib=34.,note='No other process is stopped')
def main():
    p=argparse.ArgumentParser();p.add_argument('gpu',nargs='?',default='auto');a=p.parse_args()
    if a.gpu not in ('auto','0','1'):raise ValueError('Choose auto,0,1')
    raw=subprocess.run(['nvidia-smi','--query-gpu=index,memory.free,memory.total','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True).stdout
    rows=[dict(zip(('index','free_mib','total_mib'),map(int,s.strip().split(',')))) for s in raw.strip().splitlines()]
    print('GPU inventory: '+json.dumps(rows),file=sys.stderr);print(json.dumps(choose(rows,a.gpu)))
if __name__=='__main__':main()
