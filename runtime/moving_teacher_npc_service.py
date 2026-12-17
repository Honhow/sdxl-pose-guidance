"""Fit the c target with the same unanchored NRDF objective as b."""

from pathlib import Path

import numpy as np

from common import digest, within
from moving_teacher_npc import initial_in_preview, rotation_hash
from moving_teacher_np_service import CountedMovingService, base


class SkeletonService(CountedMovingService):
    def request(self, request):
        self.capture_projection = request['operation'] == 'moving_read'
        self.initial_q = None
        if self.capture_projection:
            request = dict(request, preview_teacher=True)
            if request['direct_goal'] == 'c':
                path = Path(request['initial'])
                if not within(path, self.root.parent.parent / 'observations') or digest(path) != request['initial_sha256']:
                    raise ValueError('Changed step-zero teacher for c projection')
                with np.load(path, allow_pickle=False) as arrays:
                    self.initial_q = arrays['qtarget']
            elif request['direct_goal'] != 'b':
                raise ValueError('Unsupported Direct projection')
        return super().request(request)

    def fit_target(self, geo, maxvals, diagnostics, need_nrdf, include_joints3d, include_t4_points,
                   render_target, **kwargs):
        reading_q24 = None
        if self.capture_projection:
            reading_q24 = geo['q24'].detach().cpu().numpy()
            if self.initial_q is not None:
                from torch_geometry import fk, project, qmat

                # The inherited reader already saved raw theta before calling fit_target.
                pose = dict(geo, q24=reading_q24)
                initial_pose = initial_in_preview(pose, self.initial_q, kwargs['free_rotations'])
                q24 = geo['q24'].new_tensor(initial_pose['q24'])
                points = project(fk(geo['rest'], qmat(q24)), geo['root'], geo['focal'], geo['principal'])
                geo = dict(geo, q24=q24, points=points)
        arrays, info = super().fit_target(geo, maxvals, diagnostics, need_nrdf, include_joints3d,
                                          include_t4_points, render_target, **kwargs)
        if reading_q24 is not None:
            arrays['reading_q24'] = reading_q24
            info['direct_projection_input_hidden_sha256'] = rotation_hash(arrays['q0'][kwargs['free_rotations']])
        return arrays, info


if __name__ == '__main__':
    base.Service = SkeletonService
    base.main()
