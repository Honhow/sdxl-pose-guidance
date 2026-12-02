"""T4 pixel-space pose assembly. No model or CUDA dependencies."""
import numpy as np
from PIL import Image, ImageFilter
from geometry import LANDMARKS

# SMPL vertex landmarks, ordered nose, right eye, left eye, right ear, left ear.
FACE_VERTICES = (332, 6260, 2800, 4071, 583)
FACE_OPENPOSE = (0, 14, 15, 16, 17)
BODY_EDGES = ((1,2),(2,3),(3,4),(1,5),(5,6),(6,7),
              (1,8),(8,9),(9,10),(1,11),(11,12),(12,13))
EDGES = BODY_EDGES + ((1,0),(0,14),(14,16),(0,15),(15,17))

ROBUST_TRANSFORMS = tuple((turns, flip) for turns in range(4) for flip in (False, True))
OPENPOSE_FLIP = (0,1,5,6,7,2,3,4,11,12,13,8,9,10,15,14,17,16)
SMPL_FLIP = (0,2,1,3,5,4,6,8,7,9,11,10,12,14,13,15,17,16,19,18,21,20,23,22)
ROBUST_TRUST_PX = 30.0
ROBUST_TEACHER_SOURCES = ('tta_start', 'consensus_anchor', 'robust')


def image_affine(width, height, turns, flip):
    """Pixel-center affine for np.rot90 followed by a horizontal flip."""
    axes, offset = (
        ([[1,0],[0,1]], [0,0]),
        ([[0,1],[-1,0]], [0,width-1]),
        ([[-1,0],[0,-1]], [width-1,height-1]),
        ([[0,-1],[1,0]], [height-1,0]),
    )[turns]
    axes, offset = np.asarray(axes), np.asarray(offset)
    if flip:
        axes[0] *= -1
        offset[0] = (height if turns % 2 else width) - 1 - offset[0]
    return axes, offset


def transform_image(rgb, bbox, turns, flip):
    transformed = np.rot90(rgb, turns)
    if flip:
        transformed = transformed[:, ::-1]
    axes, offset = image_affine(rgb.shape[1], rgb.shape[0], turns, flip)
    corners = np.asarray(bbox).reshape(2, 2) @ axes.T + offset
    return np.ascontiguousarray(transformed), np.r_[corners.min(axis=0), corners.max(axis=0)].tolist()


def restore_points(points, axes, offset, flip, permutation=OPENPOSE_FLIP):
    points = (np.asarray(points) - offset) @ axes
    return points[list(permutation)] if flip else points


def mirror_smpl_local_rotations(rotations):
    """Reflect the local SMPL bases and exchange anatomical left/right labels."""
    mirror = np.diag([-1., 1., 1.])
    result = np.array(rotations[list(SMPL_FLIP)], copy=True)
    result[1:] = mirror @ result[1:] @ mirror
    return result


def restore_camera_pose(rotations, root, focal, principal, axes, offset, flip):
    """Undo the image transform in camera coordinates and in the SMPL local basis."""
    camera = np.eye(3)
    camera[:2, :2] = axes.T
    rotations = mirror_smpl_local_rotations(rotations) if flip else np.array(rotations, copy=True)
    if flip:
        mirror = np.diag([-1., 1., 1.])
        rotations[0] = rotations[0] @ mirror
    rotations[0] = camera @ rotations[0]
    return rotations, camera @ root, np.abs(axes.T) @ focal, (principal - offset) @ axes


def visible_deviation(points, anchors):
    if points is None:
        return None
    indices = [i for i, point in enumerate(anchors) if point is not None]
    if not indices:
        return None
    distances = np.linalg.norm(np.asarray(points)[indices] - np.asarray([anchors[i] for i in indices]), axis=-1)
    return float(np.median(distances)) if np.isfinite(distances).all() else None


def read_consensus(readings, mask, *, require_visible=True):
    readings = np.asarray(readings)
    if readings.shape != (len(ROBUST_TRANSFORMS), 18, 2) or not np.isfinite(readings).all():
        raise ValueError('Expected eight finite OpenPose18 readings in original image coordinates')
    consensus = np.median(readings, axis=0)
    visible = visible_points(consensus, mask)
    if not any(point is not None for point in visible):
        if require_visible:raise ValueError('No visible consensus joints')
        return consensus, visible, [None]*len(readings), None
    deviations = [visible_deviation(points, visible) for points in readings]
    return consensus, visible, deviations, int(np.argmin(deviations))


def robust_teacher_recipes(readings, consensus_visible, selected, mask):
    selected_visible = visible_points(readings[selected], mask)
    return {
        'tta_start': (selected, selected_visible, False),
        'consensus_anchor': (0, consensus_visible, True),
        'robust': (selected, consensus_visible, True),
    }


