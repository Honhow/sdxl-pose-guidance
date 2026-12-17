"""Masked-only preparation. Crop provenance: run_teacher_benchmark.prepare_crops.
Teacher provenance: Service.read_geometry -> ArchivedService.fit(q24, False)
-> teacher_consensus.save_candidate('raw'). No NRDF rotation updates.
"""
from pathlib import Path
import shutil
import sys
import numpy as np
from coco100 import LANDMARKS, PILOT, inputs, isolate, old, selected_bones, digest, read_json, write_json

root = Path.cwd()


def main_person(poses, hole):
    """Largest visible extent. Keypoint count alone can select a background person."""
    def area(pose):
        points = np.array([[p.x*1024,p.y*1024] for p in pose.body.keypoints if p is not None]).reshape(-1,2)
        index = np.clip(points.astype(int),0,1023)
        points = points[~hole[index[:,1],index[:,0]]]
        return np.prod(np.ptp(points,axis=0)) if len(points)>1 else 0
    return [max(poses,key=area)] if len(poses) else poses


def crops(rows):
    import torch
    from controlnet_aux import OpenposeDetector
    from visible_pose import visible_geometry
    torch.set_num_threads(8)
    detector = OpenposeDetector.from_pretrained('lllyasviel/ControlNet').to('cpu')
    with torch.no_grad():
        for row in rows:
            image, mask = inputs(root,row)
            poses = detector.detect_poses(np.array(image), include_hand=False, include_face=False)
            if not old(row):
                poses = main_person(poses, np.asarray(mask)==255)
            visible, bbox = visible_geometry(poses, np.asarray(mask)==255)
            if old(row):
                np.testing.assert_array_equal(bbox,row['bbox'])
            write_json(root/'crops'/(row['id']+'.json'), dict(bbox=bbox,
                visible=sum(p is not None for p in visible), source='visible_geometry: masked RGB only'))


def make_service():
    import torch
    from prepare_bone3d_data import CleanHybrIK
    from run_teacher_consensus import ArchivedService
    from common import freeze_parameters

    class Raw(ArchivedService):
        def __init__(self):
            host, assets = read_json(root/'host.json'), read_json(root/'teacher_assets.json')
            CleanHybrIK.__init__(self,host,assets)
            self.device = 'cuda:0'
            self.visible_input_only = True
            path = host['paths']['nrdf_checkpoint']
            if digest(path) != assets['nrdf_sha256']:
                raise ValueError('Wrong NRDF checkpoint')
            self.nrdf = freeze_parameters(torch.jit.load(path,map_location=self.device))
    torch.cuda.set_per_process_memory_fraction(min(.95,4*1024**3/torch.cuda.mem_get_info()[1]))
    return Raw()


def prepare(service,row):
    import torch
    from native_crop import native_operator
    from t4_geometry import visible_points
    from teacher_consensus import save_candidate, hidden_children, GEOMETRY
    name = row['id']
    image, mask = inputs(root,row)
    rgb = np.asarray(image,np.float32)/255
    service.mask = np.asarray(mask)==255
    service.bbox = read_json(root/'crops'/(name+'.json'))['bbox']
    service.crop = native_operator(service.transform,rgb,service.bbox)
    geo,_,_ = service.read_geometry(torch.from_numpy(rgb.transpose(2,0,1)).cuda(),None)
    geo = {k:geo[k].cpu().numpy() for k in GEOMETRY}
    service.original_points = [None]*18
    raw,_ = service.fit(geo,geo['q24'],False)
    anchors = visible_points(raw['op'],service.mask,dilation=8)
    save_candidate(root,row,'raw',raw,hidden_children(raw['uv'],service.mask),anchors)
    src = root/'direct_teachers'/name/'raw'
    folder = root/'poses'/name
    if old(row):
        with np.load(folder/'P.npz') as ref, np.load(src/'P.npz') as current:
            for k in ('q24','uvtarget','openpose18_px','joints3d_m'):
                tol = .001 if k in ('uvtarget','openpose18_px') else 1e-5
                np.testing.assert_allclose(current[k],ref[k],atol=tol,rtol=0)
        if digest(src/'P.png') != digest(folder/'P.png'):
            raise ValueError('Raw target raster mismatch '+name)
        return
    folder.mkdir(exist_ok=True,parents=True)
    for k in ('P.png','P.npz','complete.json'):
        shutil.copyfile(src/k,folder/k)
    write_json(folder/'crop.json',dict(bbox=service.bbox))


def finalize(rows):
    from coco100 import visualize
    ready,skips = [],[]
    for row in rows:
        name = row['id']
        skip = root/'skips'/(name+'.json')
        if skip.exists() and not (root/'poses'/name/'crop.json').exists():
            skips.append(read_json(skip))
            continue
        folder = root/'poses'/name
        image,mask = inputs(root,row)
        if not old(row):
            row.update(read_json(folder/'crop.json'))
            with np.load(folder/'P.npz') as p:
                row['bones'] = selected_bones(mask,p['openpose18_px'])
            # Highlight only: visualize() colors links by their SMPL child joint.
            smpl = {op:j for j,op in LANDMARKS}
            row['chain'] = [0]+[smpl[b] for _,b in row['bones']]
        try:
            support = row['bones'] and visualize(folder,image,mask,row,root/'targets'/name)
        except ValueError as exc:
            if old(row) or str(exc) != 'Invalid SMPL torso length':
                raise
            support = False
        if not support:
            skips.append(dict(case=name,reason='No projected body band in hole'))
        else:
            ready.append(row)
    write_json(root/'skipped.json',skips)
    if not any(not old(r) for r in ready):
        raise ValueError('No usable new teachers')
    write_json(root/'ready.json',ready)


if __name__ == '__main__':
    isolate()
    from resource_guard import is_memory_error
    rows = read_json(root/'cases.json')
    mode = sys.argv[1]
    if mode=='finalize':
        finalize(rows)
    else:
        subset = [r for r in rows if (r['id'] in PILOT if 'pilot' in mode else not old(r))]
        if mode.startswith('crop'):
            crops(subset)
        else:
            try:
                service = make_service()
                for row in subset:
                    if not old(row) and (root/'poses'/row['id']/'crop.json').exists():
                        continue
                    try:
                        prepare(service,row)
                    except (ValueError,FloatingPointError,RuntimeError) as exc:
                        if old(row) or is_memory_error(exc):
                            raise
                        if isinstance(exc,RuntimeError) and not any(k in str(exc) for k in
                              ('projection depth','Invalid quaternion','parity failed','nonfinite')):
                            raise
                        write_json(root/'skips'/(row['id']+'.json'),dict(case=row['id'],reason=str(exc)))
                if 'pilot' in mode:
                    write_json(root/'pilot.json',dict(cases=PILOT,bbox_exact=True,raster_exact=True,
                                                     atol_px=.001,atol_q_m=1e-5))
            except Exception as exc:
                if is_memory_error(exc) or 'OutOfMemory' in type(exc).__name__:
                    raise SystemExit(75)
                raise
