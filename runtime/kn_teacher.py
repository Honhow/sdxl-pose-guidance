"""Fixed black-input HybrIK + unguided kp25d teacher geometry."""

import numpy as np
import torch

from kp25d_oracle import SIZE
from nrdf_math import canonicalize_quat
from plan import TEACHER_ETA, TEACHER_STEPS, VISIBLE_SCALE_PX
from torch_geometry import fk, project, qmat


READ_STEPS = (1, 2, 3, 4, 5)
CHECK_STEPS = (1, 5, 10)
WEIGHTS = dict(visible_xy=4., hidden_xy=1., hidden_depth=1., nrdf=.25, visible_rotation=.05)
FIT_TRIALS = 12


def points_in_mask(uv, mask):
    inside = ((uv >= 0) & (uv < SIZE)).all(axis=-1)
    xy = np.floor(uv[inside]).astype(int)
    result = np.zeros(len(uv), dtype=bool)
    result[inside] = mask[xy[:, 1], xy[:, 0]]
    return result


def kp_coordinates(uv, xyz, root, focal):
    depth = (xyz[:, 2] - xyz[0, 2]) * focal[0] / root[2]
    return torch.cat((uv, depth[:, None]), dim=-1) / SIZE


def from_kp_coordinates(points, root, focal, principal):
    """Unproject with the black-input camera, keeping its pelvis depth gauge."""
    relative_z = points[:, 2] * SIZE * root[2] / focal[0]
    z = root[2] + relative_z
    return np.column_stack(((points[:, :2] * SIZE - principal) * z[:, None] / focal, z))


def confidence(log_probability):
    """Entropy concentration in [0, 1], with uniform maps receiving zero weight."""
    import math

    entropy = -(log_probability.exp() * log_probability).sum(dim=(-2, -1))
    return (1 - entropy / math.log(log_probability.shape[-2] * log_probability.shape[-1])).clamp(0, 1)


def assemble(geometry, q):
    full = torch.cat((geometry['q24'][:1], q, geometry['q24'][22:]))
    relative = fk(geometry['rest'], qmat(full))
    uv = project(relative, geometry['root'], geometry['focal'], geometry['principal'])
    xyz = relative + geometry['root']
    return full, uv, xyz, kp_coordinates(uv, xyz, geometry['root'], geometry['focal'])


def fit(geometry, readings, certainty, hidden, hidden_rotations, nrdf):
    """Optimize 21 local rotations with fixed shape, pelvis, camera and leaf rotations."""
    initial = geometry['q24'][1:22].detach()
    _, uv0, _, initial_points = assemble(geometry, initial)
    pixels = SIZE / VISIBLE_SCALE_PX
    rotation_weight = torch.ones_like(initial[:, 0])
    rotation_weight[hidden_rotations] = 0
    visible = ~hidden
    observations = torch.where(hidden[:, None], readings, initial_points)

    def objective(q):
        _, _, _, predicted = assemble(geometry, q)
        error = ((predicted - observations) * pixels).square()
        xy = error[:, :2].sum(dim=-1)
        relative_rotation = torch.minimum((q - initial).square().sum(-1), (q + initial).square().sum(-1))
        parts = dict(
            visible_xy=(xy * visible).sum() / visible.sum().clamp_min(1),
            hidden_xy=(xy * hidden * certainty).sum() / hidden.sum().clamp_min(1),
            hidden_depth=(error[:, 2] * hidden * certainty).sum() / hidden.sum().clamp_min(1),
            nrdf=nrdf(q[None]).mean(),
            visible_rotation=(relative_rotation * rotation_weight).sum() / rotation_weight.sum().clamp_min(1),
        )
        return sum(WEIGHTS[name] * value for name, value in parts.items()), parts

    def normalized(q):
        return canonicalize_quat(torch.nn.functional.normalize(q, dim=-1))

    with torch.no_grad():
        initial_loss, before = objective(initial)
    probe = initial.clone().requires_grad_(True)
    optimizer = torch.optim.LBFGS([probe], lr=TEACHER_ETA, max_iter=TEACHER_STEPS,
                                  max_eval=TEACHER_STEPS * FIT_TRIALS, line_search_fn='strong_wolfe',
                                  tolerance_grad=1e-8, tolerance_change=1e-10)
    best_q, best_loss = initial, float(initial_loss)
    history = []

    def closure():
        nonlocal best_q, best_loss
        optimizer.zero_grad()
        q = normalized(probe)
        loss, _ = objective(q)
        gradient, = torch.autograd.grad(loss, probe)
        if not bool(torch.isfinite(loss) and torch.isfinite(gradient).all()):
            raise RuntimeError('Nonfinite KN fitting objective or gradient')
        probe.grad = gradient
        if float(loss.detach()) < best_loss:
            history.append(dict(objective_before=best_loss, objective_after=float(loss.detach())))
            best_q, best_loss = q.detach(), float(loss.detach())
        return loss

    optimizer.step(closure)
    with torch.no_grad():
        q = best_q
        full, uv, xyz, points = assemble(geometry, q)
        _, after = objective(q)
    return dict(qtarget=q, fitted_q24=full, uv0=uv0, smpl24_px=uv, joints3d_m=xyz,
                kp25d=points, stitched_kp25d=observations), dict(
        weights=WEIGHTS, before={k: float(v) for k, v in before.items()},
        after={k: float(v) for k, v in after.items()}, history=history,
        optimizer=dict(method='L-BFGS with strong Wolfe search on normalized quaternions',
                       max_iterations=TEACHER_STEPS, initial_eta=TEACHER_ETA,
                       max_evaluations=TEACHER_STEPS * FIT_TRIALS, pixel_scale=VISIBLE_SCALE_PX,
                       selection='lowest evaluated full objective'))
