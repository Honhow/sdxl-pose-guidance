"""Quaternion readout from frozen conditional SDXL pose features."""

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from plan import LR, LINE_SCALES
from torch_geometry import track


FORMAT = 'sdxl-inpaint-smpl21-wxyz-v1'
FEATURE_GRID = 32
ROI_GRID = 4
JOINTS = 21


class QuaternionHead(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.features = nn.Sequential(nn.LayerNorm((channels, ROI_GRID, ROI_GRID)),
                                      nn.Conv2d(channels, 32, 1), nn.SiLU(), nn.Flatten())
        self.output = nn.Sequential(nn.Linear(32 * ROI_GRID ** 2 + 1, 128), nn.SiLU(), nn.Linear(128, JOINTS * 4))
        nn.init.normal_(self.output[-1].weight, std=.001)
        nn.init.zeros_(self.output[-1].bias)
        self.register_buffer('identity', torch.tensor([1., 0., 0., 0.]), persistent=False)

    def forward(self, features, timestep):
        timestep = timestep.reshape(-1, 1).to(features) / 999
        hidden = torch.cat((self.features(features.float()), timestep), dim=1)
        return F.normalize(self.output(hidden).reshape(-1, JOINTS, 4) + self.identity, dim=-1)


def features(pipe, aggregator, hooks, use_emb, timestep, bbox):
    """Sample a 4×4 grid over the body crop in the aggregated feature map."""
    emb = None
    if use_emb:
        emb = pipe.unet.time_embedding(pipe.unet.time_proj(timestep.expand(1)).to(pipe.unet.dtype), None)
    values = aggregator.aggregate(hooks.tensor((FEATURE_GRID, FEATURE_GRID)).float(), emb)
    x0, y0, x1, y1 = values.new_tensor(bbox) / 512 - 1
    fractions = (torch.arange(ROI_GRID, device=values.device, dtype=values.dtype) + .5) / ROI_GRID
    y, x = torch.meshgrid(y0 + (y1 - y0) * fractions, x0 + (x1 - x0) * fractions, indexing='ij')
    return F.grid_sample(values, torch.stack((x, y), dim=-1)[None], align_corners=False)


def load(path, channels, signature, device):
    checkpoint = torch.load(path, weights_only=True, map_location='cpu')
    if (checkpoint['format'], checkpoint['channels'], checkpoint['extractor']) != (FORMAT, channels, signature):
        raise ValueError('3D head checkpoint and the frozen SDXL/Spatial feature extractor differ')
    head = QuaternionHead(channels)
    head.load_state_dict(checkpoint['head'], strict=True)
    return head.to(device).eval().requires_grad_(False)


def rotation_error(prediction, target):
    """Sign-invariant angular error in degrees, one value per joint."""
    prediction = F.normalize(prediction, dim=-1)
    target = F.normalize(target, dim=-1)
    same = (prediction - target).norm(dim=-1)
    flip = (prediction + target).norm(dim=-1)
    return torch.rad2deg(4 * torch.atan2(torch.minimum(same, flip), torch.maximum(same, flip)))


@torch.no_grad()
def collect(pipe, scheduler, aggregator, hooks, use_emb, common, available, pixelmask,
            noise, bbox, client, root, signature, steps):
    from common import write_json
    from engine import differentiable_rgb
    from model import forward

    latent = noise.clone() * scheduler.init_noise_sigma
    collected_features, labels, times = [], [], []
    extra = {key: common[key] for key in ('text_embeds', 'time_ids')}
    for index, timestep in enumerate(scheduler.timesteps[:max(steps)]):
        selected = index + 1 in steps
        feature_sink = (lambda: collected_features.append(
            features(pipe, aggregator, hooks, use_emb, timestep, bbox)[0].half().cpu().numpy())) if selected else (lambda: None)
        eps, _ = forward(pipe, latent, timestep, common['mask'], common['masked_image_latent'],
                         common['context'], extra, hooks=hooks, feature_sink=feature_sink)
        if selected:
            sigma = scheduler.sigmas[scheduler.step_index].to(latent)
            rgb = differentiable_rgb(pipe, latent-sigma*eps, available, pixelmask)
            estimated, _, _ = client.call('estimate', rgb)
            labels.append(estimated['q'])
            times.append(float(timestep))
        latent = scheduler.step(eps, timestep, latent).prev_sample
        hooks.clear()
    features_array, labels_array = np.stack(collected_features), np.stack(labels)
    if not np.isfinite(features_array).all() or not np.isfinite(labels_array).all():
        raise RuntimeError('Nonfinite 3D readout training sample')
    temporary = root / 'readout_3d_samples.tmp'
    with temporary.open('wb') as stream:
        np.savez_compressed(stream, features=features_array, quaternions=labels_array, timesteps=np.asarray(times, np.float32))
    temporary.replace(root / 'readout_3d_samples.npz')
    write_json(root/'readout_3d_samples.json', dict(extractor=signature, steps=list(steps), count=len(times)))


def predict(controller, value, timestep):
    common = controller.common
    pipe = controller.pipe
    scaled = pipe.scheduler.scale_model_input(value, timestep)
    sample = torch.cat((scaled, common['mask'][1:2], common['masked_image_latent'][1:2]), dim=1)
    controller.hooks.clear()
    pipe._colour_unet_original_forward(sample.to(pipe.unet.dtype), timestep,
        encoder_hidden_states=common['context'][1:2],
        added_cond_kwargs={key: common[key][1:2] for key in ('text_embeds', 'time_ids')}, return_dict=False)
    value = features(pipe, controller.head, controller.hooks, controller.spec['use_emb'], timestep, controller.pose_bbox)
    return controller.pose_head_3d(value, timestep)


def step(controller, origin, timestep, sigma):
    from engine import mask_rms
    from resource_guard import check

    check()
    _, arrays, teacher, _ = controller.target_for(origin, timestep, sigma, True)
    target = torch.as_tensor(arrays['qtarget'], device=origin.device)[None]
    q2 = torch.as_tensor(arrays['q0'], device=origin.device)[None]
    mask = controller.common['mask'][:1]
    with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
        value = origin.detach().requires_grad_(True)
        q1 = predict(controller, value, timestep)
        loss = track(q1, target)
        gradient = torch.autograd.grad(loss, value)[0] * mask
    if not bool(torch.isfinite(gradient).all()) or not bool(torch.isfinite(loss)):
        raise RuntimeError('Nonfinite 3D readout loss or latent gradient')
    q1, before = q1.detach(), float(loss.detach())
    controller.hooks.clear()
    rms = mask_rms(gradient, mask)
    result, q1_after = origin, q1
    trials = []
    accepted = False
    with torch.no_grad():
        if float(rms) > 0:
            direction = gradient / rms
            for k in range(LINE_SCALES):
                eta = LR / (2 ** k)
                candidate = torch.where(mask.bool(), origin - eta * direction, origin)
                pose = predict(controller, candidate, timestep)
                after = float(track(pose, target))
                accepted = bool(np.isfinite(after) and after < before - max(1e-12, before * 1e-6))
                trials.append(dict(eta=eta, loss=after if np.isfinite(after) else None, accepted=accepted))
                if accepted:
                    result, q1_after = candidate, pose
                    break
        q2_after = q2
        if accepted:
            _, _, rgb = controller.evaluate(result, timestep, sigma, True)
            estimated, _, _ = controller.client.call('estimate', rgb)
            q2_after = torch.as_tensor(estimated['q'], device=origin.device)[None]
        info = dict(accepted=accepted, before=before, after=float(track(q1_after, target)), trials=trials,
                    update_rms=float(mask_rms(result-origin, mask)), gradient_rms=float(rms),
                    q1_q2_deg=float(rotation_error(q1, q2).mean()), q2_q3_deg=float(rotation_error(q2, target).mean()),
                    q2_after_q3_deg=float(rotation_error(q2_after, target).mean()))
        arrays.update(q1=q1[0].cpu().numpy(), q1_after=q1_after[0].cpu().numpy(), q2_after=q2_after[0].cpu().numpy())
    return result, info, teacher, arrays
