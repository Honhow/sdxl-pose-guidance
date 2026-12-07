"""Check no-context training inputs, transferred heads and oracle recipes on CPU."""

import argparse
import csv
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import torch
from torch import nn

from test_readout_skel25d_cpu import PROJECT, test_convention_and_augmentation, test_raster, test_sparse_loss
from common import digest, read_json
from evaluate_readout_nocontext import archived_rows, check_priors, swap_preference
from kp25d_oracle import CASES, SEEDS
from model import Features
from nocontext_batch import ORDER, POSE2D_BATCH, SKEL_BATCH, preflight
from nocontext_transfer import image_at, write_bundle
from pose2d_data import FULL_BOX
from readout_nocontext import FORMAT, HEADS, RECIPES, load_head, training_input
from readout_pose2d import head_config, make_head
from readout_skel25d import RECIPES as PRIOR, STEP_RULE, training_config
from run_case_nocontext import observer_recipe
from train_readout_nocontext import BaseExtractor, all_black_features


def test_inputs():
    def latents(_clean, mask, seed):
        assert mask.shape == (1024, 1024) and mask.all() and seed == 44
        # Match the conditioning interfaces used by the real all-black Inpainting extractor.
        return 'clean_latent', 'noise', 'ones', 'black_condition'

    def features(noisy, step, mask, conditioning):
        assert (noisy, step, mask, conditioning) == ('noisy_latent', 30, 'ones', 'black_condition')
        return 'inpaint_features'

    inpaint = SimpleNamespace(latents=latents, noisy=lambda z, noise, step: 'noisy_latent', features=features)
    assert all_black_features(inpaint, object(), 30, 44) == 'inpaint_features'
    assert FULL_BOX == (0, 0, 1024, 1024)

    clean = torch.full((1, 4, 2, 2), 3.)
    context = torch.ones(1, 3)
    extra = {'text_embeds': torch.ones(1, 3), 'time_ids': torch.zeros(1, 6)}
    checks = []

    def unet(sample, time, *, encoder_hidden_states, added_cond_kwargs, return_dict):
        assert sample.shape[1] == 4 and sample.dtype == torch.float16
        assert time == 981 and not return_dict
        assert torch.equal(encoder_hidden_states, context.half())
        assert all(torch.equal(value, extra[key].half()) for key, value in added_cond_kwargs.items())
        checks.append(sample)

    unet.dtype = torch.float16
    scheduler = SimpleNamespace(timesteps=torch.tensor([991., 981.]), sigmas=torch.tensor([5., 2.]),
                                _step_index=0, scale_model_input=lambda value, time: value / 2)
    base = BaseExtractor.__new__(BaseExtractor)
    base.pipe = SimpleNamespace(_encode_vae_image=lambda image, generator: image * .5,
                                unet=unet, scheduler=scheduler)
    base.hooks = SimpleNamespace(clear=lambda: None)
    base.rgb = lambda image: image
    base.device, base.context, base.extra = 'cpu', context, extra
    with patch('train_readout_nocontext.captured_features', return_value='base_features'):
        assert base.read(clean, 2, 44) == 'base_features'
    expected_noise = torch.randn(clean.shape, generator=base.generator(44 ^ 0x5D74))
    torch.testing.assert_close(checks[0], ((clean * .5 + 2 * expected_noise) / 2).half())
    assert scheduler._step_index is None


