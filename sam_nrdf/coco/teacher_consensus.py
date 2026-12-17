"""Step-zero masked teachers. All sample paths here belong to the masked input package."""
import hashlib
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from teacher_benchmark_common import SIZE, digest, load_cases, load_images, read_json, write_json
from geometry import LANDMARKS, PARENTS, fk, mquat, qmat
from hybrik_service import render_pose
from plan import VISIBLE_SLACK_PX

METHODS = ('raw', 'nrdf1', 'nrdf3', 'nrdf10', 'stub', 'humr_mode', 'humr_stub')
CHAINS = {('right', 'arm'): (17, 19, 21), ('left', 'arm'): (16, 18, 20),
          ('right', 'leg'): (2, 5, 8), ('left', 'leg'): (1, 4, 7)}
SPORTS = {
    'ann_477320/arm': ('43b5bc997defc065e77e17e5fbb1f6a73154e2b9f34ff4eb5f3ca9b03f6550e3',
                       '6bfcb1cba69e41802e0b5e15cb697ad037c5516b9fac13f54f56688548580468',
                       '140a159b84410cdecbae0ca47c075aacba2e450553a8b102be476615d1490362'),
    'ann_430225/lower_right_region': ('f912488010bed62f92888a4ddfce3080679a2ac2a09af8a07c782749c4d38455',
                       'a76a9f693cf0d0d8170c3b243a711b5d783533e528f7e109405ba178f78f00ea',
                       'a1e7a1485dff92ea956bad42049dc324ec00fba726607eaef7dcaafdeeb1404c')}
GEOMETRY = ('q24', 'rest', 'root', 'focal', 'principal', 'beta')


def isolate_preparation(root):
    """Both teacher workers run with a read barrier even if a future adapter opens a reference."""
    protected = (root/'evaluation_only').resolve()
    def reject_reference(event,args):
        if event == 'open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if protected == path or protected in path.parents:
                raise PermissionError(f'Evaluation-only path opened during teacher preparation: {path}')
    sys.addaudithook(reject_reference)


def cases(root):
    runtime = root / 'runtime_inputs'
    for name, sha in [('cases.json', 'e0ab857a4b486dca9e887078f51d9d9e344ba4264c5554d5ee9e4fea2bf142f8'),
                      ('mask_tasks.json', '5ae4673ac1b97854b4e03b43f400e76fb45b4f07c245b2b922a9a54055d3e29e')]:
        if digest(runtime / name) != sha:
            raise ValueError(f'11-25 cohort changed: {name}')
    return load_cases(root) + [dict(id=k, rgb_sha256=v[0], mask_sha256=v[1]) for k,v in SPORTS.items()]


def masked_reading(root, case):
    image, mask = load_images(root, case)
    name = case['id']
    folder = root / 'masked_readings' / name
    humr = read_json(folder / 'humr.json')
    if name in SPORTS:
        path = folder / 'P_star.npz'
        if digest(path) != SPORTS[name][2] or humr['input_image_sha256'] != case['rgb_sha256']:
            raise ValueError(f'Masked sports source mismatch: {name}')
        with np.load(path, allow_pickle=False) as data:
            geo = {k:data[k] for k in GEOMETRY}
            anchors = [None] * 18
            for joint, point in zip(data['known_smpl_indices'], data['known_anchors_px']):
                anchors[dict(LANDMARKS)[int(joint)]] = point.tolist()
            archived = dict(qtarget=data['qtarget'], uv=data['openposetarget'])
        chain = CHAINS['right', 'arm']
        mode = humr['points_px']
    else:
        path = folder / 'input_teacher.json'
        row = read_json(path)
        if (row['case'] != case or row['image_sha256'] != case['rgb_sha256'] or row['source'] != 'input'
                or row['seed'] is not None or row['teacher']['source_skeleton_used']
                or row['teacher']['full_source_rgb_used'] or humr['case'] != case
                or humr['input_teacher_sha256'] != digest(path)):
            raise ValueError(f'Masked benchmark source mismatch: {name}')
        geo = {k:np.asarray(row['input_geometry'][k], np.float32) for k in GEOMETRY}
        anchors = row['anchors_px']
        task = read_json(root / 'runtime_inputs/mask_tasks.json')[name]
        chain = CHAINS[task['side'], task['limb']]
        archived = dict(uv=np.asarray(row['nrdf_px']))
        mode = humr['hypotheses_px'][0]
    if humr['method'] != 'humr' or humr['mode_index'] != 0:
        raise ValueError('Expected the archived HuMR zero-latent mode')
    return image, np.asarray(mask) == 255, geo, anchors, chain, archived, humr, np.asarray(mode)


