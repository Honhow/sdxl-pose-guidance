"""OC T3. Freeze the hg selection, never the preview camera or shape."""
from copy import copy
from shutil import copyfile
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image
import torch

from common import digest, write_json
from engine import differentiable_rgb
from geometry import PARENTS
from hybrik_service import render_pose
from kp25d_oracle import bone_angles
from run_case_nrdf_teacher_bd import Recipe, direct, swap
from t4_geometry import FACE_OPENPOSE, openpose18
from torch_geometry import fk, project, qmat


@dataclass(frozen=True)
class Trial(Recipe):
    anchored: bool = True
    start_step: int = 5
    freeze_anchor: bool = False
    preview = True

    @property
    def steps_active(self):
        if self.start_step not in (5, 20):
            raise ValueError(self.start_step)
        return tuple(s for s in swap.RGB.steps if s >= self.start_step)

    def protocol(self):
        spec = super().protocol()
        spec.update(nrdf_rounds=int(self.fit != 'raw'), fixed_step_zero=not self.anchored,
                    frozen_teacher=True, rgb_target='P' if self.fit == 'raw' else self.fit,
                    preview='pre-update composited x0', anchored=self.anchored)
        if self.direct:
            spec['direct']['target'] = spec['rgb_target']
        if self.anchored:
            spec.update(selection='hg on raw OC', reference_step=self.start_step, radius_px=24, length_ratio=[.8, 1.2])
        if self.freeze_anchor:
            spec['frozen_from'] = self.start_step
        if self.start_step != 5:
            spec.update(steps=list(self.steps_active), clock='every5_20_50',
                        nominal_total=sum(swap.RGB.step_size(s) for s in self.steps_active),
                        depth_multipliers={str(s): 1. for s in self.steps_active})
        return spec


RECIPES = {}
for base, family, structure, weight, fits in (
        ('T4a','T4a','T4a',0.,('raw',)), ('BD_S3_w025','BD','S3',.25,('raw','1g','hg'))):
    for fit in fits:
        for use_direct in (False, True):
            suffix = '_D_oc' if use_direct else '_oc'
            label = f"{base}_A_{'P' if fit == 'raw' else fit}{suffix}"
            RECIPES[label] = Trial(family, structure, weight, 'oc', fit, use_direct)
            if family == 'T4a':
                RECIPES['T4a_P'+suffix] = Trial(family, structure, weight, 'oc', fit, use_direct, False)
S20 = {label.replace('_A_', '_A20_'): replace(recipe, start_step=20)
       for label, recipe in RECIPES.items() if label.startswith('BD_S3_w025_A_P_')}
swap.euler.RECIPES.update(RECIPES)
swap.euler.RECIPES.update(S20)
A5F = {label.replace('_A_', '_A5F_'): replace(recipe, freeze_anchor=True)
       for label, recipe in RECIPES.items() if recipe.family == 'BD' and recipe.fit in ('raw', '1g')}
swap.euler.RECIPES.update(A5F)


@dataclass(frozen=True)
class LateDirect(Trial):
    direct_start: int = 20
    map_steps: tuple = tuple(swap.RGB.steps)

    @property
    def direct_steps(self):
        if self.direct_start not in (5, 20, 30):
            raise ValueError(self.direct_start)
        return tuple(s for s in self.steps_active if s >= self.direct_start)

    def protocol(self):
        spec = super().protocol()
        spec['direct'].update(start_step=self.direct_start, steps=list(self.direct_steps))
        spec['map_steps'] = list(self.map_steps)
        return spec


LATE = {}
for suffix, anchor, freeze in (('', False, False), ('_A_1g', True, False), ('_A5F_1g', True, True)):
    for start in (20, 30):
        LATE[f'BD_S3_w025{suffix}_D{start}_oc'] = LateDirect(
            'BD', 'S3', .25, 'oc', '1g' if anchor else 'raw', direct=True,
            anchored=anchor, freeze_anchor=freeze, direct_start=start)
