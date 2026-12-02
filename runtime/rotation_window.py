"""Joint-wise rotation medoids in a five-preview window."""

import math

WINDOW_SIZE = 5
METHOD = 'jointwise_so3_geodesic_medoid'


def preview_request(step, history, joints):
    recent = history[-(WINDOW_SIZE - 1):]
    steps = [record['index'] + 1 for record in recent] + [step]
    if steps != list(range(step - WINDOW_SIZE + 1, step + 1)) or steps[0] < 1:
        raise ValueError('Missing contiguous raw previews for teacher update')
    return dict(steps=steps, previous_q0=[[[float(value) for value in quat] for quat in record['q0']]
                                        for record in recent],
                smpl_joint_indices=joints)


def medoid(steps, poses, joints):
    """Minimize summed SO(3) distances at each masked joint, with latest ties."""
    if (len(steps) != WINDOW_SIZE or steps[0] < 1 or
            list(steps) != list(range(steps[-1] - WINDOW_SIZE + 1, steps[-1] + 1)) or
            len(poses) != WINDOW_SIZE or any(len(pose) != 21 for pose in poses)):
        raise ValueError('Expected five consecutive raw HybrIK previews')
    if not joints or list(joints) != sorted(set(joints)) or any(not 1 <= joint <= 21 for joint in joints):
        raise ValueError('Invalid masked SMPL rotation indices')
    result = [list(quat) for quat in poses[-1]]
    selected = {}
    for joint in joints:
        samples = [pose[joint - 1] for pose in poses]
        units = []
        for quat in samples:
            values = tuple(map(float, quat))
            norm = math.hypot(*values)
            if len(values) != 4 or not math.isfinite(norm) or norm < 1e-8:
                raise ValueError('Invalid HybrIK quaternion in rotation window')
            units.append([x / norm for x in values])
        costs = [sum(2 * math.acos(min(1., abs(sum(x * y for x, y in zip(a, b)))))
                     for b in units) for a in units]
        best = min(costs)
        index = max(i for i, cost in enumerate(costs) if cost <= best + 1e-9)
        result[joint - 1] = list(samples[index])
        selected[str(joint)] = steps[index]
    return result, selected
