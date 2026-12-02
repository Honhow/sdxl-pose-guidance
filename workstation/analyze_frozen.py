"""Frozen-teacher trajectories; optionally reuse washout B0/W1 read-only."""
from pathlib import Path
import argparse,csv,json,sys
import numpy as np
from PIL import Image
import analyze_dose as dose

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if (HERE.parent/'project/runtime').is_dir() else HERE
sys.path.insert(0,str(ROOT/'project/runtime'))
# Read only the pure geometry functions, without importing the GPU/model runtime.
import ast
_tree=ast.parse((ROOT/'project/runtime/engine.py').read_text(encoding='utf-8'))
_names={'frozen_rotation_joints','frozen_bones','frozen_projection','openpose_turn_target'}
exec(compile(ast.Module(body=[n for n in _tree.body if isinstance(n,ast.FunctionDef) and n.name in _names],type_ignores=[]),
             'engine_geometry','exec'),globals())
from geometry import PARENTS,qmat

LABELS=('B0_sdxl_baseline','T1_moving_direct','T2_frozen_direct','T3_frozen_openpose_spatial')
REUSED={'B0_sdxl_baseline':'B0_sdxl_baseline','W1_direct_every5':'T1_moving_direct'}

def load_npz(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}

def pixels(points):
    return [None if p is None else [float(p['x'])*1024,float(p['y'])*1024] for p in points]

def geometry_at(data,k):
    geo={key:value[k] for key,value in data.items() if key!='indices'}
    if 'rest' not in geo:
        # Recover native rest offsets from saved camera-space joints and global rotations.
        # Translation cancels in each bone; no assets/model inference is needed.
        joints=geo['joints3d_hybrik'];local=qmat(geo['q24']);global_r=np.empty_like(local)
        rest=np.zeros((24,3));global_r[0]=local[0]
        for j in range(1,24):
            parent=PARENTS[j];global_r[j]=global_r[parent]@local[j]
            rest[j]=rest[parent]+global_r[parent].T@(joints[j]-joints[parent])
        geo['rest']=rest
    return geo

def pose_frames(dest,tag):
    path=dest/'inspection'/tag
    frames={int(p.stem.split('_')[1])+1:dose.read_json(p)['selected_body_keypoints'] for p in path.glob('pose_*.json')}
    if len(frames)<100:
        complete=dose.read_json(dest/'pose_complete.json')
        for row in complete['results']:
            if row['tag']==tag:frames.update({int(f['step']):f['selected_body_keypoints'] for f in row['frames']})
    if set(frames)!=set(range(1,101)):raise ValueError(f'Missing 100-step OpenPose: {dest}/{tag}')
    return frames

def direction_error(points,target,bones):
    mapping=dose.SMPL_TO_OPENPOSE;angles=[]
    for a,b in bones:
        oa,ob=mapping[a],mapping[b]
        if points[oa] is None or points[ob] is None or target[oa] is None or target[ob] is None:continue
        angle=dose.vector_angle(np.asarray(points[ob])-points[oa],np.asarray(target[ob])-target[oa])
        if angle is not None:angles.append(angle)
    return (float(np.mean(angles)) if angles else None),len(angles)

