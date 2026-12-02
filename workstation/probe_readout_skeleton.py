"""Offline reconstruction of SMPL joints from conditional pose and depth readouts."""
import argparse
from colorsys import rgb_to_hsv
import math
from pathlib import Path
from statistics import median
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import least_squares

PROJECT = Path(__file__).resolve().parent / 'project'
if not PROJECT.is_dir():
    PROJECT = Path(__file__).resolve().parents[1] / 'project'
sys.path.insert(0, str(PROJECT / 'runtime'))
from common import digest, read_json, write_csv, write_json
from depth_readout import fit_alignment, limb_geometry
from geometry import LANDMARKS, fk, project, qangles, qmat
from t4_geometry import direction_errors, pixels

COLORS = np.array([(255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),(85,255,0),
    (0,255,0),(0,255,85),(0,255,170),(0,255,255),(0,170,255),(0,85,255),(0,0,255),
    (85,0,255),(170,0,255),(255,0,255),(255,0,170),(255,0,85)]) / 255.
LINKS = [(1,2),(1,5),(2,3),(3,4),(5,6),(6,7),(1,8),(8,9),(9,10),(1,11),(11,12),
         (12,13),(1,0),(0,14),(14,16),(0,15),(15,17)]
KEYPOINT_THRESHOLD = .1


def color_components(image):
    """Separate saturated foreground into overlapping OpenPose hue bands."""
    pixels = [pixel for row in image for pixel in row]
    background = tuple(median(channel) for channel in zip(*pixels))
    shifted = [tuple(max(0., value-base) for value, base in zip(pixel, background))
               for pixel in pixels]
    chroma = [max(pixel) - min(pixel) for pixel in shifted]
    peak = sorted(chroma)[int(.998 * len(chroma))]
    noise = median(chroma)
    cutoff = max(.023, .10 * peak, noise + 4. * median(abs(value-noise) for value in chroma))
    bands = [{} for _ in COLORS]
    width = len(image[0])
    for index, (pixel, strength) in enumerate(zip(shifted, chroma)):
        if strength < cutoff or strength < .32 * max(pixel):
            continue
        hue = len(COLORS) * rgb_to_hsv(*pixel)[0]
        first = math.floor(hue)
        for color in (first, first+1):
            distance = abs(hue-color)
            if distance <= .78:
                bands[color % len(COLORS)][(index % width, index // width)] = (
                    strength * math.exp(-.5 * (distance/.47)**2))

    components = []
    for band in bands:
        pieces = []
        while band:
            point, weight = band.popitem()
            cluster = [(point, weight)]
            for (x, y), _ in cluster:
                for dx, dy in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)):
                    neighbor = (x+dx, y+dy)
                    strength = band.pop(neighbor, None)
                    if strength is not None:
                        cluster.append((neighbor, strength))
            if len(cluster) >= 3:
                pieces.append(cluster)
        components.append(pieces)
    return components, peak


def fit_color(cluster, peak):
    """Estimate a color blob's peak and, when elongated, its weighted centerline."""
    mass = sum(w for _, w in cluster)
    cx = sum(x*w for (x, _), w in cluster) / mass
    cy = sum(y*w for (_, y), w in cluster) / mass
    xx = sum(w*(x-cx)**2 for (x, _), w in cluster) / mass
    yy = sum(w*(y-cy)**2 for (_, y), w in cluster) / mass
    xy = sum(w*(x-cx)*(y-cy) for (x, y), w in cluster) / mass
    angle = .5 * math.atan2(2*xy, xx-yy)
    dx, dy = math.cos(angle), math.sin(angle)
    length_var = dx*dx*xx + 2*dx*dy*xy + dy*dy*yy
    width_var = max(0., xx+yy-length_var)
    top, strength = max(cluster, key=lambda item: item[1])
    bright = [(p, w) for p, w in cluster if w >= .78]
    clear_marker = len(bright) >= 3 and all(math.dist(p, top) <= 6. for p, _ in bright)
    local = bright if clear_marker else [(p, w**3) for p, w in cluster if math.dist(p, top) <= 2.8]
    total = sum(w for _, w in local)
    marker_xy = tuple(sum(p[i]*w for p, w in local)/total for i in (0,1))
    quality = min(1., strength/max(peak, .04))
    marker = (marker_xy, 1. if clear_marker else .42 * quality, [p for p, _ in local])
    if length_var < 2.2 or length_var < 2.1 * width_var:
        return None, marker
    projections = sorted((((x-cx)*dx+(y-cy)*dy, w) for (x, y), w in cluster))
    # Low weighted quantiles retain the visible ends without chasing thin background tails.
    ends = []
    cumulative = 0.
    for position, weight in projections:
        cumulative += weight
        if not ends and cumulative >= .035 * mass:
            ends.append((cx+position*dx, cy+position*dy))
        if cumulative >= .965 * mass:
            ends.append((cx+position*dx, cy+position*dy))
            break
    score = quality * min(1., .45 + math.dist(*ends)/18.)
    return (*ends, score, [p for p, _ in cluster]), marker


