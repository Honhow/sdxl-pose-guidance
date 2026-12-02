"""Fit SMPL body rotations directly to archived conditional pose/depth images."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

from probe_readout_skeleton import COLORS, LINKS, align_s1, npz, ordering
from common import digest, read_json, write_csv
from depth_readout import limb_geometry
from geometry import LANDMARKS, PARENTS, fk, project, qangles, qmat
from t4_geometry import FACE_OPENPOSE, direction_errors
from torch_geometry import qmat as torch_qmat


GRID = 128
PIXELS_PER_CELL = 8
STEPS = tuple(range(5, 101, 5))
SEEDS = (100, 101)
NRDF_WEIGHT = 0.01
SOFTMIN_TEMPERATURE = .03
# Metres, indexed by the SMPL child. Torso/head, upper leg, lower leg,
# foot, upper arm, forearm and hand each have a fixed radius.
RADII = (.090, .090, .120, .070, .070, .120, .050, .050, .120,
         .040, .040, .065, .060, .060, .087, .052, .052, .045,
         .045, .034, .034, .027, .027)


def teacher_pose(fixed):
    return np.concatenate((fixed['q24'][:1], fixed['qtarget'], fixed['q24'][22:]))


def neutral_pose(fixed):
    result = np.zeros_like(fixed['q24'])
    result[:, 0] = 1
    result[0] = fixed['q24'][0]
    return result


def compose_body(initial, delta):
    angle = delta.norm(dim=-1, keepdim=True)
    s = torch.cos(angle / 2)
    u = .5 * torch.sinc(angle / (2 * np.pi)) * delta
    w, v = initial[1:22, :1], initial[1:22, 1:]
    body = torch.cat((w * s - (v * u).sum(-1, keepdim=True),
                      w * u + s * v + torch.cross(v, u, dim=-1)), dim=-1)
    return torch.cat((initial[:1], body, initial[22:]))


class Renderer:
    def __init__(self, fixed, device='cpu'):
        # Rest joints already encode the archived step-zero beta.
        self.device = torch.device(device)
        self.rest, self.root, self.focal, self.principal = map(
            self.tensor, (fixed['rest'], fixed['root'], fixed['focal'], fixed['principal']))
        coord = torch.arange(GRID, device=device, dtype=self.rest.dtype)
        y, x = torch.meshgrid(coord, coord, indexing='ij')
        self.grid = torch.stack((x, y), dim=-1)
        self.colors = self.tensor(np.concatenate((COLORS[:len(LINKS)], COLORS)))
        self.links = torch.as_tensor(LINKS, device=device)
        self.parents = tuple(int(p) for p in PARENTS[1:])
        self.radii = self.tensor(RADII)[:, None, None]
        self.smpl_indices = [s for s, _ in LANDMARKS]
        self.op_indices = [o for _, o in LANDMARKS]
        self.face_axes = list(FACE_OPENPOSE)
        self.face_offsets = self.face_rest_offsets(fixed)

    def tensor(self, array):
        return torch.as_tensor(array, device=self.device, dtype=torch.float32)

    def forward_joints(self, pose):
        rotations = torch_qmat(pose)
        positions, global_rot = [self.root], [rotations[0]]
        for child, parent in enumerate(self.parents, 1):
            positions.append(positions[parent] + global_rot[parent] @ (self.rest[child] - self.rest[parent]))
            global_rot.append(global_rot[parent] @ rotations[child])
        return torch.stack(positions), global_rot[15]

    def face_rest_offsets(self, fixed):
        # The five archived SMPL face-vertex projections do not include their
        # depths. Lift them at the teacher's head depth and attach to its head.
        with torch.no_grad():
            joints, head = self.forward_joints(self.tensor(teacher_pose(fixed)))
            uv = self.tensor(fixed['openposetarget'][list(FACE_OPENPOSE)])
            xy = (uv - self.principal) / self.focal * joints[15, 2]
            xyz = torch.cat((xy, joints[15, 2].expand(len(FACE_OPENPOSE), 1)), dim=1)
            return (xyz - joints[15]) @ head

    def project(self, xyz):
        return xyz[..., :2] / xyz[..., 2:].clamp_min(.01) * self.focal + self.principal

    def grid_coordinates(self, uv):
        return (uv + .5) / PIXELS_PER_CELL - .5

    def openpose(self, xyz, head):
        uv = self.project(xyz)
        op = torch.empty((18, 2), device=xyz.device, dtype=xyz.dtype)
        op[self.op_indices] = uv[self.smpl_indices]
        op[1] = (uv[16] + uv[17]) / 2
        op[self.face_axes] = self.project(xyz[15] + self.face_offsets @ head.T)
        return op

    def segment_distance(self, start, end):
        start, delta = start[:, None, None], (end - start)[:, None, None]
        pixel = self.grid - start
        along = (pixel * delta).sum(-1) / delta.square().sum(-1).clamp_min(1e-8)
        along = along.clamp(0, 1)
        distance_squared = (pixel - along[..., None] * delta).square().sum(-1)
        return along, distance_squared

    def pose_image(self, uv):
        xy = self.grid_coordinates(uv)
        _, line_distance = self.segment_distance(xy[self.links[:, 0]], xy[self.links[:, 1]])
        point_distance = (self.grid - xy[:, None, None]).square().sum(-1)
        # 8 px line width and 7 px joint radius on the 1024 px original.
        # Convert to Gaussian FWHM at 128 px and composite in T4 paint order.
        line_sigma = (8 / PIXELS_PER_CELL) / 2.355
        point_sigma = (14 / PIXELS_PER_CELL) / 2.355
        line_alpha = torch.exp(-line_distance / (2 * line_sigma**2))
        point_alpha = torch.exp(-point_distance / (2 * point_sigma**2))
        alpha = torch.cat((line_alpha, point_alpha)).flip(0)
        transmission = torch.cumprod(1 - alpha, dim=0)
        visibility = alpha * torch.cat((torch.ones_like(alpha[:1]), transmission[:-1]))
        return (self.colors.flip(0).T @ visibility.flatten(1)).reshape(3, GRID, GRID)

    def depth_image(self, xyz):
        xy = self.grid_coordinates(self.project(xyz))
        along, distance_squared = self.segment_distance(xy[list(self.parents)], xy[1:])
        z0, z1 = xyz[list(self.parents), 2], xyz[1:, 2]
        inv_axis_z = ((1 - along) / z0[:, None, None].clamp_min(.01)
                      + along / z1[:, None, None].clamp_min(.01))
        axis_z = inv_axis_z.reciprocal()
        # Perspective-scaled capsules. The near surface is the front half
        # of a circular cross-section about the projected centreline.
        metres_per_cell = axis_z * (PIXELS_PER_CELL / self.focal.mean())
        radial_sq = distance_squared * metres_per_cell.square()
        radius_sq = self.radii.square()
        edge = (radius_sq - radial_sq) / (2 * self.radii * metres_per_cell * .4)
        log_alpha = F.logsigmoid(edge)
        front = axis_z - (radius_sq - radial_sq).clamp_min(1e-8).sqrt()
        # Coverage-weighted soft minimum in metric depth, then invert.
        z = -SOFTMIN_TEMPERATURE * (torch.logsumexp(log_alpha - front / SOFTMIN_TEMPERATURE, dim=0)
                                    - torch.logsumexp(log_alpha, dim=0))
        support = -torch.expm1(F.logsigmoid(-edge).sum(dim=0))
        return z.clamp_min(.01).reciprocal(), support


def blur(image, sigma):
    if not sigma:
        return image
    radius = int(np.ceil(3 * sigma))
    x = torch.arange(-radius, radius + 1, device=image.device, dtype=image.dtype)
    kernel = torch.exp(-.5 * (x / sigma).square())
    kernel = (kernel / kernel.sum()).expand(3, 1, -1)
    image = F.conv2d(image[None], kernel[:, :, None, :], padding=(0, radius), groups=3)
    return F.conv2d(image, kernel[:, :, :, None], padding=(radius, 0), groups=3)[0]


def losses(renderer, pose, target_rgb, target_inverse, sigma):
    xyz, head = renderer.forward_joints(pose)
    rgb = renderer.pose_image(renderer.openpose(xyz, head))
    pose_mse = (blur(rgb, sigma) - target_rgb).square().mean()
    depth_mse = None
    if target_inverse is not None:
        inverse, coverage = renderer.depth_image(xyz)
        # Freeze coverage for the loss gradient so a residual cannot be
        # reduced directly by fading its capsule out of the support.
        weights = coverage.detach()
        depth_mse = ((inverse - target_inverse).square() * weights).sum() / weights.sum().clamp_min(1e-8)
    return pose_mse, depth_mse


def fit(renderer, start, rgb, inverse=None, *, use_depth=False, prior=None, iterations=60, sigma=.65):
    if use_depth and inverse is None:
        raise ValueError('PD requires a valid S1 alignment')
    initial = renderer.tensor(start)
    delta = torch.zeros_like(initial[1:22, 1:], requires_grad=True)
    weight = 0.
    if use_depth:
        lp, ld = losses(renderer, compose_body(initial, delta), blur(rgb, sigma), inverse, sigma)
        gp = torch.autograd.grad(lp, delta, retain_graph=True)[0].norm().item()
        gd = torch.autograd.grad(ld, delta)[0].norm().item()
        if not np.isfinite([gp, gd]).all() or gd <= 1e-12:
            raise RuntimeError(f'Cannot balance PD gradients: pose={gp}, depth={gd}')
        weight = gp / gd

    # Match broad image structure before matching individual thin strokes.
    # The last stage always uses precisely the requested symmetric blur.
    for stage_sigma, budget in ((3., iterations), (1.5, iterations), (sigma, iterations)):
        target = blur(rgb, stage_sigma)
        solver = torch.optim.LBFGS([delta], max_iter=budget, history_size=15,
                                  tolerance_grad=1e-9, tolerance_change=1e-11,
                                  line_search_fn='strong_wolfe')

        def closure():
            solver.zero_grad()
            pose = compose_body(initial, delta)
            lp, ld = losses(renderer, pose, target, inverse if use_depth else None, stage_sigma)
            loss = lp + weight * ld if use_depth else lp
            if prior is not None:
                body = F.normalize(pose[1:22], dim=-1)
                canonical = torch.where(body[:, :1] < 0, -body, body)
                loss = loss + NRDF_WEIGHT * prior(canonical[None]).mean()
            if not torch.isfinite(loss):
                raise RuntimeError('Nonfinite render fitting objective')
            loss.backward()
            return loss

        solver.step(closure)

    with torch.no_grad():
        pose = F.normalize(compose_body(initial, delta), dim=-1)
        xyz, head = renderer.forward_joints(pose)
        lp, ld = losses(renderer, pose, rgb, inverse, 0.)
        return dict(q=pose.cpu().numpy(), xyz=xyz.cpu().numpy(),
                    px=renderer.openpose(xyz, head).cpu().numpy(),
                    uv=renderer.project(xyz).cpu().numpy(), pose_mse=lp.item(),
                    depth_mse=ld.item() if ld is not None else None, depth_weight=weight)


def joint_list(points):
    return np.asarray(points).round(5).tolist()


def dump_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':')),
                    encoding='utf-8')


def case_inputs(root, case, seed):
    flat = case.replace('/', '_')
    seed_dir = root / 'reference_t4a' / flat / f'seed{seed}'
    dest = root / 'outputs/stage1' / flat
    return seed_dir, dest, f'B0_keypoint_seed{seed}'


def fit_batch(root, output, nrdf_path, device, iterations, sigma, without_prior=False):
    manifest = read_json(root / 'cases.json')
    if manifest['depth_direct_groups'] != ['B0_keypoint']:
        raise ValueError('Expected a B0_keypoint archive')
    prior = None
    if not without_prior:
        prior = torch.jit.load(str(nrdf_path), map_location=device).eval()
        for parameter in prior.parameters():
            parameter.requires_grad_(False)
    output.mkdir(parents=True, exist_ok=False)
    protocol = dict(label='B0_keypoint', branch='conditional', iterations_per_scale=iterations,
                    pose_blur_sigma_cells=[3., 1.5, sigma], residual_pose_blur_sigma_cells=0,
                    depth_units='inverse metres', depth_support='detached fractional capsule coverage',
                    depth_alignment='S1 recomputed per saved step from archived visible teacher mesh fit pixels',
                    depth_weight='initial unweighted pose / depth gradient norm at final blur',
                    capsule_radius_m=RADII, softmin_temperature_m=SOFTMIN_TEMPERATURE, nrdf_weight=NRDF_WEIGHT,
                    nrdf_sha256=digest(nrdf_path) if prior is not None else None,
                    face='archived teacher face vertices lifted at head depth and attached in head-local coordinates',
                    i1='fixed teacher', i2='SMPL zero local pose', device=str(device),
                    fixed='HybrIK step-zero root, global orientation, focal, principal and beta-shaped rest joints',
                    axis='camera +x right, +y down, +z farther',
                    reference='HybrIK on the final composited image',
                    i1_i2_rotation='mean local quaternion geodesic distance over 21 joints',
                    i1_i2_masked_direction='mean camera-space direction angle over masked bones')
    dump_json(output / 'protocol.json', protocol)
    rows = []
    export = dict(parents=PARENTS.tolist(), landmarks=LANDMARKS, steps=list(STEPS), cases={})
    for case in manifest['cases']:
        for seed in SEEDS:
            seed_dir, dest, tag = case_inputs(root, case, seed)
            fixed = npz(seed_dir / 'teacher_input.npz')
            renderer = Renderer(fixed, device)
            teacher, neutral = teacher_pose(fixed), neutral_pose(fixed)
            teacher_xyz = fk(fixed['rest'], qmat(teacher))
            geometry = npz(dest / 'depth_checks' / f'probe_geometry_seed{seed}.npz')
            bones, _ = limb_geometry(read_json(seed_dir / 'target_input.json')['masked_bones'])
            hidden = sorted({b for _, b in bones})
            folder = dest / 'observations' / tag
            final = npz(folder / 'final_hybrik.npz')
            final_xyz = fk(final['rest'], qmat(final['q24']))
            final_uv, _ = project(final_xyz, final['root'], final['focal'], final['principal'])
            final_order = ordering(final_xyz, range(24))
            steps = read_json(dest / 'runs' / tag / 'complete.json')['readout_steps']
            if steps != list(STEPS):
                raise ValueError(f'Unexpected readout schedule for {case} {tag}')
            entry = dict(hidden=hidden, teacher=joint_list(teacher_xyz), bones=bones,
                         hybrik_final=joint_list(final_xyz), steps={})
            export['cases'][f"{case.replace('/', '_')}_seed{seed}"] = entry
            for step in steps:
                path = folder / 'readout_npz' / f'step_{step:03d}.npz'
                with np.load(path, allow_pickle=False) as record:
                    pose, depth = (record[name].astype(np.float32) for name in ('pose', 'depth'))
                if any(x.shape != (2, 3, GRID, GRID) or not np.isfinite(x).all() for x in (pose, depth)):
                    raise ValueError(f'Invalid RGB or depth readout in {path}')
                rgb = renderer.tensor(pose[1] + .5)
                affine, info = align_s1(depth, geometry)
                inverse = (renderer.tensor(depth[1].mean(0) * affine[0] + affine[1])
                           if affine is not None else None)
                if inverse is not None and not torch.isfinite(inverse).all():
                    raise ValueError(f'Nonfinite aligned inverse depth in {path}')
                variants = {}
                entry['steps'][str(step)] = {'render': variants}
                for method in ('P', 'PD'):
                    for name, regularizer in [('off', None)] + ([('on', prior)] if prior is not None else []):
                        variant = f'{method}_NRDF_{name}'
                        item = variants[variant] = {}
                        pair = []
                        for init, start in (('I1', teacher), ('I2', neutral)):
                            row = dict(case=case, label='B0_keypoint', seed=seed, step=step, method=method,
                                       init=init, nrdf=name, variant=f'{method}_{init}_NRDF_{name}',
                                       s1_mode=info['depth_alignment_mode'], s1_a=info['depth_alignment_a'],
                                       s1_b=info['depth_alignment_b'], s1_rmse=info['depth_alignment_rmse'],
                                       s1_inverse_slope=float(affine[0]) if affine is not None else None,
                                       s1_inverse_offset=float(affine[1]) if affine is not None else None,
                                       status='ok', pose_mse=None, depth_mse=None, depth_weight=None,
                                       masked_bone_angle_2d_deg=None, masked_bone_angle_3d_deg=None,
                                       i1_i2_rotation_deg=None, i1_i2_masked_direction_deg=None)
                            if method == 'PD' and inverse is None:
                                row['status'] = 'missing_s1'
                            else:
                                result = fit(renderer, start, rgb, inverse, use_depth=method == 'PD',
                                             prior=regularizer, iterations=iterations, sigma=sigma)
                                add_result(row, item, init, result, bones, final_xyz, final_uv, final_order)
                                pair.append((row, result))
                            rows.append(row)
                        if pair:
                            compare_starts(item, pair, bones)
                print(f'{case} seed {seed} step {step:03d}', flush=True)
    write_csv(output / 'fit_steps.csv', rows)
    dump_json(output / 'render_joints.json', export)
    (output / 'render_data.js').write_text('window.RENDER_DATA=' + json.dumps(export, allow_nan=False,
        separators=(',', ':')) + ';\n', encoding='utf-8')
    template = root / 'analysis/readout3d/view.html'
    if template.is_file():
        build_viewer(template, output / 'view.html')


def add_result(row, item, init, result, bones, final_xyz, final_uv, final_order):
    xyz = result['xyz']
    row.update(pose_mse=result['pose_mse'], depth_mse=result['depth_mse'], depth_weight=result['depth_weight'])
    for dim, actual, reference in (('2d', result['uv'], final_uv), ('3d', xyz, final_xyz)):
        errors = []
        for parent, child in bones:
            error = direction_errors(actual, reference, [(parent, child)])['mean_deg']
            row[f'bone_{parent}_{child}_{dim}_deg'] = error
            if error is not None:
                errors.append(error)
        row[f'masked_bone_angle_{dim}_deg'] = float(np.mean(errors)) if errors else None
    for relation, sign in ordering(xyz, range(24)).items():
        row[relation] = sign
        row[relation + '_agrees_final_hybrik'] = sign == final_order[relation]
    item['fit_' + init] = joint_list(xyz - xyz[0])
    item['px_' + init] = joint_list(result['px'])
    item['metrics_' + init] = {key: val for key, val in row.items()
                              if key.startswith(('masked_', 'bone_', 'pose_', 'depth_', 'left_', 'right_'))}


def compare_starts(item, pair, bones):
    a, b = (result for _, result in pair)
    rotation = float(qangles(a['q'][1:22], b['q'][1:22]).mean())
    direction = direction_errors(a['xyz'], b['xyz'], bones)['mean_deg']
    item.update(i1_i2_rotation_deg=rotation, i1_i2_masked_direction_deg=direction)
    for row, _ in pair:
        row.update(i1_i2_rotation_deg=rotation, i1_i2_masked_direction_deg=direction)


def build_viewer(template, output):
    """Extend the archived viewer while keeping the original data.js read-only."""
    page = template.read_text(encoding='utf-8')
    if 'id="renderVariant"' in page:
        output.write_text(page, encoding='utf-8')
        return
    replacements = [
        ('<script src="data.js"></script>', '''<script src="../readout3d/data.js"></script>
<script src="../readout_render/render_data.js"></script>'''),
        ('</select></label>\n<label><input type="checkbox" id="raw"',
         '''</select></label>
<label id="renderOptions" hidden>渲染拟合变体 <select id="renderVariant"></select></label>
<label><input type="checkbox" id="raw"'''),
        ('</div>\n<div class="bar">', '''渲染拟合直接匹配整张彩色姿态图。PD 同时匹配 S1 对齐后的深度。选择变体后可对比 I1 和 I2。
</div>
<div class="bar">'''),
        ('const D=window.DATA, P=D.parents, STEPS=D.steps;',
         '''const D=window.DATA, RD=window.RENDER_DATA, P=D.parents;
const STEPS=RD ? RD.steps : D.steps;'''),
        ("['case','step','src','raw','fitI2','fitI1','hyb','tea']",
         '''$('step').max=STEPS.length-1;
$('step').value=Math.max(0,STEPS.indexOf(50));
if(RD){
 $('src').add(new Option('渲染拟合','render'));
 for(const method of ['P','PD'])for(const state of ['off','on']){
  const key=method+'_NRDF_'+state;
  const present=Object.values(RD.cases).some(C=>Object.values(C.steps).some(S=>S.render?.[key]));
  if(present)$('renderVariant').add(new Option(method+' · NRDF '+(state==='on'?'有':'无'),key));
 }
 $('src').value='render';
}
['case','step','src','renderVariant','raw','fitI2','fitI1','hyb','tea']'''),
        (" const S=C.steps[String(step)],src=$('src').value,R=S[src],H=C.hidden;",
         ''' const S=C.steps[String(step)]||{},src=$('src').value,H=C.hidden;
 const render=src==='render', variant=$('renderVariant').value;
 const renderCase=RD?.cases[key];
 const R=(render?renderCase?.steps[step]?.render?.[variant]:S[src])||{};
 $('renderOptions').hidden=!render;
 $('raw').disabled=render;
 const bones=(render&&renderCase?.bones)||H.map(j=>[P[j],j]);'''),
        (" const bones=H.map(j=>[P[j],j]);let s='遮挡骨头三维方向（对 HybrIK 最终图）：';",
         " let s='遮挡骨头三维方向（对 HybrIK 最终图）：';"),
        ("${R.nrdf_I2??'–'}°`;$('stats').innerHTML=s;",
         '''${R.nrdf_I2??'–'}°`;
 if(render){
  const fmt=(v,n=1)=>v==null?'–':Number(v).toFixed(n);
  s=s.split('<br>NRDF 改动')[0];
  for(const i of ['I1','I2']){
   const m=R['metrics_'+i]||{};
   s+=`<br>${i} · 二维误差 ${fmt(m.masked_bone_angle_2d_deg)}° · 姿态 MSE ${fmt(m.pose_mse,6)} · 逆深度 MSE ${fmt(m.depth_mse,6)}`;
  }
  s+=`<br>I1 / I2 平均关节旋转角距 ${fmt(R.i1_i2_rotation_deg)}° · 遮挡骨头角距 ${fmt(R.i1_i2_masked_direction_deg)}°`;
  if(!R.fit_I1&&!R.fit_I2)s+='<br>该变体在此步没有拟合结果。';
 }else if(!S[src])s+='<br>此来源未导出该步。';
 $('stats').innerHTML=s;'''),
        ('''  [['keypoint','#e4572e'],['color','#2e86de']].forEach(([n,col])=>{const px=S[n].px;''',
         '''  const layers=render
   ? [['I1','#f0a202'],['I2','#e4572e']].filter(([i])=>$('fit'+i).checked)
   : [['keypoint','#e4572e'],['color','#2e86de']];
  $('overlayLegend').textContent=render?'渲染拟合 · I1 橙黄，I2 红橙 · 空心圈 = 遮挡关节':'关键点头 · 红橙，颜色解析 · 蓝 · 空心圈 = 遮挡关节';
  layers.forEach(([n,col])=>{const px=(render?R['px_'+n]:S[n]?.px)||[];'''),
        ('''<div class="legend"><span><i style="background:#e4572e"></i>关键点头</span><span><i style="background:#2e86de"></i>颜色解析</span><span>空心圈 = 遮挡关节</span></div></div>''',
         '''<div class="legend" id="overlayLegend"></div></div>'''),
        (';ig.drawImage(im,0,0,512,512);', ';if(im.naturalWidth)ig.drawImage(im,0,0,512,512);'),
    ]
    for old, new in replacements:
        if page.count(old) != 1:
            raise ValueError(f'Cannot extend archived 3D viewer, expected one occurrence of {old[:80]!r}')
        page = page.replace(old, new, 1)
    output.write_text(page, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--output', type=Path, default=Path('analysis/readout_render'))
    parser.add_argument('--nrdf', type=Path)
    parser.add_argument('--without-prior', action='store_true', help='Run only NRDF-off variants for diagnostics')
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--threads', type=int, default=2)
    parser.add_argument('--iterations', type=int, default=60, help='L-BFGS iterations per scale')
    parser.add_argument('--sigma', type=float, default=.65, help='Final symmetric RGB blur in grid cells')
    args = parser.parse_args()
    if min(args.iterations, args.threads) < 1 or not np.isfinite(args.sigma) or args.sigma < 0:
        parser.error('Iterations and threads must be positive and sigma finite and nonnegative')
    torch.set_num_threads(args.threads)
    nrdf = None if args.without_prior else args.nrdf or Path(read_json(args.root / 'host.json')['paths']['nrdf_checkpoint'])
    fit_batch(args.root, args.root / args.output, nrdf, args.device, args.iterations, args.sigma, args.without_prior)


if __name__ == '__main__':
    main()