def hidden_children(uv, mask):
    xy = np.rint(uv).astype(int)
    valid = ((xy >= 0) & (xy < np.array(mask.shape[::-1]))).all(axis=1)
    hidden = np.zeros(len(xy), bool)
    hidden[valid] = mask[xy[valid, 1], xy[valid, 0]]
    hidden[0] = False
    return hidden


def detect_entry(rgb, hole, uv, chain):
    """Segment the exterior using the visible joint's local RGB appearance.

    Follow exterior straight segments from an observed joint to the one-pixel
    outer rim. Require matching colour along the segment and different colour
    on both sides near the rim. Reject separate, similarly supported crossings.
    No preferred camera direction. Return the last visible pixel.
    """
    rgb = np.asarray(rgb)
    height, width = hole.shape
    yy, xx = np.where(hole)
    x0, x1, y0, y1 = xx.min(), xx.max(), yy.min(), yy.max()
    rim = [(x,y) for y in (y0-1,y1+1) if 0 <= y < height for x in range(x0,x1+1)]
    rim += [(x,y) for x in (x0-1,x1+1) if 0 <= x < width for y in range(y0,y1+1)]
    rim = np.asarray(rim).reshape(-1, 2)
    hidden = hidden_children(uv, hole)
    reason = 'no_visible_parent'
    for parent, child in zip(chain, chain[1:]):
        anchor = uv[parent]
        ax, ay = np.rint(anchor).astype(int)
        if not (0 <= ax < width and 0 <= ay < height) or hole[ay,ax]:
            continue
        # A visible elbow/knee supersedes the proximal joint for a distal crossing.
        if child == chain[1] and not hidden[child]:
            continue
        radius = max(4, min(12, round(np.linalg.norm(uv[child]-anchor)*.06)))
        y, x = np.ogrid[max(0,ay-radius):min(height,ay+radius+1),
                        max(0,ax-radius):min(width,ax+radius+1)]
        valid = ((x-ax)**2 + (y-ay)**2 <= radius**2) & ~hole[y,x]
        patch = rgb[np.broadcast_to(y, valid.shape)[valid], np.broadcast_to(x, valid.shape)[valid]].astype(float)
        color = np.median(patch, axis=0)
        threshold = np.clip(np.median(np.linalg.norm(patch-color, axis=1))*2.5, 28, 72)
        scores = []
        reason = 'no_supported_exterior_segment'
        for end in rim:
            delta = end-anchor
            length = np.linalg.norm(delta)
            if not 6 <= length <= max(32, np.linalg.norm(uv[child]-anchor)*1.25):
                continue
            line = np.rint(np.linspace(anchor, end, int(length)+1)).astype(int)
            if hole[line[:,1],line[:,0]].any():
                continue
            normal = np.array([-delta[1],delta[0]]) / length
            inner = line[int(.55*length):]
            flanks = [np.rint(inner+s*radius*2.5*normal).astype(int) for s in (-1,1)]
            contrasts = []
            for flank in flanks:
                flank = flank[((flank >= 0) & (flank < [width,height])).all(1)]
                flank = flank[~hole[flank[:,1],flank[:,0]]]
                if len(flank) < len(inner)*.4:
                    break
                contrasts.append(np.mean(np.linalg.norm(rgb[flank[:,1],flank[:,0]]-color,axis=1)>threshold))
            if len(contrasts) < 2:
                continue
            match = np.linalg.norm(rgb[line[:,1],line[:,0]]-color,axis=1) <= threshold
            if match.mean() >= .80 and match[-3:].all() and min(contrasts) >= .65:
                scores.append((float(match.mean()+min(contrasts)), end))
        if scores:
            scores.sort(key=lambda pair: -pair[0])
            best, peak = scores[0]
            near = [end for score,end in scores if score >= best-.08]
            if any(np.linalg.norm(end-peak) > 2.5*radius for end in near):
                reason = 'ambiguous_exterior_segments'
                continue
            center = np.median(near, axis=0)
            point = min(near, key=lambda end: np.linalg.norm(end-center))
            return dict(found=True, parent=parent, child=child, anchor=anchor.tolist(), entry=point.tolist())
    return dict(found=False, reason=reason)


