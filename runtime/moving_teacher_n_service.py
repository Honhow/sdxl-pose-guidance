"""Project a previously measured theta without another HybrIK inference."""

import hashlib
from pathlib import Path

import numpy as np

from common import digest, within, write_json
from moving_teacher import project_update


def project_reading(request, root, fit):
    path = Path(request['initial'])
    if not within(path, root.parent.parent / 'observations') or digest(path) != request['initial_sha256']:
        raise ValueError('Changed frozen teacher geometry')
    reading = np.asarray(request['reading_q'], dtype=np.float32)
    current = np.asarray(request['current_q'], dtype=np.float32)
    if any(value.shape != (21, 4) or not np.isfinite(value).all() for value in (reading, current)):
        raise ValueError('Invalid pre-Direct teacher rotations')
    reading_hash = hashlib.sha256(reading.tobytes()).hexdigest()
    if reading_hash != request['reading_sha256']:
        raise ValueError('Changed pre-Direct HybrIK reading')
    with np.load(path, allow_pickle=False) as data:
        initial = dict(data)
    arrays, info = project_update(initial, current, reading, request['free_rotations'],
                                  request['rule'], request['alpha'], fit)
    return arrays, dict(info, teacher_update_input_sha256=reading_hash)


def update_request(service, request):
    from torch_geometry import fk, project, qmat

    folder = Path(request['folder'])
    if not within(folder, service.root):
        raise ValueError('Moving teacher IPC escaped result root')

    def fit(geometry, rotations):
        geo = {key: service.torch.as_tensor(value, dtype=service.torch.float32, device='cuda')
               for key, value in geometry.items()}
        geo['points'] = project(fk(geo['rest'], qmat(geo['q24'])), geo['root'], geo['focal'], geo['principal'])
        return service.fit_target(geo, None, {}, True, True, True, False, free_rotations=rotations)

    arrays, info = project_reading(request, service.root, fit)
    if any(p.requires_grad or p.grad is not None for module in (service.model, service.nrdf)
           for p in module.parameters()):
        raise RuntimeError('A HybrIK or NRDF parameter received a gradient')
    np.savez_compressed(folder / 'response.npz', **arrays)
    write_json(folder / 'response.json', info)
    return info


if __name__ == '__main__':
    from moving_teacher_service import MovingService, base

    class PreDirectService(MovingService):
        def request(self, request):
            if request['operation'] == 'moving_update_from_read':
                return update_request(self, request)
            if request['operation'] == 'moving_read' and request['kind'] != 'prior':
                raise ValueError('Pre-Direct teacher recipes only read the Direct input preview')
            return super().request(request)

    base.Service = PreDirectService
    base.main()