swap.euler.RECIPES.update(LATE)


def freeze_support(build):
    # Even when the first projection matches the fixed geometry, support()
    # may detect segments in the readout. Retain the actual first loss inputs.
    cached = None

    def support(pose):
        nonlocal cached
        if cached is None:
            cached = build(pose)
        mask, depth, metadata = cached
        return mask, depth, dict(metadata)

    return support


@dataclass(frozen=True)
class Rebuild(Trial):
    rebuild = True

    def protocol(self):
        spec = super().protocol()
        spec.update(fixed_step_zero=False, rebuild_step=20, nrdf_rounds=1,
                    rgb_target='P then hg', bd_target='P then hg', mask_target='P then hg',
                    selection='nrdf_h_g on step 20 preview', frozen_from=20)
        if self.direct:
            spec['direct']['target'] = spec['rgb_target']
        return spec


T20 = {f"BD_S3_w025_T20_hg{suffix}_oc": Rebuild('BD', 'S3', .25, 'oc', 'raw', bool(suffix), False)
       for suffix in ('', '_D')}
swap.euler.RECIPES.update(T20)


def chain(raw_uv, mask, free):
    x, y = np.rint(raw_uv).astype(int).T
    valid = (x >= 0) & (y >= 0) & (x < mask.shape[1]) & (y < mask.shape[0])
    children = [int(j) for j in np.flatnonzero(valid)
                if 1 <= PARENTS[j] <= 21 and mask[y[j], x[j]]]
    if (not children or [int(PARENTS[j])-1 for j in children] != free
            or any(PARENTS[child] != parent for parent, child in zip(children, children[1:]))):
        raise ValueError(f'Unexpected OC hg chain: {children}')
    return children


def swapped(g, teacher, children):
    q = torch.from_numpy(g['q24']).clone()
    indices = PARENTS[children]
    q[indices] = torch.from_numpy(teacher)[indices]
    rest, root, focal, principal = (torch.from_numpy(g[k]) for k in ('rest','root','focal','principal'))
    joints = fk(rest, qmat(q))
    uv = project(joints, root, focal, principal).numpy()
    # Preserve native GPU rounding for identical rotations and untouched joints.
    result = g['points'].copy()
    if not np.array_equal(q.numpy(), g['q24']):
        result[children] = uv[children]
    return result.astype(float)


def stabilize(uv, reference, children, previous=None):
    anchor = int(PARENTS[children[0]])
    delta = uv[anchor] - reference[anchor]
    distance = float(np.linalg.norm(delta))
    start = reference[anchor] + delta * (24 / distance) if distance > 24 else uv[anchor]
    # Both bounds matter when consecutive previews jump across the initial anchor.
    if previous is None:
        previous = reference[anchor]
    stride = float(np.linalg.norm(start - previous))
    if stride > 24:
        start = previous + (start - previous) * (24 / stride)
    out = uv.copy()
    # The collar is a virtual chain origin, absent from the official 18 landmarks.
    # Keep the visible SMPL joint unchanged and log the effective origin separately.
    cursor = start
    lengths = []
    for j in children:
        p = PARENTS[j]
        v = uv[j] - uv[p]
        base = reference[j] - reference[p]
        n, n0 = np.linalg.norm(v), np.linalg.norm(base)
        length = float(np.clip(n, .8*n0, 1.2*n0))
        direction = v/n if n else base/max(n0, 1.e-12)
        cursor = uv[j] if np.array_equal(cursor, uv[p]) and length == n else cursor + length*direction
        out[j] = cursor
        lengths.append(dict(child=j, raw_px=float(n), reference_px=float(n0), px=length, ratio=length/n0 if n0 else None, clamped=bool(length != n)))
    return out, dict(anchor=anchor, anchor_xy=start.tolist(), displacement_px=distance,
                     applied_px=float(np.linalg.norm(start - reference[anchor])),
                     step_px=min(stride, 24.), clamped=distance > 24 or stride > 24, lengths=lengths)


