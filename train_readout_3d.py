"""Fit the 3D readout to HybrIK pseudo-labels from disjoint source images."""

import argparse
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn import functional as F
from torch.utils.data import DataLoader, TensorDataset

sys.path.insert(0, str(Path(__file__).resolve().parent / 'runtime'))
from common import read_json, write_json
from readout_3d import FORMAT, QuaternionHead, rotation_error
from torch_geometry import track


def load_split(root, split, names):
    parts = []
    extractor = None
    for name in names:
        case = root / name
        meta = read_json(case / 'readout_3d_samples.json')
        if extractor is not None and extractor != meta['extractor']:
            raise ValueError(f'Feature extractor changed for {name}')
        extractor = meta['extractor']
        with np.load(case / 'readout_3d_samples.npz', allow_pickle=False) as saved:
            features, times, target = (saved[key] for key in ('features', 'timesteps', 'quaternions'))
            if len(features) != meta['count'] or times.shape != (len(features),) or target.shape != (len(features), 21, 4):
                raise ValueError(f'Incomplete {split} sample for {name}')
            if not all(np.isfinite(array).all() for array in (features, times, target)):
                raise ValueError(f'Nonfinite {split} sample for {name}')
            parts.append((features.astype(np.float32), times, target))
    return tuple(torch.from_numpy(np.concatenate(columns)) for columns in zip(*parts)), extractor


def validate(head, values):
    features, times, target = values
    head.eval()
    with torch.no_grad():
        angle = torch.cat([rotation_error(head(x, t), q) for x, t, q in
                           zip(features.split(64), times.split(64), target.split(64))])
    return dict(mean_deg=float(angle.mean()), median_deg=float(angle.median()),
                by_timestep={str(int(t)): float(angle[times == t].mean()) for t in times.unique()})


def train(root, splits, output, epochs=60):
    if len(set(splits['train']) & set(splits['validation'])) or min(map(len, splits.values())) == 0:
        raise ValueError('Train and validation must be nonempty and disjoint')
    torch.manual_seed(20261112)
    torch.set_num_threads(4)
    training, signature = load_split(root, 'training', splits['train'])
    validation, val_signature = load_split(root, 'validation', splits['validation'])
    if signature != val_signature:
        raise ValueError('Validation feature extractor differs from training')
    channels = training[0].shape[1]
    head = QuaternionHead(channels)
    batches = DataLoader(TensorDataset(*training), batch_size=32, shuffle=True)
    optimizer = torch.optim.AdamW(head.parameters(), lr=.001, weight_decay=.01)
    training_q = training[2]
    constant = F.normalize(torch.where(training_q[..., :1] < 0, -training_q, training_q).mean(0), dim=-1)
    constant_error = float(rotation_error(constant[None], validation[2]).mean())
    best, history = None, []
    for epoch in range(1, epochs + 1):
        head.train()
        for features, times, target in batches:
            optimizer.zero_grad(set_to_none=True)
            loss = track(head(features, times), target)
            if not bool(torch.isfinite(loss)):
                raise RuntimeError('Nonfinite 3D readout training loss')
            loss.backward()
            optimizer.step()
        result = dict(epoch=epoch, **validate(head, validation))
        history.append(result)
        print('VALIDATION', epoch, round(result['mean_deg'], 3), flush=True)
        if best is None or result['mean_deg'] < best['mean_deg']:
            best = result
            temporary = output.with_suffix('.tmp')
            torch.save(dict(format=FORMAT, extractor=signature, channels=channels, head=head.state_dict()), temporary)
            temporary.replace(output)
        elif epoch - best['epoch'] >= 12:
            break
    report = dict(best=best, constant_pose_mean_deg=constant_error, training_samples=len(training[0]),
                  validation_samples=len(validation[0]), splits=splits, history=history, extractor=signature)
    write_json(output.with_suffix('.json'), report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('samples', type=Path)
    parser.add_argument('split', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    train(args.samples, read_json(args.split), args.output)
