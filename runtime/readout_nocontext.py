"""Shared head identities and guidance recipes for the no-context experiment."""

from common import digest, read_json
from readout_pose2d import head_config, make_head
from readout_skel25d import RECIPES as PRIOR_RECIPES, Recipe, training_config

BASE_MODEL = 'stabilityai/stable-diffusion-xl-base-1.0'
FORMAT = 'sdxl-skeleton-depth-nocontext-v1'
HEADS = {f'{head}{mode}': head for mode in 'FB' for head in ('S25a', 'S25b')}
RGB_HEADS = tuple(name for name, family in HEADS.items() if family == 'S25b')
RECIPES = {'P2fo': Recipe('P2f')}
for mode in 'FB':
    for label in ('S25a', 'S25a_d', 'S25b', 'S25b_rgb'):
        prior = PRIOR_RECIPES[label]
        family, _, suffix = label.partition('_')
        RECIPES[family + mode + ('_' + suffix if suffix else '')] = Recipe(
            prior.rgb + mode if prior.rgb in HEADS.values() else prior.rgb,
            prior.depth + mode if prior.depth else None,
        )


def training_input(variant):
    family = HEADS[variant]
    return dict(family=family, model=BASE_MODEL if variant.endswith('B') else 'inpainting',
                mode='whole_image_noise' if variant.endswith('B') else 'all_black',
                full_black_probability=None if variant.endswith('B') else 1.)


def checkpoint_path(root, variant):
    folder = root / variant
    path = folder / 'best.pt'
    receipt = read_json(folder / 'complete.json')
    hashes = read_json(folder / 'official_head_hashes.json')
    if digest(path) != receipt['checkpoint_sha256'] or not hashes['unchanged'] or hashes['before'] != hashes['after']:
        raise ValueError(f'Checkpoint or official-head provenance changed for {variant}')
    return path


def load_head(path, variant, pipe, hooks, official, calibration):
    import torch

    saved = torch.load(path, map_location='cpu', weights_only=True)
    config = saved['config']
    inputs = training_input(variant)
    expected = training_config(head_config(official, pipe.unet), HEADS[variant])
    if (saved['format'] != FORMAT or saved['variant'] != variant or saved['depth'] != calibration
            or saved['training_input'] != inputs or config['validation_input'] != inputs['mode']
            or any(config.get(key) != value for key, value in expected.items())
            or hooks.layers != list(zip(config['idxs'], config['dims']))):
        raise ValueError(f'No-context head or Inpainting hook mismatch: {path}')
    head = make_head(config, pipe.unet.device)
    head.load_state_dict(saved['aggregation_network'], strict=True)
    return head.eval().requires_grad_(False)
