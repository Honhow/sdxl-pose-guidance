"""Frozen global NRDF teachers for the T4a, BD and masked Direct paths."""
from dataclasses import dataclass
import numpy as np
import run_case_bd_s1_direct as direct
from run_case_bd_s1_direct import swap, read_json, digest, archive_arrays, array_hash, frozen_rotation_joints


@dataclass(frozen=True)
class Recipe(swap.Recipe):
    fit: str
    direct: bool = False

    @property
    def body_maps(self):
        return self.family == "BD" and (not self.direct or bool(self.weight))

    def protocol(self):
        if self.family == 'T4a':
            spec = dict(family='T4a', structure='T4a', teacher='oc',
                        rgb_head='official', spatial_support='global', optimizer='masked_rms_gd',
                        schedule=swap.RGB.schedule, steps=list(swap.RGB.steps), step_size='1/s',
                        substeps=['rgb'], body_depth=False, body_mask=False)
        else:
            spec = super().protocol()
            spec.update(bd_target=self.fit, mask_target=self.fit if self.weight else None)
        spec.update(rgb_target=self.fit, nrdf_norm='global', nrdf_rounds=1, fixed_step_zero=True)
        if self.direct:
            spec['direct'] = direct.direct_protocol('F1pkFD_oc')['direct']
            spec['direct'].update(target=self.fit, rotation_indices='frozen_rotation_joints(teacher.uvtarget, mask)')
            spec['substeps'].append('direct')
        return spec


RECIPES = {f'BD_{s}_w025_{fit}{suffix}_oc': Recipe('BD', s, .25, 'oc', fit, bool(suffix))
           for s in ('S3', 'S5') for fit in ('hg', '1g')
           for suffix in ('', '_D')}
for name, mode in [('T4a', 'T4a'), ('BD_seq_w0', 'seq'), ('BD_sim_w0', 'sim')]:
    for fit in ('hg', '1g'):
        for suffix in ('', '_D'):
            RECIPES[f'{name}_{fit}{suffix}_oc'] = Recipe(name.split('_')[0], mode, 0., 'oc', fit, bool(suffix))
swap.euler.RECIPES.update(RECIPES)


def fitted_targets(root, case, recipe, black, historical, mask, device):
    path = direct.teacher_path(root, case, recipe)
    raster = path.with_suffix('.png')
    if recipe.teacher != 'oc':
        raise ValueError('Expected black-input teacher')
    source = black['input_sha256']
    meta = read_json(path.parent / 'complete.json')
    sha = digest(root / 'poses' / case / recipe.teacher / 'P.npz')
    if (meta['source_sha256'] != source or meta['raw_sha256'] != sha or
            any(meta['files'][p.name] != digest(p) for p in (path, raster))):
        raise ValueError(f'Changed teacher {path}')
    data = archive_arrays(path)
    bones = read_json(root / 'teachers' / case / 'seed100/target_input.json')['masked_bones']
    bands = None if recipe.family == "T4a" else swap.bd.BoneBands(mask, bones, data['openpose18_px'], data['joints3d_m'])
    identity = dict(teacher_input_sha256=source, black_input_sha256=black['input_sha256'],
                    P_sha256=sha, fitted_sha256=digest(path), fixed_target_sha256=digest(raster))
    if getattr(recipe, 'anchored', False):
        from run_case_anchored_t3 import chain
        raw = archive_arrays(path.parent/'raw.npz')
        identity['hidden_children'] = chain(raw['uvtarget'], np.asarray(mask)>127, meta['results']['hg']['free_rotations'])
        identity['teacher_raster_sha256'] = identity.pop('fixed_target_sha256')
    if recipe.direct:
        rotations = frozen_rotation_joints(data['uvtarget'], np.asarray(mask) > 127, fallback=False)
        if not rotations:
            raise ValueError(f'No masked rotations for {path}')
        identity.update(direct_qtarget_sha256=array_hash(data['qtarget']), rotation_indices=rotations)
    return swap.fixed_rgb_target(raster).to(device), bands, identity
