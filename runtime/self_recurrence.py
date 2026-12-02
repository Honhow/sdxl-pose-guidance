"""Masked Universal Guidance self-recurrence in Euler's sigma coordinates."""
from copy import copy
from math import sqrt

import torch


def renoise(sample, origin, mask, variance, generator):
    noise = torch.randn(sample.shape, dtype=sample.dtype, device=sample.device, generator=generator)
    return torch.where(mask.bool(), sample + sqrt(variance) * noise, origin)


@torch.no_grad()
def recurrent_spatial_step(controller, origin, timestep, sigma, target, *, seed, repeats):
    """Return the final guided state. The caller takes the final Euler step."""
    if repeats < 1:
        raise ValueError('Spatial recurrence requires at least one pass')
    scheduler = controller.pipe.scheduler
    index = scheduler.step_index
    mask = controller.common['mask'][:1]
    if repeats > 1:
        sigma_t, sigma_next = (float(s) for s in scheduler.sigmas[index:index+2])
        if not 0 <= sigma_next <= sigma_t:
            raise ValueError('Self-recurrence requires nonincreasing Euler sigmas')
        variance = sigma_t**2 - sigma_next**2
    passes = []
    value = origin
    for pass_index in range(repeats):
        moved, trace = controller.spatial_step(value, timestep, sigma, target)
        entry = dict(trace, pass_index=pass_index)
        if pass_index + 1 < repeats:
            # Only the final Euler call advances the live scheduler.
            trial_scheduler = copy(scheduler)
            eps, _, _ = controller.evaluate(moved, timestep, sigma)
            sample = trial_scheduler.step(eps, timestep, moved, s_churn=0.).prev_sample
            noise_seed = (seed * 1000 + index) * 1000 + pass_index
            generator = torch.Generator(device=origin.device).manual_seed(noise_seed)
            value = renoise(sample, origin, mask, variance, generator)
            entry.update(noise_seed=noise_seed, renoise_variance=variance)
        passes.append(entry)
    return moved, dict(trace, recurrence_passes=passes,
                       spatial_total_update_rms=sum(p['spatial_actual_update_rms'] for p in passes))
