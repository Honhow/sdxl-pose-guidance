"""CPU-only additive 3D export for an existing batch; never changes source NPZ files.

Run with /home/haohong/miniconda3/envs/hybrik/bin/python3.10 export_hybrik_3d.py BATCH.
Use the script deployed in the washout batch: imports come from project/runtime next
to this script. For the dose study, run from the washout batch directory and pass
the dose batch path as BATCH; its older runtime lacks smpl_joints3d.
Existing output JSON files are skipped. Projection parity is checked before creating each JSON.
"""
from pathlib import Path
import argparse,json,os,sys


def load_smpl(asset,model_path=None,regressor_path=None):
    import numpy as np
    import torch
    repo=Path(asset['repo']).resolve()
    sys.path.insert(0,str(repo))
    from hybrik.models.layers.smpl.SMPL import SMPL_layer
    model_path=Path(model_path or asset.get('smpl_model') or repo/'model_files/basicModel_neutral_lbs_10_207_0_v1.0.0.pkl')
    regressor_path=Path(regressor_path or asset.get('h36m_jregressor') or repo/'model_files/J_regressor_h36m.npy')
    if not model_path.is_file() or not regressor_path.is_file():
        raise FileNotFoundError(f'SMPL assets missing: {model_path}, {regressor_path}; use --smpl-model/--h36m-regressor')
    return SMPL_layer(str(model_path),h36m_jregressor=np.load(regressor_path),dtype=torch.float32).cpu().eval()


def export_one(path,smpl):
    import numpy as np
    from hybrik_service import smpl_joints3d,JOINTS3D_COORDINATES,JOINT_NAMES
    from geometry import PARENTS
    output=path.with_name('hybrik_joints3d.json')
    if output.exists():return False
    rows=[]
    with np.load(path,allow_pickle=False) as z:
        for index,step in enumerate(z['indices']):
            joints=smpl_joints3d(smpl,z['q24'][index],z['qtarget'][index],z['beta'][index],z['root'][index])
            errors={}
            for name,uv in (('joints3d_hybrik','uv0'),('joints3d_teacher','uvtarget')):
                xyz=joints[name]
                if not np.isfinite(xyz).all() or (xyz[:,2]<=0).any():raise ValueError(f'Invalid camera depth: {path}')
                projected=xyz[:,:2]/xyz[:,2:]*z['focal'][index]+z['principal'][index]
                errors[name]=float(np.linalg.norm(projected-z[uv][index],axis=-1).max())
                if errors[name]>=1:raise ValueError(f'Projection mismatch >= 1px: {path}, step {int(step)+1}, {errors}')
            rows.append(dict(index=int(step),step=int(step)+1,**{k:v.tolist() for k,v in joints.items()},
                uv0=z['uv0'][index].tolist(),uvtarget=z['uvtarget'][index].tolist(),
                maxvals=[float(v) if np.isfinite(v) else None for v in z['hybrik_maxvals'][index].reshape(-1)] if 'hybrik_maxvals' in z else None,
                projection_max_error_px=errors))
    data=dict(coordinates=JOINTS3D_COORDINATES,joint_names=list(JOINT_NAMES),parents=PARENTS.tolist(),steps=rows)
    payload=json.dumps(data,indent=2,allow_nan=False)+'\n'
    # Exclusive create: rerunning never overwrites an existing artifact.
    with output.open('x',encoding='utf-8') as stream:stream.write(payload)
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path);parser.add_argument('--smpl-model',type=Path);parser.add_argument('--h36m-regressor',type=Path)
    args=parser.parse_args();batch=args.batch.resolve()
    os.environ['CUDA_VISIBLE_DEVICES']=''
    sys.path.insert(0,str(Path(__file__).resolve().parent/'project/runtime'))
    import torch
    torch.set_num_threads(4)
    paths=sorted(batch.glob('outputs/**/observations/*/hybrik_targets.npz'))
    if not paths:raise SystemExit('No hybrik_targets.npz files found')
    models={};count=0
    for path in paths:
        if path.with_name('hybrik_joints3d.json').exists():continue
        case=path.parents[2];discovery=case/'discovery.json'
        if not discovery.is_file():discovery=batch/'discovery.json'
        asset=json.loads(discovery.read_text())['selected']
        key=json.dumps(asset,sort_keys=True)
        if key not in models:models[key]=load_smpl(asset,args.smpl_model,args.h36m_regressor)
        count+=int(export_one(path,models[key]))
        print('EXPORTED',path.parent,flush=True)
    print(f'Created {count} JSON files; source NPZ files unchanged')


if __name__=='__main__':main()