def steer(geo, entry):
    """Rotate the bone into the camera plane through both image rays."""
    rotations = qmat(geo['q24'])
    j, k = entry['parent'], entry['child']
    xyz = fk(geo['rest'], rotations) + geo['root']
    axis = xyz[j] / np.linalg.norm(xyz[j])
    ray = np.r_[(np.asarray(entry['entry'])-geo['principal'])/geo['focal'], 1.]
    tangent = ray - np.dot(ray,axis)*axis
    tangent /= np.linalg.norm(tangent)
    old = xyz[k]-xyz[j]
    old /= np.linalg.norm(old)
    along = np.clip(np.dot(old,axis), -1, 1)
    new = along*axis + max(np.sqrt(1-along**2), 1e-4)*tangent
    new /= np.linalg.norm(new)
    cross = np.cross(old,new)
    if np.linalg.norm(cross) < 1e-7 and np.dot(old,new) < 0:
        perpendicular = np.cross(axis,tangent)
        turn = 2*np.outer(perpendicular,perpendicular) - np.eye(3)
    else:
        v = np.array([[0,-cross[2],cross[1]],[cross[2],0,-cross[0]],[-cross[1],cross[0],0]])
        turn = np.eye(3) + v + v@v / max(1+np.dot(old,new), 1e-14)
    ancestors = np.eye(3)
    p = int(PARENTS[j])
    while p >= 0:
        ancestors = rotations[p] @ ancestors
        p = int(PARENTS[p])
    rotations[j] = ancestors.T @ turn @ ancestors @ rotations[j]
    return mquat(rotations).astype(np.float32)


def choose_humr(poses, entry):
    poses = np.asarray(poses)
    if poses.shape != (25,18,2) or not np.isfinite(poses).all():
        raise ValueError('Expected 25 finite HuMR hypotheses')
    if not entry['found']:
        return 0
    op = dict(LANDMARKS)
    bones = poses[:,op[entry['child']]] - poses[:,op[entry['parent']]]
    wanted = np.subtract(entry['entry'],entry['anchor'])
    denom = np.linalg.norm(bones,axis=1)*np.linalg.norm(wanted)
    if not (denom > 1e-8).any():
        raise ValueError('No valid projected HuMR bone')
    return int(np.argmax(np.divide(bones@wanted, denom, out=np.full(25,-np.inf), where=denom>1e-8)))


def nrdf_passes(first, project_previous):
    yield 1, first
    for n in range(2, 11):
        first = project_previous(first)
        yield n, first


def save_candidate(root, case, method, pose, hidden, anchors):
    """P and P* describe this one chosen pose for RGB, depth and Direct consumers."""
    folder = root / 'direct_teachers' / case['id'] / method
    folder.mkdir(parents=True, exist_ok=True)
    q, xyz, uv, op = (np.asarray(pose[k], np.float32) for k in ('q24','xyz','uv','op'))
    focal = pose['focal']
    if (q.shape != (24,4) or xyz.shape != (24,3) or uv.shape != (24,2) or op.shape != (18,2)
            or not all(np.isfinite(v).all() for v in pose.values()) or (xyz[:,2] <= 0).any()):
        raise ValueError('Invalid candidate geometry')
    np.testing.assert_allclose(xyz[:,:2]/xyz[:,2:]*focal+pose['principal'], uv, atol=.02)
    np.testing.assert_allclose(fk(pose['rest'],qmat(q))+pose['root'],xyz,atol=5e-5,rtol=0)
    depth = (xyz[:,2]-xyz[0,2])*focal[0]/xyz[0,2]/SIZE
    payload = {k:pose[k] for k in ('beta','root','focal','principal')}
    payload.update(q24=q, qtarget=q[1:22], uvtarget=uv)
    known = [(j,anchors[i]) for j,i in LANDMARKS if anchors[i] is not None]
    indices = np.array([j for j,_ in known], np.int64)
    anchors_px = np.array([a for _,a in known], np.float32).reshape(-1,2)
    raster = render_pose(op)
    np.savez_compressed(folder/'P.npz', **payload, points=np.column_stack((uv/SIZE,depth)),
                        hidden=hidden, joints3d_m=xyz, openpose18_px=op)
    np.savez_compressed(folder/'P_star.npz', **payload, rest=pose['rest'], q0=q[1:22], uv0=uv,
                        points=uv, openpose0=op, openposetarget=op,
                        known_smpl_indices=indices, known_anchors_px=anchors_px,target_raster=raster,
                        tolerance_px=np.linalg.norm(uv[indices]-anchors_px,axis=1)+VISIBLE_SLACK_PX)
    Image.fromarray(np.rint(raster*255).astype('uint8')).save(folder/'P.png')
    write_json(folder/'complete.json', dict(case=case['id'], teacher=method, source_sha256=case['rgb_sha256'],
               P_sha256=digest(folder/'P.npz'), P_star_sha256=digest(folder/'P_star.npz'),
               P_star_qtarget_sha256=hashlib.sha256(q[1:22].tobytes()).hexdigest(),
               P_rgb_sha256=digest(folder/'P.png')))