def choose_joints(limbs, markers):
    """Choose endpoints jointly on the OpenPose tree, then fuse their locations."""
    choices = [[None] + [xy for xy, _, _ in group] for group in markers]
    children = [[] for _ in markers]
    for link, (a, b) in enumerate(LINKS):
        children[a].append((b, link))
        for p, q, _, _ in limbs[link]:
            choices[a].extend((p, q))
            choices[b].extend((p, q))

    def edge_match(p, q, link):
        if p is None or q is None:
            return 0., None
        best = (-.18, None)
        if link >= 13 and math.dist(p, q) > 13.:
            return best
        # The shorter facial segments allow less endpoint displacement.
        radius_squared = 8.**2 if link >= 13 else 10.**2
        for a, b, weight, ink in limbs[link]:
            for x, y in ((a, b), (b, a)):
                penalty = (math.dist(p, x)**2 + math.dist(q, y)**2) / radius_squared
                score = weight * max(0., 1.-penalty)
                if score >= .20 and score > best[0]:
                    best = (score, (x, y, ink))
        return best

    def solve(joint):
        descendants = [(child, link, solve(child)) for child, link in children[joint]]
        states = []
        for point in choices[joint]:
            marker = max((m for m in markers[joint] if point is not None and math.dist(m[0], point) <= 3.5),
                         key=lambda m: m[1] * (1.-math.dist(m[0], point)/3.5), default=None)
            score = marker[1] * (1.-math.dist(marker[0], point)/3.5) if marker else 0.
            branches = []
            for child, link, options in descendants:
                best_score, edge, state = max(
                    ((value[0]+match[0], match, value) for value in options
                     for match in [edge_match(point, value[1], link)]), key=lambda result: result[0])
                score += best_score
                branches.append((child, edge, state))
            states.append((score, point, marker, branches))
        return states

    support = [[] for _ in markers]
    linked = [False for _ in markers]
    ink = set()

    def collect(joint, state):
        _, _, marker, branches = state
        if marker is not None:
            xy, strength, pixels = marker
            support[joint].append((xy, 2.5 * strength))
            ink.update(pixels)
        for child, (strength, edge), branch in branches:
            if edge is not None:
                p, q, pixels = edge
                linked[joint] = linked[child] = True
                support[joint].append((p, strength))
                support[child].append((q, strength))
                ink.update(pixels)
            collect(child, branch)

    collect(1, max(solve(1), key=lambda state: state[0]))
    points, confidence = [], []
    for joint, observations in enumerate(support):
        clear = next((marker for marker in markers[joint] if marker[1] == 1.), None)
        if clear is not None:
            points.append(clear[0])
            confidence.append(1.)
            ink.update(clear[2])
            continue
        if not linked[joint]:
            observations = []
        total = sum(w for _, w in observations)
        points.append(tuple(sum(p[i]*w for p, w in observations)/total for i in (0,1)) if total else None)
        confidence.append(min(1., total / 2.))
    return points, confidence, ink


