"""Additional HybrIK operation packaged only for the moving teacher experiment."""

from pathlib import Path

import numpy as np

from common import PACKAGE, digest, read_json, within, write_json
from moving_teacher import project_update

# The deployment copies the existing service beside this entry point.
import moving_teacher_base_service as base


class MovingService(base.Service):
    def __init__(self, root):
        # Check the only source image before base.Service constructs the HybrIK crop.
        pins = read_json(PACKAGE / 'moving_inputs.json')
        for path, sha in pins.items():
            if digest(PACKAGE / path) != sha:
                raise ValueError(f'Changed moving teacher input {path}')
        super().__init__(root)
        if not self.visible_input_only:
            raise ValueError('Moving teacher requires HybrIK anchors from the black input')

    def request(self, request):
        if request['operation'] != 'moving_read':
            return super().request(request)
        from torch_geometry import fk, project, qmat

        folder = Path(request['folder'])
        if not within(folder, self.root):
            raise ValueError('Moving teacher IPC escaped result root')
        image = np.load(folder / 'rgb.npy', allow_pickle=False)
        if image.shape != (3, 1024, 1024) or image.dtype != np.float32 or not np.isfinite(image).all():
            raise ValueError('Invalid moving teacher preview')
        image = self.torch.from_numpy(image).cuda()
        native, _, _ = self.read_geometry(image, None)
        with self.torch.no_grad():
            native_xyz = fk(native['rest'], qmat(native['q24'])) + native['root']
        reading = native['q24'][1:22].cpu().numpy()
        arrays = dict(reading_q=reading, reading_xyz=native_xyz.cpu().numpy(),
                      reading_uv=native['points'].cpu().numpy())
        info = {}
        kind = request['kind']
        free = request['free_rotations']
        if kind == 'prior':
            # Pi(theta) uses the preview's visible pose, shape and camera. There is
            # no teacher term in this ablation's Direct objective.
            anchors = self.original_points
            try:
                self.original_points = [None] * 18
                fitted, info = self.fit_target(native, None, {}, True, False, False, False,
                                               free_rotations=free)
            finally:
                self.original_points = anchors
            arrays.update(fitted)
        elif kind == 'update':
            path = Path(request['initial'])
            if not within(path, self.root.parent.parent / 'observations') or digest(path) != request['initial_sha256']:
                raise ValueError('Changed frozen teacher geometry')
            with np.load(path, allow_pickle=False) as data:
                initial = dict(data)
            def fit(geometry, rotations):
                geo = {key: image.new_tensor(value) for key, value in geometry.items()}
                geo['points'] = project(fk(geo['rest'], qmat(geo['q24'])), geo['root'], geo['focal'], geo['principal'])
                return self.fit_target(geo, None, {}, True, True, True, False, free_rotations=rotations)

            fitted, info = project_update(initial, np.asarray(request['current_q'], dtype=np.float32), reading, free,
                                          request['rule'], request['alpha'], fit)
            arrays.update(fitted)
        elif kind != 'read':
            raise ValueError(f'Invalid moving teacher request {kind}')
        if any(p.requires_grad or p.grad is not None for module in (self.model, self.nrdf)
               for p in module.parameters()):
            raise RuntimeError('A HybrIK or NRDF parameter received a gradient')
        np.savez_compressed(folder / 'response.npz', **arrays)
        write_json(folder / 'response.json', info)
        return info


if __name__ == '__main__':
    base.Service = MovingService
    base.main()
