"""Count actual preview reads and NRDF fits, and render mixed poses."""

from pathlib import Path

import numpy as np

from common import digest, within, write_json
from moving_teacher import POSE_FIELDS
from moving_teacher_n_service import update_request
from moving_teacher_service import MovingService, base


class CountedMovingService(MovingService):
    def __init__(self, root):
        self.hybrik_calls = self.nrdf_projections = 0
        self.preview_teacher = False
        super().__init__(root)

    def infer(self, *args, **kwargs):
        self.hybrik_calls += 1
        return super().infer(*args, **kwargs)

    def fit_target(self, geo, maxvals, diagnostics, need_nrdf, include_joints3d, include_t4_points,
                   render_target, **kwargs):
        self.nrdf_projections += int(need_nrdf)
        return super().fit_target(geo, maxvals, diagnostics, need_nrdf,
                                  include_joints3d or self.preview_teacher,
                                  include_t4_points or self.preview_teacher, render_target, **kwargs)

    def materialize(self, request, folder):
        from torch_geometry import fk, project, qmat

        path = Path(request['direct_projection'])
        if not within(path, self.root.parent.parent / 'observations') or digest(path) != request['projection_sha256']:
            raise ValueError('Changed Direct projection for p teacher')
        with np.load(path, allow_pickle=False) as data:
            arrays = {key: data[key] for key in POSE_FIELDS}
        q = np.asarray(request['qtarget'], dtype=np.float32)
        if q.shape != (21, 4) or not np.isfinite(q).all():
            raise ValueError('Invalid mixed p teacher rotations')
        arrays['q24'][1:22] = q
        torch = self.torch
        with torch.no_grad():
            geo = {key: torch.as_tensor(value, device='cuda') for key, value in arrays.items()}
            xyz = fk(geo['rest'], qmat(geo['q24']))
            uv = project(xyz, geo['root'], geo['focal'], geo['principal'])
            points = self.openpose_points(geo, uv)
            arrays.update(qtarget=q, uvtarget=uv.cpu().numpy(), openposetarget=points,
                          joints3d_teacher=(xyz + geo['root']).cpu().numpy())
        np.savez_compressed(folder / 'response.npz', **arrays)
        return {}

    def request(self, request):
        folder = Path(request['folder'])
        if not within(folder, self.root):
            raise ValueError('Moving teacher IPC escaped result root')
        operation = request['operation']
        self.hybrik_calls = self.nrdf_projections = 0
        self.preview_teacher = operation == 'moving_read' and request.get('preview_teacher', False)
        if operation == 'moving_materialize_pose':
            info = self.materialize(request, folder)
        elif operation == 'moving_update_from_read':
            info = update_request(self, request)
        else:
            if operation == 'moving_read' and request['kind'] != 'prior':
                raise ValueError('Moving teacher recipes only read the Direct input preview')
            info = super().request(request)
        info.update(hybrik_calls=self.hybrik_calls, nrdf_projection_calls=self.nrdf_projections)
        write_json(folder / 'response.json', info)
        return info


if __name__ == '__main__':
    base.Service = CountedMovingService
    base.main()