def analyze_trajectory(dest,tag,label,source_batch):
    folder=dest/'observations'/tag;data=load_npz(folder/'hybrik_steps.npz')
    index={int(i)+1:k for k,i in enumerate(data['indices'])}
    if set(index)!=set(range(1,101)):raise ValueError(f'Missing 100-step HybrIK: {folder}')
    mask=np.asarray(Image.open(dest/'package/inputs/mask.png').convert('L'))>127
    visible=pixels(dose.read_json(dest/'package/inputs/visible_pose.json')['points'])
    geo=geometry_at(data,index[20]);path=folder/'frozen_teacher.npz'
    qbar=load_npz(path)['qtarget'] if path.is_file() else geo['qtarget']
    np.testing.assert_allclose(qbar,geo['qtarget'],rtol=0,atol=0)
    rotations=frozen_rotation_joints(geo['uv0'],mask);bones=frozen_bones(rotations)
    if not bones:raise ValueError(f'No mapped masked limb: {folder}')
    frames=pose_frames(dest,tag);twenty=folder/'t3_target_020.json'
    if twenty.is_file():
        target_record=dose.read_json(twenty);target=target_record['target_points_px']
    else:
        uv=frozen_projection(geo,qbar,rotations)
        target,target_record=openpose_turn_target(pixels(frames[20]),visible,geo['uv0'],uv,bones)
    visible_ids=[j for j,p in enumerate(visible) if p is not None and not dose.inside(mask,p)]
    protocol=dose.read_json(dest/'protocol.json');seed=int(tag.rsplit('_seed',1)[1]);rows=[]
    for step in range(1,101):
        points=pixels(frames[step]);angle,n=direction_error(points,target,bones)
        drift=[np.linalg.norm(np.asarray(points[j])-visible[j]) for j in visible_ids if points[j] is not None]
        record=folder/f't3_target_{step:03d}.json'
        info=dose.read_json(record) if record.is_file() else {}
        rows.append(dict(case=protocol['case'],label=label,seed=seed,step=step,source_batch=str(source_batch),
            dist_to_frozen_deg=float(dose.quat_angle(data['q0'][index[step]],qbar)[rotations].mean()),
            openpose_to_target_deg=angle,openpose_bones_matched=n,openpose_bones_wanted=len(bones),
            visible_drift_px=float(np.mean(drift)) if drift else None,visible_matched=len(drift),visible_wanted=len(visible_ids),
            fallback=info.get('fallback'),target20_fallback=target_record['fallback'],
            delta_theta_deg=' '.join(str(b['delta_theta_deg']) for b in info.get('bones',[])),
            state_alignment='HybrIK pre-guidance; OpenPose saved post-guidance preview; step100 OpenPose final output'))
    return rows

def cases(batch):
    return {dose.read_json(p)['case']:p.parent for p in sorted((batch/'outputs').glob('stage*/*/protocol.json'))}