def robust_reading(points, single_anchors, consensus_anchors, *, direct_scheduled=False, gate=False):
    single = visible_deviation(points, single_anchors)
    consensus = visible_deviation(points, consensus_anchors)
    trusted = single is not None and single <= ROBUST_TRUST_PX
    consensus_trusted = consensus is not None and consensus <= ROBUST_TRUST_PX
    skipped = bool(direct_scheduled and gate and not trusted)
    reason = None
    if skipped:
        reason = 'invalid_visible_projection' if single is None else 'single_visible_median_above_threshold'
    return dict(single_visible_median_px=single, consensus_visible_median_px=consensus,
                trusted=trusted, consensus_trusted=consensus_trusted, direct_scheduled=direct_scheduled,
                direct_skipped=skipped, direct_skip_reason=reason)

def openpose18(uv24, face_uv):
    uv24, face_uv = np.asarray(uv24), np.asarray(face_uv)
    if uv24.shape != (24,2) or face_uv.shape != (5,2):
        raise ValueError('Expected SMPL24 and five mesh facial landmarks in pixels')
    points = np.empty((18,2), dtype=float)
    for sj, op in LANDMARKS: points[op] = uv24[sj]
    points[1] = (uv24[16] + uv24[17]) / 2
    points[list(FACE_OPENPOSE)] = face_uv
    if not np.isfinite(points).all(): raise ValueError('Nonfinite projected pose')
    return points

def dilate_mask(mask, pixels=8):
    return np.asarray(Image.fromarray(np.asarray(mask, np.uint8)*255).filter(
        ImageFilter.MaxFilter(2*int(pixels)+1))) > 127

def visible_points(points, mask, dilation=8):
    hidden = dilate_mask(mask, dilation); h,w = hidden.shape
    result = []
    for point in points:
        x,y = np.asarray(point, float)
        valid = np.isfinite([x,y]).all() and 0 <= x < w and 0 <= y < h
        result.append([float(x),float(y)] if valid and not hidden[int(y),int(x)] else None)
    return result

def normalized(points, width=1024, height=1024):
    return [None if p is None else dict(x=float(p[0])/width,y=float(p[1])/height) for p in points]

def pixels(points, width=1024, height=1024):
    return [None if p is None else [float(p['x'])*width,float(p['y'])*height] for p in points]

def stitch(visible, teacher):
    """Keep all visible anchors; attach missing chains using scaled teacher vectors."""
    teacher = np.asarray(teacher, float)
    if teacher.shape != (18,2) or not np.isfinite(teacher).all():
        raise ValueError('Invalid teacher OpenPose18')
    ratios = []
    for a,b in BODY_EDGES + ((2,5),(8,11)):
        length = np.linalg.norm(teacher[b]-teacher[a])
        if visible[a] is not None and visible[b] is not None and length > 1e-6:
            ratios.append(np.linalg.norm(np.asarray(visible[b])-visible[a])/length)
    if not ratios: raise ValueError('No visible bone pair for teacher scale; inspect preparation')
    scale = float(np.median(ratios))
    if not np.isfinite(scale) or scale <= 0: raise ValueError('Invalid visible bone scale')
    result = [None if p is None else np.array(p,float) for p in visible]
    queue = [j for j,p in enumerate(result) if p is not None]; attached=[]
    for a in queue:
        for x,y in EDGES:
            b = y if x == a else x if y == a else None
            if b is None or result[b] is not None: continue
            result[b] = result[a] + scale*(teacher[b]-teacher[a])
            queue.append(b); attached.append(dict(parent=a,child=b,length_px=float(np.linalg.norm(result[b]-result[a]))))
    if any(p is None for p in result): raise ValueError('No visible ancestor for target')
    return [p.tolist() for p in result], dict(scale=scale,scale_ratios=[float(r) for r in ratios],attachments=attached)

def masked_bones(points, mask):
    hidden = dilate_mask(mask); h,w = hidden.shape
    bones=[]
    for a,b in BODY_EDGES:
        x,y = points[b]
        if 0 <= x < w and 0 <= y < h and hidden[int(y),int(x)]: bones.append((a,b))
    if not bones: raise ValueError('No masked limb bones in input HybrIK; inspect the overlay')
    return bones

def direction_errors(points, target, bones):
    angles=[]
    for a,b in bones:
        if any(p is None for p in (points[a],points[b],target[a],target[b])): continue
        u,v = np.asarray(points[b])-points[a],np.asarray(target[b])-target[a]
        norm=np.linalg.norm(u)*np.linalg.norm(v)
        if norm > 1e-8: angles.append(float(np.degrees(np.arccos(np.clip(np.dot(u,v)/norm,-1,1)))))
    return dict(mean_deg=float(np.mean(angles)) if angles else None,per_bone_deg=angles,
                matched=len(angles),wanted=len(bones))