def parse_color_pose(image):
    components, peak = color_components(image)
    limbs, markers = [], []
    for pieces in components:
        fits = [fit_color(cluster, peak) for cluster in pieces]
        lines = [line for line, _ in fits if line is not None]
        limbs.append(sorted(lines, key=lambda line: line[2], reverse=True)[:3])
        dots = [marker for _, marker in fits]
        markers.append(sorted(dots, key=lambda dot: dot[1], reverse=True)[:3])
    # In readouts the hue can drift by a palette interval along a leg. A long
    # segment can also span the knee when the colors of two bones bleed together.
    core = limbs.copy()
    for link in range(7, 12):
        nearby = [segment for neighbor in (link-1, link+1) if 6 <= neighbor <= 11 for segment in core[neighbor]]
        limbs[link] = core[link] + [(a, b, .70 * weight, ink) for a, b, weight, ink in nearby]
        for a, b, weight, ink in limbs[link][:]:
            if math.dist(a, b) > 20.:
                mid = tuple((x+y)/2 for x,y in zip(a,b))
                limbs[link].extend(((a, mid, .88*weight, ink), (mid, b, .88*weight, ink)))
    for link in range(13, len(LINKS)):
        limbs[link] = [line for line in limbs[link] if math.dist(line[0], line[1]) <= 13.]
    return choose_joints(limbs, markers)


def parse_pose(rgb):
    points, confidence, support = parse_color_pose(rgb.tolist())
    ink = np.zeros(rgb.shape[:2], dtype=bool)
    for x, y in support:
        ink[y, x] = True
    return np.array([p if p is not None else (np.nan, np.nan) for p in points]), np.asarray(confidence), ink


def parse_keypoints(heatmaps):
    """Decode OpenPose18 in checkpoint channel order using the raw peak score."""
    heatmaps = np.asarray(heatmaps, dtype=np.float32)
    if heatmaps.shape != (18, 128, 128) or not np.isfinite(heatmaps).all():
        raise ValueError('Expected finite OpenPose18 heatmaps at 128x128')
    flat = heatmaps.reshape(18, -1)
    peaks = flat.argmax(axis=1)
    confidence = flat[np.arange(18), peaks]
    y, x = np.unravel_index(peaks, heatmaps.shape[1:])
    points = np.column_stack((x, y)).astype(float)
    points[confidence <= KEYPOINT_THRESHOLD] = np.nan
    return points, confidence


def keypoint_support(points, shape):
    """Draw detected joints and the available OpenPose segments for depth sampling."""
    ink = Image.new('1', (shape[1], shape[0]))
    draw = ImageDraw.Draw(ink)
    valid = np.isfinite(points).all(1)
    for a, b in LINKS:
        if valid[a] and valid[b]:
            draw.line([tuple(points[a]), tuple(points[b])], fill=1)
    for point in points[valid]:
        draw.point(tuple(point), fill=1)
    return np.asarray(ink)


def joint_depth(points, depth, ink):
    yy, xx = np.indices(ink.shape)
    values = np.full(len(points), np.nan)
    for j in np.flatnonzero(np.isfinite(points).all(1)):
        x, y = points[j]
        support = ink & ((xx - x)**2 + (yy - y)**2 <= 3.**2)
        if support.any():
            values[j] = np.median(depth[support])
    return values


def align_s1(depth, geometry):
    """Convert the archived Z1n alignment back to metric inverse depth."""
    import torch

    body, fit = (torch.from_numpy(geometry[key]) for key in ('body_depth', 'fit'))
    _, info = fit_alignment(torch.as_tensor(depth), body, fit, body)
    a, b = (info[key] for key in ('depth_alignment_a', 'depth_alignment_b'))
    if info['depth_alignment_mode'] == 'no_visible_body' or abs(a) < 1e-8:
        return None, info
    low, high = geometry['inverse_range']
    start, end = geometry['control_range']
    slope = (high - low) / ((end - start) * a)
    return np.array([slope, low - slope * (b + start * a)]), info


def rays(points, focal, principal):
    return np.column_stack(((points - principal) / focal, np.ones(len(points))))


def backproject(ray, observed, affine):
    inverse = observed * affine[0] + affine[1]
    return ray / np.where(inverse > 1e-4, inverse, np.nan)[:, None]


