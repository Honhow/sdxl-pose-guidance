"""T4 dose metrics, fixed-target 2D angles, Spatial drops, and early teacher drift.

python analyze_t4.py BATCH [--source-pose-dir DIR] [--out DIR]
Reads the staged B0 data without modifying it; B0 is always first in tables.
"""
from pathlib import Path
import argparse,json,sys
import numpy as np
import analyze_dose as dose
from prepare_t4_targets import validate_baseline,validate_prepared

HERE=Path(__file__).resolve().parent
PROJECT=HERE/'project' if (HERE/'project').is_dir() else HERE.parent/'project'
sys.path.insert(0,str(PROJECT/'runtime'))
from geometry import LANDMARKS
from t4_geometry import direction_errors,pixels

LABELS=('B0_sdxl_baseline','T1h_moving_direct','T1h_front','T2h_frozen_direct',
        'T4a_fixed_every5','T4b_fixed_front','T4c_fixed_front_blur')

def npz(path):
    with np.load(path,allow_pickle=False) as f:return {k:f[k].copy() for k in f.files}

def uv_points(uv):
    points=[None]*18
    for sj,op in LANDMARKS:points[op]=uv[sj].tolist()
    points[1]=((uv[16]+uv[17])/2).tolist()
    return points

def analyze_steps(dest,tag,target_record,case,label,seed,provenance,components=False,*,
                  last_preview_step=100,teacher_steps=None):
    folder=dest/'observations'/tag;data=npz(folder/'hybrik_steps.npz')
    index={int(i)+1:k for k,i in enumerate(data['indices'])}
    if set(index)!=set(range(1,last_preview_step+1)):raise ValueError('Incomplete HybrIK preview history: '+str(folder))
    poses={r['tag']:{int(f['step']):f['selected_body_keypoints'] for f in r['frames']}
           for r in dose.read_json(dest/'pose_complete.json')['results']}[tag]
    if set(poses)!=set(range(1,101)):raise ValueError('Missing 100-step OpenPose: '+tag)
    target=target_record['points_px'];bones=target_record['masked_bones'];rows=[]
    final_path=folder/'final_hybrik.npz';final=npz(final_path) if final_path.is_file() else None
    used=npz(folder/'hybrik_targets.npz');used_index={int(i)+1:k for k,i in enumerate(used['indices'])}
    hashes=folder/'fixed_target_hashes.json'
    if label.startswith(('T4','V1_','V2_','R1_','R1b_','R2_','R2b_')):
        values=dose.read_json(hashes)
        if [v['step'] for v in values]!=list(range(1,101)) or len({v['sha256'] for v in values})!=1:
            raise ValueError('Fixed target hash trace failed: '+tag)
    for step in range(1,101):
        k=index.get(step);op=direction_errors(pixels(poses[step]),target,bones)
        hy=direction_errors(uv_points(data['uv0'][k]),target,bones) if k is not None else dict(mean_deg=None,matched=0)
        info=dose.read_json(folder/f'step_{step-1:03d}.json')
        # Direct constructs its actual teacher after Spatial. Keep the early-risk
        # comparison aligned with that teacher, rather than the log-only pre-state.
        actual='direct' in info
        teacher_angle=teacher_quat=None
        if k is not None and (teacher_steps is None or step in teacher_steps):
            teacher_uv=used['uvtarget'][used_index[step]] if actual else data['uvtarget'][k]
            teacher_q=used['qtarget'][used_index[step]] if actual else data['qtarget'][k]
            teacher_angle=direction_errors(uv_points(teacher_uv),uv_points(data['uvtarget'][index[20]]),bones)['mean_deg']
            teacher_quat=float(dose.quat_angle(teacher_q,data['qtarget'][index[20]]).mean())
        before=info.get('spatial_before');after=info.get('spatial_after')
        rows.append(dict(case=case,label=label,seed=seed,step=step,source_batch=provenance,
            openpose_to_fixed_target_deg=op['mean_deg'],openpose_bones_matched=op['matched'],
            hybrik_to_fixed_target_deg=hy['mean_deg'],hybrik_bones_matched=hy['matched'],bones_wanted=len(bones),
            spatial_before=before,spatial_after=after,
            spatial_drop_pct=100*(1-after/before) if before is not None and before>0 else None,
            teacher_to_step20_2d_deg=teacher_angle,teacher_to_step20_quat_deg=teacher_quat,
            teacher_comparison_source=('actual post-Spatial Direct teacher' if actual else
                'log-only pre-guidance teacher' if teacher_steps is None else None),
            fixed_target_sha256=info.get('fixed_target_sha256'),spatial_blur_sigma=info.get('spatial_blur_sigma'),
            hybrik_final_to_fixed_target_deg=direction_errors(final['openpose0'],target,bones)['mean_deg'] if step==100 and final else None,
            state_alignment='HybrIK/teacher pre-guidance; OpenPose post-guidance (step100 actual final); hybrik_final uses actual final'))
        if components:
            for part in ('visible','hidden'):
                key='spatial_'+part
                before,after=info.get(key+'_before'),info.get(key+'_after')
                rows[-1].update({key+'_before':before,key+'_after':after,
                    key+'_drop':before-after if before is not None and after is not None else None,
                    key+'_drop_pct':100*(1-after/before) if before is not None and before>0 and after is not None else None,
                    key+'_weight':info.get(key+'_weight'),key+'_pixels':info.get(key+'_pixels')})
            rows[-1]['spatial_components_alignment']=info.get('spatial_components_alignment')
    return rows

