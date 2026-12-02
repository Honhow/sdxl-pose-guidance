"""Analyze a washout batch with numpy + Pillow, without loading diffusion or HybrIK models."""
from pathlib import Path
import argparse,json
import numpy as np
from analyze_dose import analyze_case,summarize,write_csv


def retention(pre,post,cf,guided):
    values=(pre,post,cf,guided)
    if any(v is None or not np.isfinite(v) for v in values) or pre<=post:return None
    return float((cf-guided)/(pre-post))


def event_curves(records,horizon=5):
    events={}
    for record in records:
        key=(int(record['k']),record['branch'])
        rows=events.setdefault(int(record['s']),{})
        if key in rows:raise ValueError(f'Duplicate washout row s={record["s"]}, {key}')
        for field in ('L','angle_deg','sigma','timestep'):
            if not np.isfinite(record[field]):raise ValueError(f'Invalid {field} in washout row')
        rows[key]=record
    curves=[]
    for s,rows in sorted(events.items()):
        required={(0,'pre'),(0,'post')} | {(k,b) for k in range(1,horizon+1) for b in ('guided','counterfactual')}
        if set(rows)!=required:raise ValueError(f'Incomplete/unexpected washout rows for s={s}: {set(rows)^required}')
        pre,post=rows[(0,'pre')],rows[(0,'post')]
        for k in range(horizon+1):
            cf=pre if k==0 else rows[(k,'counterfactual')]
            guided=post if k==0 else rows[(k,'guided')]
            if cf['sigma']!=guided['sigma'] or cf['timestep']!=guided['timestep']:
                raise ValueError(f'Branch timestep/sigma mismatch: s={s}, k={k}')
            curves.append(dict(s=s,k=k,L_pre=pre['L'],L_post=post['L'],L_cf=cf['L'],L_g=guided['L'],
                angle_cf_deg=cf['angle_deg'],angle_g_deg=guided['angle_deg'],
                absolute_retained=cf['L']-guided['L'],retained=retention(pre['L'],post['L'],cf['L'],guided['L']),
                sigma=guided['sigma'],timestep=guided['timestep']))
    return curves


def analyze(root,source_dir=None,out=None):
    out=out or root/'analysis';out.mkdir(parents=True,exist_ok=True)
    curves=[];trajectories=[];steps=[]
    for dest in sorted((root/'outputs').glob('stage*/*')):
        if not (dest/'protocol.json').is_file():continue
        protocol=json.loads((dest/'protocol.json').read_text())
        t,s=analyze_case(dest,source_dir,dest.parent.name);trajectories+=t;steps+=s
        for path in sorted((dest/'observations').glob('*/washout.jsonl')):
            label,seed=path.parent.name.rsplit('_seed',1)
            records=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
            horizon=protocol.get('washout_study',{}).get('horizon',5)
            expected=protocol.get('washout_study',{}).get('groups',{}).get(label,{}).get('guided_steps')
            if expected is not None and {r['s'] for r in records}!=set(expected):
                raise ValueError(f'Missing/unexpected Direct events: {path}')
            for row in event_curves(records,horizon):
                curves.append(dict(stage=dest.parent.name,case=protocol['case'],label=label,seed=int(seed),**row))
    if not curves:raise ValueError('No washout events found under outputs/stage*/')
    groups=[]
    for label,k in sorted({(r['label'],r['k']) for r in curves}):
        rows=[r for r in curves if r['label']==label and r['k']==k]
        values=[r['retained'] for r in rows if r['retained'] is not None]
        groups.append(dict(label=label,k=k,retained_mean=float(np.mean(values)) if values else None,
            retained_median=float(np.median(values)) if values else None,n=len(values),events=len(rows)))
    write_csv(out/'washout_curves.csv',curves);write_csv(out/'washout_groups.csv',groups)
    write_csv(out/'dose_trajectories.csv',trajectories);write_csv(out/'dose_steps.csv',steps)
    dose_groups=summarize(trajectories);write_csv(out/'dose_groups.csv',dose_groups)
    (out/'dose_summary.json').write_text(json.dumps(dict(groups=dose_groups,trajectories=trajectories),indent=2)+'\n')
    return curves,groups


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path);parser.add_argument('--source-pose-dir',type=Path);parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    curves,groups=analyze(args.root,args.source_pose_dir,args.out)
    print(f'Analyzed {len(curves)} event points, {len(groups)} group points')


if __name__=='__main__':main()