def align_s2(ray, observed, bones, rest, root_depth, initial=None):
    """Fit metric inverse depth against outside-mask SMPL bone lengths."""
    present = np.isfinite(observed) & np.isfinite(ray).all(1)
    pairs = np.asarray([(a, b) for a, b in bones if present[a] and present[b]], int)
    if len(pairs) < 2:
        return None, None, 'insufficient_visible_bones'
    lo, hi = observed[present].min(), observed[present].max()
    if hi - lo < 1e-6 or not np.isfinite(root_depth) or root_depth <= 0:
        return None, None, 'fit_failed'
    a, b = pairs.T
    lengths = np.linalg.norm(rest[b] - rest[a], axis=1)
    fraction = (observed - lo) / (hi - lo)

    def residual(endpoints):
        inverse = endpoints[0] + np.diff(endpoints)[0] * fraction
        reconstructed = ray / inverse[:, None]
        return np.linalg.norm(reconstructed[b] - reconstructed[a], axis=1) - lengths

    starts = [np.array([a, b]) / root_depth for a, b in ((1., 1.), (.7, 1.3), (1.3, .7))]
    if initial is not None:
        starts.insert(0, np.clip(np.array([lo, hi]) * initial[0] + initial[1], .01, 10.))
    fits = []
    for start in starts:
        try:
            fit = least_squares(residual, np.clip(start, .01, 10.), bounds=(.01, 10.), max_nfev=100,
                                ftol=1e-11, xtol=1e-11, gtol=1e-11)
            if fit.success and np.isfinite(fit.jac).all() and np.linalg.matrix_rank(fit.jac) == 2:
                fits.append(fit)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            continue
    if not fits:
        return None, None, 'fit_failed'
    best = min(fits, key=lambda fit: fit.cost)
    slope = np.diff(best.x)[0] / (hi - lo)
    return np.array([slope, best.x[0] - slope * lo]), float(np.sqrt(np.mean(best.fun**2))), 'ok'


def fit_ik(rest, root, observed, confidence, initial, prior=None, prior_weight=.01):
    import torch
    from torch_geometry import fk as torch_fk, qmat as torch_qmat

    rest, root, initial = [torch.as_tensor(v, dtype=torch.float64) for v in (rest, root, initial)]
    valid = np.isfinite(observed).all(1) & (confidence > 0)
    indices = np.flatnonzero(valid)
    weights = torch.as_tensor(confidence[valid], dtype=torch.float64)
    target = torch.as_tensor(observed[valid], dtype=torch.float64)
    parameters = torch.zeros((21, 3), dtype=torch.float64, requires_grad=True)

    def pose():
        angle = parameters.norm(dim=-1, keepdim=True)
        delta = torch.cat((torch.cos(angle / 2), .5 * torch.sinc(angle / (2 * np.pi)) * parameters), dim=-1)
        w, v = initial[1:22, :1], initial[1:22, 1:]
        s, u = delta[:, :1], delta[:, 1:]
        body = torch.cat((w*s - (v*u).sum(-1, keepdim=True), w*u + s*v + torch.cross(v, u, dim=-1)), dim=-1)
        return torch.cat((initial[:1], body, initial[22:]))

    def solve(with_prior, max_iter):
        optimizer = torch.optim.LBFGS([parameters], max_iter=max_iter, line_search_fn='strong_wolfe',
                                      tolerance_grad=1e-10, tolerance_change=1e-13)

        def closure():
            optimizer.zero_grad()
            q = pose()
            joints = torch_fk(rest, torch_qmat(q)) + root
            data = (((joints[indices] - target).square().sum(-1) * weights).sum()
                    / weights.sum().clamp_min(1e-8))
            loss = data
            if with_prior:
                local = q[1:22]
                canonical = torch.where(local[:, :1] < 0, -local, local)
                loss = loss + prior_weight * prior(canonical[None].float()).mean()
            if not torch.isfinite(loss):
                raise RuntimeError('Nonfinite probe IK objective')
            loss.backward(inputs=(parameters,))
            return loss

        optimizer.step(closure)
        return pose().detach().numpy()

    fitted = solve(False, 150) if len(indices) else initial.numpy()
    projected = solve(True, 80) if prior is not None else fitted
    return projected, float(qangles(fitted[1:22], projected[1:22]).mean())


