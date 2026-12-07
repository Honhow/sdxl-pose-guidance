"""Package and verify exact training inputs and cross-host checkpoints."""

import argparse
import os
from pathlib import Path, PurePosixPath
import tarfile

from common import digest, read_json, verify_marker, write_json

CASES = ('ann_430225/lower_right_region', 'ann_477320/arm')
SPLITS = ('train', 'validation')
BASE_HEADS = ('S25aB', 'S25bB')
HEAD_FILES = ('best.pt', 'complete.json', 'config.json', 'official_head_hashes.json', 'metrics.json', 'memory.json')
PINNED_SKEL = 'readout_skel25d_20261204_012304_ws2'


def image_at(root, source):
    source = PurePosixPath(source)
    if not source.is_absolute() or '..' in source.parts:
        raise ValueError(f'Unexpected archived image path: {source}')
    return root / 'training_images' / Path(*source.parts[1:])


def write_bundle(root, name, files):
    archive = root / f'{name}.tar'
    receipt = root / f'{name}.sha256'
    if receipt.is_file():
        return
    hashes = {relative: digest(path) for relative, path in files.items()}
    marker = root / f'{name}_manifest.json'
    write_json(marker, dict(sha256=hashes))
    partial = archive.with_suffix('.partial.tar')
    with tarfile.open(partial, 'w') as bundle:
        bundle.add(marker, arcname=marker.name, recursive=False)
        for relative, path in files.items():
            bundle.add(path.resolve(), arcname=relative, recursive=False)
    partial.replace(archive)
    temporary = receipt.with_suffix('.partial')
    temporary.write_text(digest(archive) + '\n', encoding='ascii')
    temporary.replace(receipt)


def export_training(root):
    prior = root.parent / PINNED_SKEL
    provenance = read_json(root / 'input_sources.json')
    if read_json(prior / 'source.json') != read_json(root / 'source.json'):
        raise ValueError('Remote skel25d source differs from the downloaded archive')
    paths = {}
    for relative, expected in provenance['skel25d_sha256'].items():
        path = prior / relative
        if digest(path) != expected:
            raise ValueError(f'Archived skel25d training file changed: {relative}')
        paths[relative] = path
    manifest = read_json(root / 'source.json')
    source = Path(manifest['source_batch'])
    train_metadata = ('data.json', *(f'{split}.json' for split in SPLITS), f'cases/{CASES[0]}/reference.json')
    for relative in train_metadata:
        path = source / relative
        if digest(path) != manifest['sha256'][relative]:
            raise ValueError(f'Archived split changed: {relative}')
        paths['training_source/' + relative] = path
    for split in SPLITS:
        for row in read_json(source / f'{split}.json'):
            path = Path(row['source'])
            paths[image_at(root, row['source']).relative_to(root).as_posix()] = path
    official = Path(read_json(root / 'host.json')['paths']['spatial_head'])
    if digest(official) != provenance['official_sha256']:
        raise ValueError('Official checkpoint differs from T4o_off')
    paths['checkpoints/official_pose.pt'] = official
    write_bundle(root, 'training_inputs', paths)


def verify_training(root):
    manifest = read_json(root / 'training_inputs_manifest.json')
    verify_marker(root, manifest)
    provenance = read_json(root / 'input_sources.json')
    for name, expected in provenance['skel25d_sha256'].items():
        if manifest['sha256'].get(name) != expected:
            raise ValueError(f'Transferred training label differs: {name}')
    if manifest['sha256'].get('checkpoints/official_pose.pt') != provenance['official_sha256']:
        raise ValueError('Transferred official checkpoint differs')
    write_json(root / 'training_inputs_verified.json', dict(source=PINNED_SKEL, **manifest))


def verify_base(root):
    official = read_json(root / 'input_sources.json')['official_sha256']
    snapshot = read_json(root / 'base_snapshot.json')
    for head in BASE_HEADS:
        folder = root / head
        hashes = read_json(folder / 'official_head_hashes.json')
        complete = read_json(folder / 'complete.json')
        config = read_json(folder / 'config.json')
        if (hashes != dict(before=official, after=official, unchanged=True)
                or config['variant'] != head or config['training_snapshot'] != snapshot['revision']
                or config['training_unet_sha256'] != snapshot['unet_sha256']
                or digest(folder / 'best.pt') != complete['checkpoint_sha256'] or complete['updates'] != 10000):
            raise ValueError(f'Invalid base checkpoint receipt: {head}')


def export_base(root):
    verify_base(root)
    files = {f'{head}/{name}': root / head / name for head in BASE_HEADS for name in HEAD_FILES}
    files['base_snapshot.json'] = root / 'base_snapshot.json'
    write_bundle(root, 'base_heads', files)


def import_base(root):
    manifest = read_json(root / 'base_heads_manifest.json')
    verify_marker(root, manifest)
    verify_base(root)
    write_json(root / 'base_transfer_complete.json', manifest)


def resolve_base(root):
    from huggingface_hub import snapshot_download
    from readout_nocontext import BASE_MODEL

    receipt = root / 'base_snapshot.json'
    if receipt.is_file():
        if not Path(read_json(receipt)['path']).is_dir():
            raise ValueError('Previously recorded base snapshot is missing')
        return
    configured = os.environ.get('POSEGUIDANCE_BASE_SNAPSHOT')
    if configured:
        snapshot = Path(configured)
    else:
        # Fetch the FP16 base U-Net. The pinned Inpainting snapshot supplies the other components.
        snapshot = Path(snapshot_download(repo_id=BASE_MODEL, allow_patterns=[
            'unet/config.json', 'unet/diffusion_pytorch_model.fp16.safetensors']))
    weights = snapshot / 'unet/diffusion_pytorch_model.fp16.safetensors'
    if not weights.is_file():
        raise ValueError(f'FP16 base U-Net is missing from {snapshot}')
    write_json(receipt, dict(repo=BASE_MODEL, path=str(snapshot.resolve()), revision=snapshot.name,
                             unet_sha256=digest(weights)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    actions = dict(export_training=export_training, verify_training=verify_training,
                   export_base=export_base, import_base=import_base, resolve_base=resolve_base)
    parser.add_argument('action', choices=actions)
    args = parser.parse_args()
    actions[args.action](args.batch.resolve())