def summary(rows):
    output=[]
    for label in LABELS:
        group=[r for r in rows if r['label']==label]
        if not group:continue
        result=dict(label=label,trajectories=len({(r['case'],r['seed']) for r in group}))
        for field,steps in (('dist_to_frozen_deg',(20,25,50,55,100)),('openpose_to_target_deg',(20,55,100)),('visible_drift_px',(100,))):
            for step in steps:
                values=[r[field] for r in group if r['step']==step and r[field] is not None]
                for stat,fn in (('mean',np.mean),('median',np.median)):
                    result[f'{field}_{step}_{stat}']=float(fn(values)) if values else None
                result[f'{field}_{step}_n']=len(values)
        by={(r['case'],r['seed'],r['step']):r for r in group}
        for end in (55,100):
            values=[r['dist_to_frozen_deg']-by[(r['case'],r['seed'],end)]['dist_to_frozen_deg'] for r in group if r['step']==20]
            result[f'approach_20_{end}_mean']=float(np.mean(values))
        deltas=[float(v) for r in group for v in r['delta_theta_deg'].split()]
        result.update(fallback_steps=sum(r['fallback'] is True for r in group),
            delta_theta_abs_median=float(np.median(np.abs(deltas))) if deltas else None)
        output.append(result)
    return output

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root',type=Path)
    parser.add_argument('--reference-batch',type=Path);parser.add_argument('--source-pose-dir',type=Path)
    parser.add_argument('--out',type=Path);args=parser.parse_args()
    out=args.out or args.root/'analysis';out.mkdir(parents=True,exist_ok=True)
    new=cases(args.root);reference=cases(args.reference_batch) if args.reference_batch else {}
    if not new:raise ValueError('No frozen-teacher cases found')
    rows=[];trajectories=[];dose_steps=[]
    reference_csv=args.reference_batch/'analysis/dose_trajectories.csv' if args.reference_batch else None
    cached=list(csv.DictReader(reference_csv.open(newline='',encoding='utf-8-sig'))) if reference_csv and reference_csv.is_file() else []
    for name,dest in new.items():
        if args.reference_batch:
            if name not in reference:raise ValueError(f'Reference case missing: {name}')
            ref=reference[name]
            # Reuse requires identical inputs, conditions, noise, sampler and schedule settings.
            p,r=(dose.read_json(d/'protocol.json') for d in (dest,ref))
            for key in ('case','steps','cfg','strength','input_sha256','conditioning_sha256','seeds','model'):
                if p[key]!=r[key]:raise ValueError(f'Reference mismatch: {name} {key}')
            sources=((args.reference_batch,ref,REUSED),(args.root,dest,{k:k for k in LABELS[2:]}))
        else:
            sources=((args.root,dest,{k:k for k in LABELS}),)
        for batch,case,labels in sources:
            selected=[]
            for tagdir in sorted((case/'observations').iterdir()):
                if '_seed' not in tagdir.name:continue
                original=tagdir.name.rsplit('_seed',1)[0]
                if original not in labels:continue
                label=labels[original]
                new_run=dest/'runs'/f'T2_frozen_direct_seed{tagdir.name.rsplit("_seed",1)[1]}'/'complete.json'
                if args.reference_batch and batch==args.reference_batch and new_run.is_file():
                    old=dose.read_json(case/'runs'/tagdir.name/'complete.json');fresh=dose.read_json(new_run)
                    for key in ('initial_sha256','noise_sha256'):
                        if old[key]!=fresh[key]:raise ValueError(f'Reference mismatch: {name} {key}')
                rows+=analyze_trajectory(case,tagdir.name,label,batch);selected.append(original)
            if args.reference_batch and batch==args.reference_batch and cached:
                t=[dict(row) for row in cached if row['case']==name and row['label'] in labels];s=[]
                # Restore numeric types for dose.summarize().
                for row in t:
                    for key,value in list(row.items()):
                        if key in ('stage','case','label','bone','joints_compared'):continue
                        row[key]=float(value) if value else None
            else:t,s=dose.analyze_case(case,args.source_pose_dir,case.parent.name)
            for collection,destination in ((t,trajectories),(s,dose_steps)):
                for item in collection:
                    if item['label'] in labels:
                        item=dict(item,label=labels[item['label']],source_batch=str(batch));destination.append(item)
    expected=len(new)*8
    if len(trajectories)!=expected or len(rows)!=expected*100:raise ValueError('Incomplete four-group experiment')
    trajectories.sort(key=lambda r:(LABELS.index(r['label']),r['case'],int(r['seed'])))
    dose.write_csv(out/'frozen_steps.csv',rows);dose.write_csv(out/'frozen_groups.csv',summary(rows))
    dose.write_csv(out/'dose_trajectories.csv',trajectories);dose.write_csv(out/'dose_steps.csv',dose_steps)
    dose_groups=dose.summarize(trajectories)
    dose.write_csv(out/'dose_groups.csv',dose_groups)
    (out/'dose_summary.json').write_text(json.dumps(dict(groups=dose_groups,trajectories=trajectories),indent=2)+'\n')
    (out/'frozen_summary.json').write_text(json.dumps(dict(groups=summary(rows),trajectories=trajectories,
        reference_batch=str(args.reference_batch) if args.reference_batch else None,qbar='Per-trajectory pre-update step20 qtarget',
        direction_target='Per-trajectory fixed step20 OpenPose + projected frozen turn',
        timing='HybrIK pre-guidance vs saved OpenPose post-guidance; OpenPose step100 is final'),indent=2)+'\n')
    print('Written',out,':',len(trajectories),'trajectories,',len(rows),'steps')

if __name__=='__main__':main()