def main(labels=LABELS,prefix='t4',early_label='T1h_front',components=False,*,step_details=None,
         extra_final_fields=(),fixed_dose_reference=False,use_group_teacher_sources=False):
    LABELS=labels
    early_labels=(early_label,) if isinstance(early_label,str) else tuple(early_label)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path)
    p.add_argument('--source-pose-dir',type=Path);p.add_argument('--out',type=Path);args=p.parse_args()
    root=args.root.resolve();manifest=dose.read_json(root/'cases.json');out=args.out or root/'analysis';out.mkdir(parents=True,exist_ok=True)
    source_dir=args.source_pose_dir or root/'source_pose';trajectories=[];dose_steps=[];rows=[]
    sources_by_case={};paired_b0_angles={}
    for case in manifest['cases']:
        source=manifest.get('t4_teacher_source',{}).get(case)
        if source is None:raise ValueError('Unselected teacher: '+case)
        targets=validate_prepared(root,case,source);reference=validate_baseline(root,case)
        dest=root/'outputs/stage1'/case.replace('/','_')
        fresh=dose.read_json(dest/'protocol.json');prior=dose.read_json(reference/'protocol.json')
        for key in ('case','steps','cfg','strength','input_sha256','conditioning_sha256','seeds'):
            if fresh[key]!=prior[key]:raise ValueError('B0 reuse mismatch: '+key)
        if ({k:v for k,v in fresh['model'].items() if k!='snapshot'} !=
            {k:v for k,v in prior['model'].items() if k!='snapshot'}):
            raise ValueError('B0 reuse mismatch: model identity')
        if use_group_teacher_sources:
            sources_by_case[case]={LABELS[0]:source}
            sources_by_case[case].update({label:cfg['teacher_source']
                for label,cfg in fresh['readout_occluded_study']['groups'].items()})
        dose_reference=npz(targets/'seed100/teacher_input.npz')['uv0'] if fixed_dose_reference else None
        for origin,labels,provenance in ((reference,LABELS[:1],manifest.get('baseline_provenance',str(reference))),
                                         (dest,LABELS[1:],str(root))):
            ts,ds=dose.analyze_case(origin,source_dir,'stage1',uv_reference=dose_reference)
            ts=[dict(r,source_batch=provenance) for r in ts if r['label'] in labels]
            ds=[dict(r,source_batch=provenance) for r in ds if r['label'] in labels]
            if len(ts)!=2*len(labels):raise ValueError('Incomplete trajectories: '+str(origin))
            for label in labels:
                for seed in (100,101):
                    teacher=sources_by_case[case][label] if use_group_teacher_sources else source
                    target_record=dose.read_json(targets/f'seed{seed}'/f'target_{teacher}.json')
                    tag=f'{label}_seed{seed}'
                    step_rows=analyze_steps(origin,tag,target_record,case,label,seed,provenance,components=components)
                    if use_group_teacher_sources:
                        for row in step_rows:row['teacher_source']=teacher
                        key=(case,seed,teacher)
                        if teacher!=source and key not in paired_b0_angles:
                            b0=f'{LABELS[0]}_seed{seed}'
                            paired_b0_angles[key]=analyze_steps(reference,b0,target_record,case,LABELS[0],seed,
                                manifest.get('baseline_provenance',str(reference)))[-1]
                    if step_details is not None:step_details(origin,tag,targets,step_rows)
                    rows+=step_rows
            trajectories+=ts;dose_steps+=ds
    trajectories.sort(key=lambda r:(LABELS.index(r['label']),r['case'],r['seed']))
    rows.sort(key=lambda r:(LABELS.index(r['label']),r['case'],r['seed'],r['step']))
    groups=dose.summarize(trajectories);groups.sort(key=lambda r:LABELS.index(r['label']))
    angle_fields=('openpose_to_fixed_target_deg','hybrik_to_fixed_target_deg','hybrik_final_to_fixed_target_deg')
    final_fields=angle_fields+extra_final_fields
    for group in groups:
        final=[r for r in rows if r['label']==group['label'] and r['step']==100]
        for field in final_fields:
            values=[r[field] for r in final if r[field] is not None]
            group[field+'_mean']=float(np.mean(values)) if values else None;group[field+'_n']=len(values)
    # Every trajectory is compared with the paired B0 in the same image and seed.
    finals={(r['case'],r['label'],r['seed']):r for r in rows if r['step']==100}
    for row in trajectories:
        for field in final_fields:row[field]=finals[(row['case'],row['label'],row['seed'])][field]
        if use_group_teacher_sources:row['teacher_source']=sources_by_case[row['case']][row['label']]
    baseline={(r['case'],r['seed']):r for r in trajectories if r['label']==LABELS[0]}
    for row in trajectories:
        b0=baseline[(row['case'],row['seed'])]
        b0_angles=paired_b0_angles.get((row['case'],row['seed'],row.get('teacher_source')),b0)
        for field in ('closer_fraction','gap_to_previous_teacher_deg','final_mask_error_diag','wall_minutes')+final_fields:
            base=(b0_angles if field in angle_fields else b0)[field]
            row[field+'_minus_b0']=row[field]-base if row[field] is not None and base is not None else None
    for name,values in (('dose_trajectories',trajectories),('dose_steps',dose_steps),('dose_groups',groups),
                        (prefix+'_steps',rows),(prefix+'_groups',groups),
                        (prefix+'_spatial_steps',[r for r in rows if r['spatial_before'] is not None]),
                        (prefix+'_early_teachers',[r for r in rows if r['label'] in early_labels and r['step'] in (1,2,4)])):
        dose.write_csv(out/(name+'.csv'),values)
    summary=dict(groups=groups,trajectories=trajectories,
        baseline_provenance=manifest.get('baseline_provenance'),teacher_sources=manifest['t4_teacher_source'],
        notes=['B0 first; all groups use the same seed-specific selected fixed 2D target for angle evaluation',
               ('T1h' if early_label=='T1h_front' else ', '.join(early_labels))+' early teacher CSV includes steps 1,2,4 vs step20; quaternion angle averages all 21 joints',
               'B0 HybrIK at step100 is a pre-guidance preview; no new final inference is substituted',
               'Reused B0 dose teacher metrics retain historical OpenPose anchor construction',
               'Missing detections/source poses are null with matched/wanted counts; not zero'])
    if use_group_teacher_sources:
        summary['teacher_sources_by_case_and_group']=sources_by_case
        summary['notes'][0]='B0 first; paired angle deltas use B0 evaluated against each group\'s own seed-specific target'
    (out/(prefix+'_summary.json')).write_text(json.dumps(summary,indent=2)+'\n')
    print('Written',out,len(trajectories),'trajectories',len(rows),'steps')

if __name__=='__main__':main()