def pixel_error(projected, reference, indices):
    error = np.linalg.norm(projected[indices] - reference[indices], axis=-1)
    return float(error[np.isfinite(error)].mean()) if np.isfinite(error).any() else None


def visible_points(points, mask):
    height, width = mask.shape
    valid = np.isfinite(points).all(1) & (points >= 0).all(1) & (points < (width, height)).all(1)
    x, y = np.rint(points[valid]).astype(int).T
    valid[valid] = ~mask[y.clip(0, height-1), x.clip(0, width-1)]
    return valid


def npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return dict(archive)


def ordering(joints, indices):
    return {f'{side}_{name}': int(np.sign(joints[child, 2] - joints[parent, 2]))
            for side, elbow, wrist, shoulder in (('left', 18, 20, 16), ('right', 19, 21, 17))
            for name, child, parent in (('elbow_vs_shoulder', elbow, shoulder), ('wrist_vs_elbow', wrist, elbow))
            if child in indices}


def check_image(output, rgb, depth, points, projections, *, heatmaps=None, frame=None):
    cell = 256
    canvas = Image.new('RGB', (cell * 3, (cell+24) * 2), '#171717')
    pose = Image.fromarray(np.uint8(np.rint(rgb.clip(0, 1) * 255))).resize((cell, cell))
    lo, hi = np.percentile(depth, [2, 98])
    gray = Image.fromarray(np.uint8(((depth-lo)/max(hi-lo, 1e-8)).clip(0, 1)*255)).resize((cell, cell))
    if heatmaps is not None:
        with Image.open(frame) as image:
            background = image.convert('RGB').resize((cell, cell))
        detected = heatmaps[np.isfinite(points).all(1)]
        strength = detected.max(0) if len(detected) else np.zeros_like(depth)
        alpha = Image.fromarray(np.uint8(160 * strength.clip(0, 1))).resize((cell, cell))
        pose = Image.composite(Image.new('RGB', (cell, cell), '#ff652e'), background, alpha)
        label_pose = 'Keypoint heatmaps + joints'
        joint_xy = points * cell / rgb.shape[0]
    else:
        background = Image.new('RGB', (cell, cell))
        label_pose = 'Pose readout + parsed joints'
        joint_xy = (points + .5) * cell / rgb.shape[0]
    draw = ImageDraw.Draw(pose)
    for j, (x, y) in enumerate(joint_xy):
        if np.isfinite([x, y]).all():
            draw.ellipse((x-2, y-2, x+2, y+2), outline='white')
            draw.text((x+3, y-5), str(j), fill='white')
    for index, (label, panel) in enumerate([(label_pose, pose), ('Depth readout', gray),
                                            *((label, background.copy()) for label in projections)]):
        x, y = index % 3 * cell, index // 3 * (cell+24)
        if label in projections and projections[label] is not None:
            from geometry import LINKS as SMPL_LINKS
            pen = ImageDraw.Draw(panel)
            uv = projections[label] * cell / 1024
            for a, b in SMPL_LINKS:
                if np.isfinite(uv[[a,b]]).all():
                    pen.line([tuple(uv[a]), tuple(uv[b])], fill='#67d7ef', width=2)
        elif heatmaps is not None and label in projections:
            ImageDraw.Draw(panel).text((8, 8), 'Unavailable', fill='white', stroke_width=1, stroke_fill='black')
        canvas.paste(panel, (x, y + 24))
        ImageDraw.Draw(canvas).text((x+6, y+5), label, fill='white')
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output)


