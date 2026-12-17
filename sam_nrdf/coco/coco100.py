"""Shared scheduling, teacher bands and commit checks. No evaluation dependencies."""
from pathlib import Path
import sys
import os
import numpy as np
from PIL import Image, ImageDraw
from common import read_json, write_json, digest
from coco40 import inputs, isolate as base_guard, angle, run_dir, target, visualize, LANDMARKS

SEEDS = (100, 101, 99)
OLD = 'coco40_20261215_121025_ws2'
PILOT = ('case_001_full', 'case_002_full', 'case_003_full')


def isolate():
    base_guard()

    def guard(event, args):
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            for p in (Path(os.fsdecode(args[0])), Path(os.fsdecode(args[0])).resolve()):
                if {'cases_new.json', 'original.png', 'coco40_originals', 'annotations',
                    'truth_openpose18.json', 'keypoints.json'}.intersection(x.lower() for x in p.parts):
                    raise PermissionError('Unmasked input or annotations')
    sys.addaudithook(guard)


def labels(n):
    return (f'B0_{n}', f'BD_S3_w025_N{n}_oc')


def old(row):
    return int(row['id'][5:8]) <= 40


def reused(n, row, seed):
    return n == 20 and old(row) and seed != 99


def dependency(folder):
    if list(folder.glob('failure*.json')):
        raise RuntimeError('n20 failed')
    if not (folder/'complete.json').exists():
        return False
    if read_json(folder/'complete.json')['steps'] != 20:
        raise ValueError('Wrong dependency')
    return True


def committed(dest, row, seed, label, n):
    if not (dest/'complete.json').is_file():
        return False
    run = read_json(dest/'complete.json')
    if any(run.get(k) != v for k,v in dict(label=label, steps=n, seed=seed,
           input_sha256=row['rgb_sha256'], mask_sha256=row['mask_sha256']).items()):
        raise ValueError(f'Incompatible resume {dest}')
    return all((dest/k).is_file() and digest(dest/k)==v for k,v in run['files'].items())


def selected_bones(mask, xy):
    from kp25d_readpos import COLORED_LIMBS
    # Match the 8px stroke of render_pose / BoneBands, including segments crossing
    # the hole with BOTH endpoints outside. Neck is the shoulder midpoint.
    result = []
    for a,b in COLORED_LIMBS:
        layer = Image.new('1', mask.size)
        ImageDraw.Draw(layer).line([tuple(xy[a]),tuple(xy[b])], fill=1, width=8)
        if (np.asarray(layer) & (np.asarray(mask)>127)).any():
            result.append([a,b])
    return result


def noise_field(seed, device='cuda'):
    import torch
    rng = torch.Generator(device=device).manual_seed(seed)
    return torch.randn((1,4,128,128), device=device, dtype=torch.float32, generator=rng)


def fields(path, device='cuda'):
    import torch
    result = {}
    with np.load(path) as saved:
        for seed in SEEDS:
            raw = noise_field(seed, device)
            rounded = raw.half().float()
            if seed==99 and device=='cuda':
                # Independent full-grid Philox audit in test_coco100_cuda.py.
                import hashlib
                sha = hashlib.sha256(rounded.cpu().numpy().tobytes()).hexdigest()
                if sha!='68891272d728919ea1dc29400c29ea13b5e0c0227810f43a176e62301b492715':
                    raise ValueError('Seed 99 does not match the archived CUDA grid')
            if seed != 99:
                reference = torch.from_numpy(saved[str(seed)]).to(device)
                for a,b in ((raw,reference),(rounded,reference.half().float())):
                    if not torch.equal(a.view(torch.uint8), b.view(torch.uint8)):
                        raise ValueError(f'CUDA Gaussian mismatch, seed {seed}')
            result[seed] = rounded
    return result


if __name__ == '__main__':
    isolate()
    from harmonize import poisson_harmonize
    tmp, raw, dest = map(Path, sys.argv[1:])
    result = poisson_harmonize(np.asarray(Image.open(raw)), np.asarray(Image.open(tmp/'source.png')),
                               np.asarray(Image.open(tmp/'mask.png')))
    Image.fromarray(result).save(dest)
