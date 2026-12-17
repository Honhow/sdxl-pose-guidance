"""Evaluation only. Map COCO17 to the same 18 landmark slots as coco40."""
from common import read_json
from coco100 import digest

OP = (0,15,14,17,16,5,2,6,3,7,4,11,8,12,9,13,10)


def intersects(p,q,box):
    lo,hi = 0.,1.
    for j in (0,1):
        dv = q[j]-p[j]
        if dv==0:
            if not box[j]<=p[j]<box[j+2]:
                return False
        else:
            t,u = sorted((v-p[j])/dv for v in (box[j],box[j+2]))
            lo,hi = max(lo,t),min(hi,u)
    return lo<hi


def references(ev,rows,crops=None,annotations=None):
    crops = read_json(crops or ev/'crops40.json')
    annotations = annotations or ev/'annotations.json'
    if digest(annotations)!=crops['provenance']['annotations_sha256']:
        raise ValueError('COCO annotation version mismatch')
    db = read_json(annotations)
    lookup = {a['id']:a for a in db['annotations']}
    full = read_json(ev/'truth_openpose18.json')
    records = {}
    for row,crop in zip(rows[:40],crops['cases']):
        assert row['id']==crop['id']+'_full' and row['box']==crop['masks']['full']
        xy = full[crop['id']]
        vis = lookup[crop['annotation_id']]['keypoints'][2::3]
        other = []
        for a,b in db['categories'][0]['skeleton']:
            i,j = OP[a-1],OP[b-1]
            if vis[a-1]==vis[b-1]==2 and [i,j] not in row['bones'] and [j,i] not in row['bones']:
                if xy[i]!=xy[j] and intersects(xy[i],xy[j],row['box']):
                    other.append([i,j])
        records[row['id']] = dict(limb=row['limb'],xy=xy,primary=row['bones'],secondary=other)
    if len(rows)>40:
        cases = read_json(ev/'cases_new.json')['cases']
        assert len(rows)==100 and len(cases)==60
        for row,case in zip(rows[40:],cases):
            name = row['id']
            assert case['id']==name and row['box']==case['box']
            data = read_json(ev/name/'keypoints.json')
            assert data['annotation_id']==case['annotation_id']
            xy = [None]*18
            for index,(x,y,v) in zip(OP,data['canvas_xyv']):
                if v==2:
                    xy[index] = [x,y]
            r = dict(limb=case['limb'],xy=xy)
            for metric in ('primary','secondary'):
                r[metric] = [[OP[i],OP[j]] for i,j in case[metric+'_bones']]
                for i,j in r[metric]:
                    assert xy[i] and xy[j] and xy[i]!=xy[j] and intersects(xy[i],xy[j],row['box'])
            assert len(r['primary'])==2
            records[name] = r
    return records
