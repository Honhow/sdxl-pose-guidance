"""Export finished trajectories while workstation jobs continue running."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image


CASES = {
    'ann_477320_arm': 'baseball',
    'ann_422536_arm': 'womens-tennis',
    'ann_450790_leg': 'skateboard',
    'ann_494378_leg': 'mens-tennis',
    'ann_430225_lower_right_region': 'tennis',
    'ann_440827_head_right_region': 'surfing',
}


def read(path):
    return json.loads(path.read_text())


def jpeg(path, roi):
    with Image.open(path) as source:
        result = source.convert('RGB').crop(roi)
    result.thumbnail((360, 300), Image.Resampling.LANCZOS)
    out = BytesIO()
    result.save(out, 'JPEG', quality=88)
    return out.getvalue()


def export_case(bundle, case, runs):
    mask = case / 'package/inputs/mask.png'
    rgb = case / 'package/inputs/available_rgb.png'
    with Image.open(mask) as source:
        x0, y0, x1, y1 = source.convert('L').point(lambda value: 255 if value > 127 else 0).getbbox()
    roi = (max(0, x0-90), max(0, y0-90), min(1024, x1+90), min(1024, y1+90))
    for name, path in (('input.png', rgb), ('mask.png', mask), ('protocol.json', case/'protocol.json'),
                       ('shape.json', case/'fixed_visible_shape.json'), ('evaluation.json', case/'pose_complete.json')):
        if path.is_file():
            bundle.write(path, name)
    bundle.writestr('roi.json', json.dumps(roi))
    for tag in runs:
        run = case/'runs'/tag
        record = read(run/'complete.json')
        final = (run/'final_composited.png').read_bytes()
        if record['tag'] != tag or record['final_sha256'] != sha256(final).hexdigest():
            raise ValueError(f'Final image checksum failed for {case.name}/{tag}')
        bundle.writestr(f'{tag}/final.png', final)
        bundle.writestr(f'{tag}/complete.json', json.dumps(record))
        frames = case/'frames'/tag
        observations = case/'observations'/tag
        manifest = read(frames/'manifest.json')
        if [item['step'] for item in manifest] != list(range(1, 101)):
            raise ValueError(f'Incomplete frame manifest for {case.name}/{tag}')
        for step in range(1, 101):
            path = frames/f'composite_{step-1:03d}.png'
            data = path.read_bytes()
            if sha256(data).hexdigest() != manifest[step-1]['composite_sha256']:
                raise ValueError(f'Frame checksum failed for {case.name}/{tag} step {step}')
            bundle.writestr(f'{tag}/rgb-{step:03d}.jpg', jpeg(BytesIO(data), roi))
        for step in record['active_guidance_steps']:
            bundle.write(observations/f'step_{step-1:03d}.json', f'{tag}/step-{step:03d}.json')
            readout = frames/f'readout_{step-1:03d}.png'
            bundle.write(readout, f'{tag}/readout-{step:03d}.png')
        joints = observations/'hybrik_targets.npz'
        if joints.is_file():
            bundle.write(joints, f'{tag}/hybrik_targets.npz')


def main(snapshot):
    manifest = read(snapshot/'request.json')
    files = []
    for batch, entries in manifest.items():
        root = Path(entries['root']).resolve(strict=True)
        if root.parent != snapshot.parent or not root.name.startswith(batch.replace('-', '_')+'_'):
            raise ValueError('Unexpected experiment path')
        for name, tags in entries['cases'].items():
            if name not in CASES or any('/' in tag or '..' in tag for tag in tags):
                raise ValueError('Unexpected run in report snapshot')
            target = snapshot/f'{batch}-{CASES[name]}.zip'
            partial = target.with_suffix('.part')
            with ZipFile(partial, 'w', compression=ZIP_DEFLATED, compresslevel=2) as bundle:
                export_case(bundle, root/'outputs'/name, tags)
            partial.replace(target)
            with target.open('rb') as stream:
                digest = sha256()
                for block in iter(lambda: stream.read(1024*1024), b''):
                    digest.update(block)
            files.append(dict(name=target.name, batch=batch, case=name, tags=tags,
                              size=target.stat().st_size, sha256=digest.hexdigest()))
            print(f'PACKED {target.name}', flush=True)
    temporary = snapshot/'complete.tmp'
    temporary.write_text(json.dumps(files))
    temporary.replace(snapshot/'complete.json')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