def readout_2d_errors(identity, keypoints_px, peaks, color_px, color_scores, reference_px, hidden):
    if reference_px.shape != (18, 2) or not np.isfinite(reference_px).all():
        raise ValueError('Expected 18 finite final HybrIK reference joints')
    errors = {}
    for source, coords in (('keypoint', keypoints_px), ('r3', color_px)):
        errors[source] = np.linalg.norm(coords - reference_px, axis=1)
    per_joint = [dict(**identity, openpose_index=j, hidden_limb=bool(hidden[j]),
        reference_x_px=float(reference_px[j, 0]), reference_y_px=float(reference_px[j, 1]),
        keypoint_peak=float(peaks[j]), r3_confidence=float(color_scores[j]),
        keypoint_error_px=float(errors['keypoint'][j]) if np.isfinite(errors['keypoint'][j]) else None,
        r3_error_px=float(errors['r3'][j]) if np.isfinite(errors['r3'][j]) else None) for j in range(18)]
    per_step = dict(identity, all_reference_joints=18, hidden_reference_joints=int(hidden.sum()))
    for source, values in errors.items():
        for region, subset in (('all', values), ('hidden', values[hidden])):
            matched = subset[np.isfinite(subset)]
            per_step[f'{source}_{region}_matched'] = len(matched)
            per_step[f'{source}_{region}_mean_error_px'] = float(matched.mean()) if len(matched) else None
    return per_joint, per_step


