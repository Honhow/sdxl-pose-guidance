"""KN group recipes and kp25d Direct using D0's masked RMS search."""

from __future__ import annotations

from dataclasses import dataclass
import math

from kp25d_oracle import EVERY5
from plan import LINE_SCALES, LR


UNIT_SCALE = 1 / math.fsum(1 / step for step in EVERY5)


@dataclass(frozen=True)
class Recipe:
    spatial: str | None
    scale: float
    direct: str | None = None

    @property
    def method(self):
        if self.direct == 'hybrik':
            return 'direct_nrdf'
        if self.direct == 'kp25d_v2':
            return 'spatial_kp25d_direct' if self.spatial else 'kp25d_direct'
        return 'spatial'

    def protocol(self):
        steps = {step: self.scale * (1 / step) for step in EVERY5} if self.spatial else {}
        return dict(spatial_head=self.spatial, spatial_scale=self.scale, spatial_step_sizes=steps,
                    spatial_total=math.fsum(steps.values()), direct=self.direct, guided_steps=list(EVERY5),
                    direct_inner_steps=1 if self.direct else None,
                    direct_candidate_eta=[LR / (2 ** k) for k in range(LINE_SCALES)] if self.direct else [],
                    direct_acceptance='after < before - max(1e-12, before*1e-6)' if self.direct else None,
                    rotation_indices=list(range(21)) if self.direct == 'hybrik' else None)


RECIPES = dict(KN_off=Recipe('official', 1.), KN_k25=Recipe('kp25d_v2', UNIT_SCALE),
               KN_D0=Recipe('official', UNIT_SCALE, 'hybrik'),
               KN_D0k=Recipe('official', UNIT_SCALE, 'kp25d_v2'),
               KN_Dk=Recipe(None, 0., 'kp25d_v2'))


def hidden_loss(maps, label, hidden, config):
    """Apply the training loss to only the fixed hidden joints."""
    import torch
    from readout_kp25d_v2 import kp25d_v2_loss

    outside = label.new_tensor((-1., -1., 0.))
    selected = torch.where(hidden[..., None], label, outside)
    return kp25d_v2_loss(maps, selected, hidden, config)


def search(origin, gradient, mask, before, objective):
    import torch
    from spatial_update import mask_rms

    gradient = torch.where(mask.bool(), gradient, 0.)
    rms = mask_rms(gradient, mask)
    if not math.isfinite(before) or not bool(torch.isfinite(rms)):
        raise RuntimeError('Nonfinite kp25d Direct objective or gradient')
    trials = []
    if bool(rms > 0):
        direction = gradient / rms
        for scale in range(LINE_SCALES):
            lr = LR / (2 ** scale)
            candidate = torch.where(mask.bool(), origin - lr * direction, origin).detach()
            after = objective(candidate)
            accepted = math.isfinite(after) and after < before - max(1e-12, before * 1e-6)
            trials.append(dict(scale=scale, lr=lr, after=after if math.isfinite(after) else None,
                               accepted=accepted))
            if accepted:
                return candidate, dict(accepted=True, lr=lr, prior_before=before, prior_after=after, trials=trials)
    return origin, dict(accepted=False, lr=0., prior_before=before, prior_after=before, trials=trials)