def raster(uv, landmarks):
    return render_pose(openpose18(uv, landmarks[list(FACE_OPENPOSE)]))


def set_band_target(bands, current, fixed):
    # The archived geometry can differ from an equivalent FK by GPU round-off.
    identical = (np.allclose(current.reference, fixed.reference, atol=1e-6, rtol=0)
                 and np.allclose(current.depths, fixed.depths, atol=1e-5, rtol=0))
    geometry = fixed if identical else current
    bands.reference, bands.depths = geometry.reference, fixed.depths
    bands.anchored_positions = not identical


def bind(recipe, pipe, common, heads, target, bands, folder, source, mask, client, teacher, original, identity):
    available = torch.from_numpy(np.array(source)).permute(2,0,1)[None].to(target)/255
    hole = torch.from_numpy(np.array(mask)>127)[None,None].to(target)
    reference = previous = None
    rebuild = getattr(recipe, 'rebuild', False)
    frozen = None
    initial = teacher
    goal = target.clone()
    # Each trajectory owns its mutable band geometry and first guidance reference.
    fixed_bands = bands
    if bands is not None:
        bands = copy(bands)
        if recipe.freeze_anchor:
            bands.support = freeze_support(bands.support)
    if recipe.direct:
        update = direct.bind_step(recipe, pipe, common, heads, goal, bands, folder, source,
                                  mask, client, teacher, original, identity)
    else:
        update = swap.bind_step(recipe, pipe, common, heads, goal, bands, folder)

    def apply(origin, timestep, sigma, step):
        nonlocal reference, previous, teacher, update, frozen
        if step not in recipe.steps_active:
            return update(origin, timestep, sigma, step)
        guard = direct.preserve_rng(origin) if isinstance(recipe, LateDirect) else direct.nullcontext()
        with torch.no_grad(), guard:
            eps, _ = swap.y1.evaluator(pipe, common, heads, timestep, False)(origin)
            rgb = differentiable_rgb(pipe, origin-sigma*eps, available, hole)
        if rebuild and step == 20:
            if frozen is not None:
                raise RuntimeError('Duplicate T20 rebuild')
            g, info, _ = client.call('t20_hg', rgb, anchors=initial['anchors'])
            teacher = {k[3:]: g.pop(k) for k in list(g) if k.startswith('hg_')}
            teacher.update({k:g[k] for k in ('rest','root','beta','principal','focal')})
            fixed = sorted(set(range(21)) - set(info['free_rotations']))
            np.testing.assert_array_equal(teacher['qtarget'][fixed], g['q24'][1:22][fixed])
            qpath = folder/'qbar.npz'
            np.savez_compressed(qpath, **teacher)
            frozen = dict(qbar_sha256=digest(qpath), qtarget_sha256=direct.array_hash(teacher['qtarget']),
                          free_rotations=info['free_rotations'], accepted_teacher_steps=info['accepted_teacher_steps'])
            for name, ref in [('original', original), ('P', initial)]:
                angles = bone_angles(teacher['joints3d_m'].astype(float), ref['joints3d_m'].astype(float),
                                     original['hidden'].astype(bool))
                frozen['qbar_to_'+name+'_deg'] = angles['hybrik_hidden_to_oracle_deg']
            png = folder/'target_020.png'
            Image.fromarray(np.rint(render_pose(teacher['openpose18_px'])*255).astype('uint8')).save(png)
            frozen['target_sha256'] = digest(png)
            goal.copy_(swap.fixed_rgb_target(png))
            current = swap.bd.BoneBands(mask, bands.bones, teacher['openpose18_px'], teacher['joints3d_m'])
            if recipe.direct:
                indices = direct.frozen_rotation_joints(teacher['uvtarget'], np.asarray(mask)>127, fallback=False)
                if not indices:
                    raise ValueError('No masked rotations for T20 Direct')
                frozen['rotation_indices'] = indices
                new_id = dict(identity, direct_qtarget_sha256=frozen['qtarget_sha256'], rotation_indices=indices)
                update = direct.bind_step(replace(recipe, fit='hg'), pipe, common, heads, goal, current,
                                          folder, source, mask, client, teacher, original, new_id)
            else:
                update = swap.bind_step(recipe, pipe, common, heads, goal, current, folder)
            write_json(folder/'qbar.json', frozen)
        else:
            with direct.preserve_rng(origin) if isinstance(recipe, LateDirect) else direct.nullcontext():
                g, _, _ = client.call('anchored_preview', rgb)
        if rebuild and step >= 20 and (not frozen or digest(folder/'qbar.npz') != frozen['qbar_sha256']
                or digest(folder/'target_020.png') != frozen['target_sha256']):
            raise RuntimeError('Missing or changed T20 target')
        record = dict(step=step, **{k:v.tolist() for k,v in g.items()})
        for name, ref in [('original',original), ('teacher',teacher)]:
            angle = bone_angles(g['xyz'].astype(float), ref['joints3d_m'].astype(float), original['hidden'].astype(bool))
            record['hidden_to_'+name+'_deg'] = angle['hybrik_hidden_to_oracle_deg']
        reuse = recipe.freeze_anchor and step != recipe.start_step
        if reuse:
            if frozen is None:
                raise RuntimeError('Missing A5F anchor')
            record.update(frozen)
        elif recipe.anchored:
            preview_keys = set(record)
            children = identity['hidden_children']
            uv = swapped(g, teacher['q24'], children)
            if reference is None:
                if step != recipe.start_step:
                    raise RuntimeError(f'Missing step {recipe.start_step}')
                reference = uv.copy()
            record['swapped_uv'] = uv.tolist()
            uv, limits = stabilize(uv, reference, children, previous)
            previous = np.asarray(limits["anchor_xy"])
            record.update(limits)
            positions = openpose18(uv, g['landmarks'][list(FACE_OPENPOSE)])
            pixels = render_pose(positions)
            if bands is not None:
                current = swap.bd.BoneBands(mask, bands.bones, positions, teacher["joints3d_m"])
                set_band_target(bands, current, fixed_bands)
                record.update(band_reference=bands.reference.tolist(), band_depths=bands.depths.tolist())
            goal.copy_(torch.from_numpy(pixels.transpose(2,0,1)[None]-.5))
        else:
            uv = teacher['uvtarget']
            record.update(displacement_px=0., applied_px=0., step_px=0., clamped=False)
            if not rebuild:
                pixels = target[0].permute(1,2,0).cpu().numpy()+.5
        png = folder/f'target_{step:03d}.png'
        if rebuild:
            record.update(target_uv=uv.tolist(), target_sha256=identity['fixed_target_sha256'],
                          teacher='hg' if frozen else 'P')
            if frozen:
                record.update(frozen)
        elif reuse:
            copyfile(folder/'target_005.png', png)
            if digest(png) != frozen['target_sha256']:
                raise RuntimeError('Changed A5F anchor')
        else:
            Image.fromarray(np.rint(pixels*255).astype('uint8')).save(png)
            record.update(target_uv=uv.tolist(), target_sha256=digest(png))
            if recipe.freeze_anchor:
                if frozen is not None:
                    raise RuntimeError('Duplicate A5F anchor')
                frozen = {k:v for k,v in record.items() if k not in preview_keys}
        log = png.with_suffix('.json')
        write_json(log, record)
        moved, details, eps, pose = update(origin, timestep, sigma, step)
        details.update(preview_sha256=digest(log), target_sha256=record['target_sha256'])
        return moved, details, eps, pose
    return apply