def test_recipes_and_checkpoints(tmp):
    oracle = STEP_RULE.protocol()
    assert len(RECIPES) * len(CASES) * len(SEEDS) == 36 and len(ORDER) == 17
    for label, recipe in RECIPES.items():
        protocol = recipe.protocol()
        assert all(protocol[key] == value for key, value in oracle.items() if key not in ('head', 'loss'))
        if label == 'P2fo':
            assert {key: protocol[key] for key in oracle} == dict(oracle, head='P2f')
        else:
            family, _, suffix = label.partition('_')
            old_label = family[:4] + ('_' + suffix if suffix else '')
            assert observer_recipe(recipe) == PRIOR[old_label]
    conv = nn.Conv2d(9, 8, 1)
    unet = SimpleNamespace(up_blocks=[SimpleNamespace(resnets=[SimpleNamespace(conv2=conv)])],
                           config=SimpleNamespace(in_channels=9, _name_or_path='/model/snapshots/test'),
                           device='cpu')
    pipe = SimpleNamespace(unet=unet)
    official = tmp / 'official.pt'
    options = dict(use_output_head=True, bottleneck_sequential=False)
    torch.save(dict(config=dict(idxs=[0], dims=[8], projection_dim=128, save_timestep=[0],
                                num_timesteps=1000, use_emb=True, aggregation_kwargs=options)), official)
    before = digest(official)
    rgb_reference = head_config(official, unet)
    hooks = Features(unet, [0])
    try:
        for variant, family in HEADS.items():
            spec = training_input(variant)
            assert spec['mode'] == ('all_black' if variant.endswith('F') else 'whole_image_noise')
            assert spec['full_black_probability'] == (1. if variant.endswith('F') else None)
            config = dict(training_config(rgb_reference, family), validation_input=spec['mode'])
            path = tmp / (variant + '.pt')
            depth = dict(scale=2.)
            head = make_head(config, 'cpu')
            torch.save(dict(config=config, variant=variant, format=FORMAT, depth=depth, training_input=spec,
                            aggregation_network=head.state_dict()), path)
            loaded = load_head(path, variant, pipe, hooks, official, depth)
            assert all(not parameter.requires_grad for parameter in loaded.parameters())
            expected_channels = 1 if family == 'S25a' else 4
            with torch.no_grad():
                assert loaded(torch.zeros(1, 8, 8, 8), torch.zeros(1, 1280)).shape[1] == expected_channels
    finally:
        hooks.close()
    assert digest(official) == before


def test_transfer(tmp):
    path = tmp / 'payload'
    path.write_bytes(b'copy from workstation2')
    write_bundle(tmp, 'bundle', {'payload': path})
    assert (tmp / 'bundle.sha256').read_text().strip() == digest(tmp / 'bundle.tar')
    assert read_json(tmp / 'bundle_manifest.json')['sha256']['payload'] == digest(path)
    assert image_at(tmp, '/source/img.jpg') == tmp / 'training_images/source/img.jpg'


def test_archive(root):
    p2f = root / 'checkpoints/P2f.pt'
    assert digest(p2f) == read_json(root / 'checkpoint_sources.json')['P2f']['sha256']
    saved = torch.load(p2f, map_location='cpu', weights_only=True)
    prior = read_json(root / 'P2b_config.json')['config']
    assert saved['variant'] == 'P2f'
    assert saved['config'] == prior
    make_head(saved['config'], 'cpu').load_state_dict(saved['aggregation_network'], strict=True)
    for family in set(HEADS.values()):
        archived = read_json(root / 'prior_skel25d' / f'{family}_config.json')
        assert training_config(prior, family) == archived['config']
    preflight(root)
    archived = root / 'prior_pose2d'
    protocol = read_json(archived / 'coco_protocol.json')
    with (archived / 'latent_swap_pairs.csv').open(newline='', encoding='utf-8-sig') as file:
        pairs = {index: (None, None, row) for index, row in enumerate(csv.DictReader(file))}
    assert len(pairs) == 500
    check_priors(root, protocol['test_sha256'], protocol['masks'], pairs)
    rgb = archived_rows(archived, 'latent_swap_joint_pixels.csv', ('official', 'P2b', 'P2f'), POSE2D_BATCH)
    depth = archived_rows(root / 'prior_skel25d', 'latent_swap_depth.csv', ('S25a', 'S25b', 'kp25d_v2'), SKEL_BATCH)
    assert {row['head'] for row in swap_preference(rgb, 'mean_px')} == {'official', 'P2b', 'P2f'}
    assert {row['head'] for row in swap_preference(depth, 'mean')} == {'S25a', 'S25b', 'kp25d_v2'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(17)
    local = PROJECT.parent / 'agent/tmp'
    scratch = local if local.is_dir() else Path(os.environ['TMPDIR'])
    with tempfile.TemporaryDirectory(dir=scratch, prefix='nocontext_cpu_') as folder:
        tmp = Path(folder)
        test_inputs()
        test_raster()
        test_convention_and_augmentation(tmp)
        test_sparse_loss()
        test_recipes_and_checkpoints(tmp)
        test_transfer(tmp)
    if args.batch:
        test_archive(args.batch.resolve())
    print('ALL PASSED')
