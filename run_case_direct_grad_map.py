"""Observe the existing D0 backward pass in the F1pkFD_oc worker."""
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

import run_case_kp25dF_guidance as runner
from common import write_json

CASES = ('ann_430225/lower_right_region',)
SEEDS = (100,)
LABEL = 'F1pkFD_oc'


def regions(mask, width):
    """Square dilation of the actual rectangular mask, clipped at canvas edges."""
    box = Image.fromarray(mask).getbbox()
    if box is None:
        raise ValueError('Empty mask')
    x, y, right, bottom = box
    if mask.sum() != (right-x)*(bottom-y):
        raise ValueError('Expected rectangular mask')
    expanded = mask.copy()
    expanded[max(y-width, 0):bottom+width, max(x-width, 0):right+width] = True
    return dict(inside=mask, ring=expanded & ~mask, outside=~expanded)


def energy(grad):
    return np.square(grad, dtype=np.float64).sum(axis=0)


def fractions(power, mask, width):
    total = float(power.sum())
    if not np.isfinite(total) or total <= 0:
        raise ValueError('Undefined gradient energy shares')
    return {name: float(power[area].sum()) / total for name, area in regions(mask, width).items()}


def overlay(preview, magnitude, mask):
    # Per-map log compression with the maximum mapped to white-yellow.
    level = np.log1p(100 * magnitude / magnitude.max()) / np.log(101)
    ramp = np.array([[14, 8, 41], [89, 22, 126], [197, 50, 95], [251, 125, 45], [255, 247, 151]])
    colors = np.stack([np.interp(level, np.linspace(0, 1, len(ramp)), channel)
                       for channel in ramp.T], axis=-1)
    heat = Image.fromarray(colors.astype('uint8')).resize(preview.size, Image.Resampling.BILINEAR)
    image = Image.blend(preview, heat, .60)
    x, y, r, b = Image.fromarray(mask).getbbox()
    ImageDraw.Draw(image).rectangle((x, y, r-1, b-1), outline='white', width=3)
    return image


def array(tensor):
    return tensor.detach().cpu().numpy()[0]


class RecordingController(runner.D0Controller):
    def evaluate(self, value, t, sigma, need_rgb=False):
        result = super().evaluate(value, t, sigma, need_rgb)
        if need_rgb and value.requires_grad:
            self.preview = array(result[2])
            # Leaf hook sees the VJP before engine multiplies by common['mask'].
            def observe(gradient):
                self.unmasked = array(gradient)
            value.register_hook(observe)
        return result

    def direct_gradient(self, origin, t, sigma, target_path, check=False, keep=False):
        result = super().direct_gradient(origin, t, sigma, target_path, check, keep)
        masked, _, rgb = result
        lat, rgb = self.unmasked, array(rgb)
        step = 1 + (991 - int(round(float(t)))) // 10
        folder = self.folder / 'direct_grad'
        folder.mkdir(exist_ok=True)
        prefix = folder / f'step{step:03d}'
        mask = array(self.pixelmask)[0].astype(bool)
        small = array(self.common['mask'])[0].astype(bool)
        rgb_power, lat_power = energy(rgb), energy(lat)
        shares = dict(rgb=fractions(rgb_power, mask, 32), latent=fractions(lat_power, small, 4))
        retained = float(energy(array(masked)).sum() / lat_power.sum())
        rgb_norm = np.sqrt(rgb_power)
        np.savez_compressed(prefix.with_suffix('.npz'), g_rgb=rgb_norm.astype('float16'),
                            g_lat=lat.astype('float16'), mask=mask, latent_mask=small)
        preview = Image.fromarray(np.rint(self.preview.transpose(1, 2, 0).clip(0, 1)*255).astype('uint8'))
        for layer, magnitude in [('rgb', rgb_norm), ('latent', np.sqrt(lat_power))]:
            overlay(preview, magnitude, mask).save(f'{prefix}_{layer}.png')
        write_json(prefix.with_suffix('.json'), dict(step=step, shares=shares, retained=retained,
                   rgb_energy=float(rgb_power.sum()), latent_energy=float(lat_power.sum())))
        del self.preview, self.unmasked
        return result


def generate(root, case):
    import fcntl
    from resource_guard import is_memory_error
    from select_gpu import GPU_RETRY_EXIT, InsufficientFreeMemory

    work = runner.output_folder(root, case) / 'workers/ocdirect'
    work.mkdir(parents=True, exist_ok=True)
    with (work / 'generation.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        recipes = {LABEL: runner.DIRECT_RECIPES[LABEL]}
        with patch.object(runner, 'DIRECT_RECIPES', recipes), patch.object(runner, 'SEEDS', SEEDS), \
                patch.object(runner, 'D0Controller', RecordingController):
            try:
                runner.generate_direct(root, case, 'oc', work, 'kp25dF', False)
            except Exception as error:
                if isinstance(error, InsufficientFreeMemory) or is_memory_error(error):
                    raise SystemExit(GPU_RETRY_EXIT) from error
                raise


if __name__ == '__main__':
    root, case = Path(sys.argv[1]).resolve(), sys.argv[2]
    if case not in CASES:
        raise ValueError(case)
    generate(root, case)
