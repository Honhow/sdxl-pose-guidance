"""Compare occluded readout and fixed-input Direct against the staged SDXL B0."""
from functools import lru_cache
import hashlib

import numpy as np
from PIL import Image

from analyze_t4 import dose, main, npz
from hybrik_service import render_pose
from t4_geometry import pixels
from prepare_t4_targets import sha


LABELS = ('B0_sdxl_baseline', 'R1_readout_occluded', 'R1b_b0final', 'R2_readout_occluded_direct',
          'R2b_b0final', 'D1_direct_only', 'D1b_b0final')
VISIBLE_FIELD = 'visible_readout_hybrik_mse'


@lru_cache(maxsize=4)
def visible_reference(mask_path, pose_path):
    """Rasterize the HybrIK anchors for analysis and use the split Spatial mask."""
    with Image.open(mask_path) as image:
        mask = np.asarray(image.convert('L')) > 127
    outside = ~mask.reshape(128, 8, 128, 8).any(axis=(1, 3))
    visible_pose = pixels(dose.read_json(pose_path)['points'])
    return render_pose(visible_pose, mask)[outside], outside, mask


def add_step_details(dest, tag, targets, rows):
    folder = dest / 'observations' / tag
    seed = rows[0]['seed']
    source = rows[0]['teacher_source']
    input_path = targets / f'seed{seed}' / f'teacher_{source}.npz'
    teacher = npz(input_path)
    qtarget = teacher['qtarget']
    qhash = hashlib.sha256(qtarget.tobytes()).hexdigest()
    trajectory = dose.read_json(dest / 'runs' / tag / 'complete.json')
    is_baseline = trajectory['method'] == 'baseline'
    uses_direct = trajectory['method'] in ('direct_nrdf', 'nrdf_only')
    active = set(trajectory['active_guidance_steps'])
    visible, outside, mask = visible_reference(
        dest / 'package/inputs/mask.png', targets / 'visible_pose_hybrik.json')
    rotation_uv = npz(input_path.with_name('teacher_input.npz'))['uv0'] if uses_direct and source != 'input' else teacher['uv0']
    rotations = dose.masked_rotation_joints(rotation_uv, mask)
    if uses_direct:
        pinned = dose.read_json(folder / 'direct_input_teacher.json')
        trace = dose.read_json(folder / 'direct_input_teacher_hashes.json')
        if (pinned['npz_sha256'] != sha(input_path) or pinned['qtarget_sha256'] != qhash
                or pinned['rotation_indices'] != rotations
                or trace != [dict(step=step, qtarget_sha256=qhash) for step in range(1, 101)]):
            raise ValueError(f'Direct input teacher trace differs from T4 for {tag}')
    if not is_baseline:
        if trajectory['teacher_source'] != source or trajectory['teacher_npz_sha256'] != sha(input_path):
            raise ValueError(f'Selected teacher provenance differs from T4 for {tag}')
        if trajectory['method'] != 'nrdf_only':
            png = input_path.with_name(f'target_{source}.png')
            if trajectory['fixed_target_sha256'] != sha(png):
                raise ValueError(f'Selected Spatial target differs from T4 for {tag}')
        recorded = npz(folder / 'hybrik_targets.npz')['qtarget']
        if not np.array_equal(recorded, np.broadcast_to(qtarget, recorded.shape)):
            raise ValueError(f'Recorded guidance target differs from T4 for {tag}')
    estimates = npz(folder / 'hybrik_steps.npz')
    estimate_indices = {int(i) + 1: k for k, i in enumerate(estimates['indices'])}
    for row in rows:
        step = row['step']
        with Image.open(folder / 'spatial_readout' / f'step_{step-1:03d}.png') as image:
            readout = np.asarray(image.convert('RGB'), dtype=np.float32) / 255
        # The saved PNG is the clipped, 8-bit conditional readout, after guidance.
        row[VISIBLE_FIELD] = float(np.mean((readout[outside] - visible) ** 2))
        row['hybrik_to_fixed_teacher_quat_deg'] = float(dose.quat_angle(
            estimates['q0'][estimate_indices[step]], qtarget)[rotations].mean()) if rotations else None
        row['hybrik_to_input_teacher_quat_deg'] = row['hybrik_to_fixed_teacher_quat_deg'] if source == 'input' else None
        info = dose.read_json(folder / f'step_{step-1:03d}.json')
        direct = info.get('direct', {})
        alignment = info.get('update_alignment', {})
        if uses_direct and step in active:
            if direct.get('qtarget_sha256') != qhash or direct.get('rotation_indices') != rotations:
                raise ValueError(f'Direct worker target differs at {tag}, step {step}')
        before, after = direct.get('prior_before'), direct.get('prior_after')
        row.update(direct_tracking_before=before, direct_tracking_after=after,
                   direct_tracking_drop=before-after if before is not None else None,
                   direct_tracking_drop_pct=100*(1-after/before) if before is not None and before>0 else None,
                   direct_input_qtarget_sha256=info.get('direct_input_qtarget_sha256'),
                   readout_update_norm=alignment.get('spatial_move_norm'),
                   direct_update_norm=alignment.get('nrdf_move_norm'),
                   displacement_cosine=alignment.get('displacement_cosine'))
        if not is_baseline:
            row['teacher_comparison_source'] = (
                'fixed step-zero Direct teacher' if direct else 'pre-guidance HybrIK estimate')


if __name__ == '__main__':
    main(labels=LABELS, prefix='readout_occluded', early_label=LABELS[1:], components=True,
         step_details=add_step_details, extra_final_fields=(VISIBLE_FIELD,), fixed_dose_reference=True,
         use_group_teacher_sources=True)
