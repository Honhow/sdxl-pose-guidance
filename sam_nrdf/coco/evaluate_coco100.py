"""After download: python evaluate_coco100.py merge BATCH COCO40 (local only)."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw
from common import write_csv
from coco100 import (SEEDS, OLD, LANDMARKS, angle, digest, labels, old, read_json,
                     reused, run_dir, write_json)
from resource_guard import is_memory_error

root = Path.cwd()
KEYS = ('P_deg','B0_deg','S3_deg','S3_minus_B0_deg')


def evaluate(rows,n):
    import torch
    from prepare_bone3d_data import CleanHybrIK
    from kp25d_oracle import target_points
    torch.cuda.set_per_process_memory_fraction(min(.95,4*1024**3/torch.cuda.mem_get_info()[1]))
    reader = CleanHybrIK(read_json(root/'host.json'),read_json(root/'teacher_assets.json'))
    # COCO includes ear-to-shoulder edges. Recover their endpoints using the
    # exact SMPL vertex convention of the teacher, without a second image read.
    from torch_geometry import mquat
    from hybrik_service import Service
    capture = {}
    def remember(module, args, output):
        capture['pose'] = output.pred_theta_mats.detach()
        capture['beta'] = output.pred_shape.detach()
    reader.model.register_forward_hook(remember)
    for row in rows:
        for seed in SEEDS:
            if reused(n,row,seed):
                continue
            for label in labels(n):
                dest = run_dir(root,row,seed,label)
                path = dest/'final_harmonized.png'
                cache = dest/'hybrik.json'
                sha = digest(path)
                if cache.exists() and read_json(cache)['sha256']==sha and 'op18' in read_json(cache):
                    continue
                result = reader(Image.open(path),row['bbox'])
                _,xyz = target_points(result)
                with torch.no_grad():
                    geo = {k:torch.as_tensor(result[k],device='cuda',dtype=torch.float32)
                           for k in ('root','focal','principal')}
                    geo.update(q24=mquat(capture['pose'].reshape(24,3,3)),beta=capture['beta'].reshape(10))
                    all_xy = Service.openpose_points(reader,geo,torch.tensor(result['uv'],dtype=torch.float64))
                write_json(cache,dict(sha256=sha,uv=result['uv'],xyz=xyz.tolist(),op18=all_xy.tolist()))


def check_pair(runs,seed,n):
    for run,label in zip(runs,labels(n)):
        if (run['label'],run['seed'],run['steps'])!=(label,seed,n):
            raise ValueError('Wrong pair')
    for key in ('input_sha256','mask_sha256','initial_sha256','noise_sha256','conditioning_sha256',
                'P_sha256','fixed_target_sha256','timesteps','head_sha256'):
        if runs[0][key]!=runs[1][key]:
            raise ValueError('Unpaired '+key)


def overview(rows,seed,n,out,archive=None):
    out.mkdir(exist_ok=True,parents=True)
    for page in range(0,len(rows),20):
        sheet = Image.new('RGB',(3200,10*348),'#202020')
        draw = ImageDraw.Draw(sheet)
        for index,row in enumerate(rows[page:page+20]):
            name = row['id']
            x,y = 1600*(index%2),348*(index//2)
            draw.text((x+5,y+5),f"{name}   seed {seed}   Original | Input | P | B0 | S3")
            src = archive if reused(n,row,seed) else root
            paths = [root/'evaluation_only'/name/'original.png',
                     root/'runtime_inputs'/name/'available_rgb.png',root/'targets'/name/'overlay.jpg']
            if src:
                paths.extend(run_dir(src,row,seed,k)/'final_harmonized.png' for k in labels(n))
            for col,path in enumerate(paths):
                with Image.open(path) as im:
                    sheet.paste(im.convert('RGB').resize((320,320)),(x+320*col,y+26))
        sheet.save(out/f'overview_seed{seed}_{page//20+1}.jpg',quality=93)


def op18(uv):
    xy = np.full((18,2),np.nan)
    for j,k in LANDMARKS:
        xy[k] = uv[j]
    xy[1] = (xy[2]+xy[5])/2
    return xy


def score(src,row,seed,n,truth):
    name = row['id']
    folders = [run_dir(src,row,seed,k) for k in labels(n)]
    runs = [read_json(p/'complete.json') for p in folders]
    check_pair(runs,seed,n)
    pose = root/'poses'/name
    if (runs[0]['input_sha256']!=row['rgb_sha256'] or runs[0]['mask_sha256']!=row['mask_sha256']
            or runs[0]['P_sha256']!=digest(pose/'P.npz') or runs[0]['fixed_target_sha256']!=digest(pose/'P.png')):
        raise ValueError('Input or teacher mismatch '+name)
    with np.load(pose/'P.npz') as data:
        points = [data['openpose18_px']]
    for p,run in zip(folders,runs):
        cache = read_json(p/'hybrik.json')
        if cache['sha256']!=run['files']['final_harmonized.png'] or digest(p/'final_harmonized.png')!=cache['sha256']:
            raise ValueError('Stale evaluation '+str(p))
        points.append(np.asarray(cache['op18']) if 'op18' in cache else op18(cache['uv']))
    gt = truth['xy']
    result = []
    for metric in ('primary','secondary'):
        for i,j in truth[metric]:
            delta = np.asarray(gt[j])-gt[i]
            values = {k:angle(xy[j]-xy[i],delta) for k,xy in zip(KEYS,points)}
            result.append(dict(case=name,seed=seed,limb=truth['limb'],cohort='old40' if old(row) else 'new60',
                               metric=metric,a=i,b=j,source=src.name,**values,
                               S3_minus_B0_deg=values['S3_deg']-values['B0_deg']))
    return result


def aggregate(bones):
    by_image = defaultdict(list)
    for r in bones:
        by_image[r['case'],r['seed'],r['metric']].append(r)
    paired,groups,all_seeds = [],defaultdict(list),defaultdict(list)
    for (name,seed,metric),items in by_image.items():
        main = by_image[name,seed,'primary']
        assert len(main)==2
        teacher = '<15' if np.mean([r['P_deg'] for r in main])<15 else '>=15'
        limb,cohort = items[0]['limb'],items[0]['cohort']
        means = {k:float(np.mean([r[k] for r in items])) for k in KEYS}
        entry = dict(case=name,seed=seed,metric=metric,limb=limb,cohort=cohort,teacher=teacher,
                     bones=len(items),**means)
        paired.append(entry)
        all_seeds[name,metric].append(entry)
        for l in ('all',limb):
            for c in ('all',cohort):
                for t in ('all',teacher):
                    groups[metric,seed,l,c,t].append(entry)
    totals = []
    for (metric,seed,l,c,t),items in groups.items():
        record = dict(metric=metric,seed=seed,limb=l,cohort=c,teacher=t,images=len(items))
        for k in KEYS:
            values = [r[k] for r in items]
            record[k] = float(np.mean(values))
            record[k+'_median'] = float(np.median(values))
        totals.append(record)
    multi = []
    for (name,metric),items in all_seeds.items():
        if {r['seed'] for r in items}!=set(SEEDS):
            continue
        row = dict(case=name,metric=metric,limb=items[0]['limb'],cohort=items[0]['cohort'],teacher=items[0]['teacher'])
        for k in KEYS:
            row[k+'_mean'] = float(np.mean([v[k] for v in items]))
            worst = max(items,key=lambda v:v[k])
            row[k+'_worst'],row[k+'_worst_seed'] = worst[k],worst['seed']
        multi.append(row)
    return paired,totals,multi


def summarize(rows,n,archive=None):
    out = root/'merged' if archive else root
    out.mkdir(exist_ok=True)
    from truth_coco100 import references
    truth = references(root/'evaluation_only',read_json(root/'cases.json'))
    if archive:
        if n!=20 or archive.name!=OLD or read_json(archive/'cases.json')!=read_json(root/'cases.json')[:40]:
            raise ValueError('Unexpected reuse source')
    bones = []
    for seed in SEEDS:
        if archive:
            overview(rows,seed,n,out,archive)
        for row in rows:
            src = archive if reused(n,row,seed) else root
            if src:
                bones.extend(score(src,row,seed,n,truth[row['id']]))
    pairs,stats,multi = aggregate(bones)
    count = 2*sum(p['metric']=='primary' for p in pairs)
    expected = sum(2 for row in rows for s in SEEDS if archive or not reused(n,row,s))
    if count!=expected or not count:
        raise ValueError('Incomplete pairs')
    for name,data in [('paired_bones',bones),('paired_images',pairs),('seed_stats',stats),('three_seeds',multi)]:
        write_csv(out/(name+'.csv'),data)
    report = dict(steps=n,paired_trajectories=count,skipped=read_json(root/'skipped.json'),
                  reuse=str(archive) if archive else None,unit='image within seed',results=stats)
    write_json(out/'summary.json',report)
    size = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    if size>(8 if n==20 else 15)*10**9:
        raise ValueError('Size limit exceeded')
    write_json(out/'complete.json',dict(steps=n,paired_trajectories=count,bytes=size,skipped=len(report['skipped'])))


if __name__=='__main__':
    mode = sys.argv[1]
    if mode=='merge':
        root = Path(sys.argv[2]).resolve()
    rows = read_json(root/'ready.json')
    n = read_json(root/'batch.json')['steps']
    if mode=='overview':
        overview([r for r in rows if not reused(n,r,int(sys.argv[2]))],int(sys.argv[2]),n,root)
    elif mode=='gpu':
        try:
            evaluate(rows[int(sys.argv[2])::2],n)
        except Exception as exc:
            if is_memory_error(exc) or 'OutOfMemory' in type(exc).__name__:
                raise SystemExit(75)
            raise
    elif mode in ('summary','merge'):
        summarize(rows,n,Path(sys.argv[3]).resolve() if mode=='merge' else None)
    else:
        raise ValueError(mode)
