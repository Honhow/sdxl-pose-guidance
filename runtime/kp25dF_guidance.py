"""Recipe identities and checkpoint selection for the kp25dF comparison."""

from pathlib import Path
import re

from common import digest, read_json
from official_depth_order import RECIPES as FULL_RECIPES
from seq_depth_1to1 import RECIPES as DEPTH_RECIPES


BASES = ('E1', 'F1', 'F1p', 'F2', 'F2p', 'K3', 'K3p')
RECIPES = {f'{base}kF_{teacher}': (base, teacher)
           for teacher in ('or', 'oc') for base in BASES}
ORACLE_ONLY_CONTROLS = set(DEPTH_RECIPES) - {'F1p', 'F2p'}


def shard_labels(teacher, shard):
    return tuple(f'{base}kF_{teacher}' for base in BASES[shard::2])


def control_for(label):
    base, teacher = RECIPES[label]
    if base in DEPTH_RECIPES:
        if teacher == 'or':
            return base
        if base in ORACLE_ONLY_CONTROLS:
            return None
    return f'{base}_{teacher}'


def protocol(label):
    base, teacher = RECIPES[label]
    if base in DEPTH_RECIPES:
        return dict(DEPTH_RECIPES[base].protocol(), teacher=teacher)
    return FULL_RECIPES[f'{base}_{teacher}'].protocol()


def weight_paths(root, depth_head='kp25dF'):
    host = read_json(root / 'host.json')
    return {'official': Path(host['paths']['spatial_head']), 'S25bF': root / 'S25bF/best.pt',
            depth_head: root / ('kp25dF/best.pt' if depth_head == 'kp25dF' else 'kp25d_v2_best.pt')}


def verify_weights(root, depth_head):
    expected = read_json(root / 'weight_sha256.json')
    manifest = read_json(root / 'kp25dF/complete.json')
    sha = manifest['checkpoint_sha256']
    if not re.fullmatch(r'bc66552d[0-9a-f]{51}c33d0', sha) or expected['kp25dF'] != sha:
        raise ValueError('kp25dF checkpoint SHA-256 differs from the training batch')
    paths = weight_paths(root, depth_head)
    hashes = {key: digest(path) for key, path in paths.items()}
    if any(sha != expected[key] for key, sha in hashes.items()):
        raise ValueError('Readout checkpoint differs from its archived SHA-256')
    return paths, hashes