def main():
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--nrdf', type=Path, help='Override the pinned host NRDF checkpoint')
    parser.add_argument('--source', choices=('color', 'keypoint'), default='color')
    parser.add_argument('--output', type=Path,
                        help='Output directory, interpreted relative to the batch root if not absolute')
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = read_json(root / 'cases.json')
    keypoint = args.source == 'keypoint'
    labels = manifest['depth_direct_groups']
    if keypoint:
        sys.path.insert(0, str(PROJECT))
        from run_case import KEYPOINT_GROUP, KEYPOINT_STEPS
        if labels != [KEYPOINT_GROUP]:
            parser.error('--source keypoint requires a B0_keypoint batch')
    checkpoint = args.nrdf or read_json(root / 'host.json')['paths']['nrdf_checkpoint']
    torch.set_num_threads(1)
    prior = torch.jit.load(str(checkpoint), map_location='cpu').eval()
    for parameter in prior.parameters():
        parameter.requires_grad_(False)
    default_output = 'analysis/readout_skeleton_kp' if keypoint else 'analysis/readout_skeleton'
    output = root / (args.output or default_output)
    output.mkdir(parents=True, exist_ok=True)
    protocol = dict(cfg_branch='conditional',
        pose_parser='Adaptive foreground chroma and OpenPose hue bands, with endpoint fusion on the joint tree',
        pose_parser_geometry='OpenPose tree matching using color evidence, segment lengths, and Euclidean endpoint distances',
        ik_joint_mapping=LANDMARKS,
        ik_i2_start='SMPL zero pose with identity local joint quaternions and step-zero HybrIK global orientation',
        nrdf_weight=0.01, nrdf_sha256=digest(checkpoint), positive_z='farther from camera',
        visible_bone_rule='Both endpoints and sampled segment must lie outside the mask',
        parse_check_rule='Matched joint must lie outside mask in both readout and step-zero HybrIK')
    if keypoint:
        protocol.update(pose_parser='OpenPose18 channel argmax, with a raw peak strictly above 0.1',
            pose_parser_geometry='Official grid index times image-to-grid ratio',
            depth_sampling='Median within 3 grid cells on OpenPose segments between detected peaks, including joint pixels',
            r3_comparison='Unmodified r3 RGB parser on the same CFG branch, run and step',
            error_reference='HybrIK OpenPose18 on the final composited image',
            hidden_limb_rule='OpenPose mapping of the fixed target masked-bone child joints',
            error_aggregation='Mean over detected joints in each region, with missing detections counted separately',
            check_frames='Same-step composite at steps 5, 25, 50, and the final composite at step 100')
    write_json(output / 'protocol.json', protocol)

    rows, parsed_rows, parse_checks = [], [], []
    joint_errors, step_errors = [], []
    for case in manifest['cases']:
        flat = case.replace('/', '_')
        reference = root / 'reference_t4a' / flat
        dest = root / 'outputs/stage1' / flat
        with Image.open(dest / 'package/inputs/mask.png') as image:
            mask = np.asarray(image.convert('L')) > 127
        anchors = pixels(read_json(reference / 'visible_pose_hybrik.json')['points'])
        anchors = np.asarray([p if p is not None else (np.nan, np.nan) for p in anchors])
        visible_anchors = visible_points(anchors, mask)
        for seed in (100, 101):
            seed_dir = reference / f'seed{seed}'
            fixed = npz(seed_dir / 'teacher_input.npz')
            geometry = npz(dest / 'depth_checks' / f'probe_geometry_seed{seed}.npz')
            bones, _ = limb_geometry(read_json(seed_dir / 'target_input.json')['masked_bones'])
            hidden = sorted({b for _, b in bones})
            hidden_indices = {op for smpl, op in LANDMARKS if smpl in hidden}
            hidden_openpose = np.array([j in hidden_indices for j in range(18)])
            teacher = np.concatenate((fixed['q24'][:1], fixed['qtarget'], fixed['q24'][22:]))
            neutral = np.zeros_like(fixed['q24'])
            neutral[:, 0] = 1.
            neutral[0] = fixed['q24'][0]
            rest, camera, focal, principal = (fixed[key] for key in ('rest','root','focal','principal'))
            teacher_xyz = fk(rest, qmat(teacher)) + camera
            for label in labels:
                tag = f'{label}_seed{seed}'
                folder = dest / 'observations' / tag
                final = npz(folder / 'final_hybrik.npz')
                final_xyz = fk(final['rest'], qmat(final['q24'])) + final['root']
                reference_order = ordering(final_xyz, hidden)
                teacher_order = ordering(teacher_xyz, hidden)
                steps = read_json(dest / 'runs' / tag / 'complete.json')['readout_steps']
                if keypoint and steps != list(KEYPOINT_STEPS):
                    raise ValueError('Incorrect keypoint recording schedule for ' + tag)
                for step in steps:
                    record = npz(folder / 'readout_npz' / f'step_{step:03d}.npz')
                    if keypoint and (set(record) != {'pose', 'depth', 'keypoint'} or any(
                            array.shape != (2, 18 if name == 'keypoint' else 3, 128, 128)
                            or array.dtype != np.float16 or not np.isfinite(array).all()
                            for name, array in record.items())):
                        raise ValueError(f'Invalid two-branch readout for {case} {tag} step {step}')
                    rgb = record['pose'][1].astype(np.float32).transpose(1,2,0) + .5
                    depth = record['depth'].astype(np.float32)
                    depth_map = depth[1].mean(0)
                    points, confidence, ink = parse_pose(rgb)
                    px = (points + .5) * (1024 / rgb.shape[0]) - .5
                    if keypoint:
                        heatmaps = record['keypoint'][1].astype(np.float32)
                        color_px, color_scores = px, confidence
                        points, peaks = parse_keypoints(heatmaps)
                        confidence = np.where(np.isfinite(points).all(1), peaks, 0.)
                        ink = keypoint_support(points, depth_map.shape)
                        px = points * (1024 / heatmaps.shape[-1])
                        identity = dict(case=case, label=label, seed=seed, step=step)
                        per_joint, per_step = readout_2d_errors(identity, px, peaks, color_px,
                            color_scores, final['openpose0'], hidden_openpose)
                        joint_errors.extend(per_joint)
                        step_errors.append(per_step)
                    depths = joint_depth(points, depth_map, ink)
                    matched = visible_anchors & visible_points(px, mask)
                    errors = np.linalg.norm(px[matched] - anchors[matched], axis=1)
                    parse_checks.append(dict(case=case, label=label, seed=seed, step=step,
                        visible_reference_joints=int(visible_anchors.sum()), visible_read_joints=len(errors),
                        median_visible_error_px=float(np.median(errors)) if len(errors) else None))
                    parsed_joints = [
                        dict(openpose_index=j, xy_px=px[j].tolist() if confidence[j] else None,
                             confidence=float(confidence[j]), depth_readout=float(depths[j]) if np.isfinite(depths[j]) else None)
                        for j in range(18)]
                    if keypoint:
                        for joint, peak in zip(parsed_joints, peaks):
                            joint.update(confidence=float(peak), read=joint['xy_px'] is not None)
                    parsed_rows.append(dict(case=case, label=label, seed=seed, step=step, joints=parsed_joints))
                    uv = np.full((24,2), np.nan)
                    values = np.full(24, np.nan)
                    weights = np.zeros(24)
                    for smpl, op in LANDMARKS:
                        uv[smpl], values[smpl], weights[smpl] = px[op], depths[op], confidence[op]
                    ray = rays(uv, focal, principal)
                    visible_bones = []
                    mapped = {op: smpl for smpl, op in LANDMARKS}
                    for a, b in LINKS:
                        if a in mapped and b in mapped and np.isfinite(depths[[a,b]]).all():
                            samples = np.rint(np.linspace(px[a], px[b], 128)).astype(int).clip(0, 1023)
                            if not mask[samples[:,1], samples[:,0]].any():
                                visible_bones.append((mapped[a], mapped[b]))
                    s1, fit = align_s1(depth, geometry)
                    s2, residual, s2_status = align_s2(ray, values, visible_bones, rest, float(camera[2]), s1)
                    panels = {}
                    for scale, affine in (('S1', s1), ('S2', s2)):
                        pair = []
                        for init, initial in (('I1', teacher), ('I2', neutral)):
                            variant = scale + '_' + init
                            entry = dict(case=case, label=label, seed=seed, step=step, variant=variant,
                                read_joints=int((confidence > 0).sum()), depth_sampled_joints=int(np.isfinite(depths).sum()),
                                visible_fit_bones=len(visible_bones), scale_fit_rmse_m=residual if scale=='S2' else None,
                                s2_status=s2_status if scale=='S2' else None,
                                scale_fit_readout_rmse=fit['depth_alignment_rmse'] if scale=='S1' else None,
                                inverse_depth_slope=None, inverse_depth_offset=None, ik_joints=0,
                                ik_start_angle_deg=None, nrdf_change_deg=None)
                            angles, projected = None, None
                            if affine is not None:
                                observed = backproject(ray, values, affine)
                                entry.update(inverse_depth_slope=float(affine[0]), inverse_depth_offset=float(affine[1]),
                                    ik_joints=int(np.isfinite(observed).all(1).sum()))
                                angles, change = fit_ik(rest, camera, observed, weights, initial, prior)
                                xyz = fk(rest, qmat(angles))
                                projected, _ = project(xyz, camera, focal, principal)
                                order = ordering(xyz, hidden)
                                entry.update(nrdf_change_deg=change,
                                    masked_error_final_hybrik_px=pixel_error(projected, final['uv0'], hidden),
                                    masked_error_fixed_teacher_px=pixel_error(projected, fixed['uvtarget'], hidden),
                                    masked_bone_angle_final_hybrik_deg=direction_errors(xyz, final_xyz, bones)['mean_deg'])
                                for key, sign in order.items():
                                    entry[key] = sign
                                    entry[key+'_agrees_final_hybrik'] = sign == reference_order[key]
                                    entry[key+'_agrees_fixed_teacher'] = sign == teacher_order[key]
                            panels[variant] = projected
                            pair.append((entry, angles))
                        if all(angles is not None for _, angles in pair):
                            angle = float(qangles(pair[0][1][1:22], pair[1][1][1:22]).mean())
                            for entry, _ in pair:
                                entry['ik_start_angle_deg'] = angle
                        rows.extend(entry for entry, _ in pair)
                    if keypoint and step in (5,25,50,100):
                        frame = dest / 'frames' / tag / f'composite_{step-1:03d}.png'
                        check_image(output / flat / tag / f'step_{step:03d}.png', rgb, depth_map, points,
                                    panels, heatmaps=heatmaps, frame=frame)
                    elif not keypoint and step in (5,25,50):
                        check_image(output / flat / tag / f'step_{step:03d}.png', rgb, depth_map, points, panels)
                    if step == steps[-1]:
                        print('Probed', case, tag, flush=True)
    write_csv(output / 'probe_steps.csv', rows)
    write_csv(output / 'parse_check.csv', parse_checks)
    write_json(output / 'parsed_joints.json', parsed_rows)
    if keypoint:
        write_csv(output / 'readout_2d_joint_errors.csv', joint_errors)
        write_csv(output / 'readout_2d_steps.csv', step_errors)


if __name__ == '__main__':
    main()
