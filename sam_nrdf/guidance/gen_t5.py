"""T5 (hg -> O -> NRDF) on all 100 images; the seed comes from the folder name, the cases of this machine from cases.json. usage: dual.py rank | check"""
import sys
from pathlib import Path
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
import numpy as np
from PIL import Image
import os, re, socket
WS1 = socket.gethostname() == 'workstation1'
if WS1:     # 24 GB card: UNet is parked in RAM during the NRDF decode
    ARGV, sys.argv = sys.argv, sys.argv[:1]
    import gen_ws1
    sys.argv = ARGV
import generate as g
r, c = g.r, g.c
from body_depth import BoneBands
from model import fixed_rgb_target
TEACHERS = {(t['case'], t['teacher']): t for t in r.read_json(OUT/'teachers.json')}
NAMES = [f"{s['case']}@{k}" for s in r.read_json(OUT/'samples.json') for k in ('S', 'hg')]
SEED = int(re.search(r'_s(\d+)_', OUT.name)[1])
MINE = set(r.read_json(OUT/'cases.json')[socket.gethostname()])
g.SEEDS, g.LABELS = (SEED,), ('O', 'N2')
NOISE = {99: '68891272d728919ea1dc29400c29ea13b5e0c0227810f43a176e62301b492715', 101: '5c9f82172a5ff82c322ee487e69d98bac791cbae941bd3749d233afe46325cee'}.get(SEED)     # of the current O runs
fields = r.fields


def with_noise(path):
    """seed 99 is not in the noise file of the ws2 batch: noise.npz of this folder replaces it."""
    if Path(path).name == 'noise.npz' and SEED != 100:
        v = fields(OUT/'noise.npz')
        assert r.tensor_sha(v[SEED]) == NOISE
        return v
    return fields(path)


r.fields = with_noise
load_case, package = c.load_case, c.package


def load_teacher(name, models):
    """Everything teacher dependent comes from the new pose; input, hole and conditioning stay the same."""
    case, kind = name.split('@')
    row, source, mask, _, _, common, _, _ = load_case(case, models)
    folder = OUT/'teachers'/kind/case; meta = TEACHERS[case, kind]
    assert r.digest(folder/'P.npz') == meta['npz_sha256'] and r.digest(folder/'P.png') == meta['png_sha256']
    with np.load(folder/'P.npz') as z:
        pose = {k: z[k] for k in z.files}
    bands = BoneBands(mask, meta['bones'], pose['openpose18_px'], pose['joints3d_m'])
    weight, _, _ = c.regions('O', bands.bones, np.asarray(bands.missing).astype(bool), pose)
    assert np.array_equal(weight, np.load(OUT/'teachers'/f'{case}_{kind}_region.npy'))
    return row, source, mask, fixed_rgb_target(folder/'P.png'), bands, common, pose, folder/'P.npz'


c.load_case = load_teacher
c.package = lambda name, row: package(name.split('@')[0], row)
class Shared(list):
    """generate.main asks for CASES[rank::2]; hand out cases on demand so a slow GPU does not hold up the other."""
    def __getitem__(self, key):
        def take():
            (OUT/'claims').mkdir(exist_ok=True)
            for n in list(self):
                try:
                    (OUT/'claims'/n).mkdir()
                except FileExistsError:
                    continue
                yield n
        return take()

if __name__ == '__main__':
    if sys.argv[1] == 'check':
        for n in NAMES:
            case, kind = n.split('@'); m = TEACHERS[case, kind]; assert r.digest(OUT/'teachers'/kind/case/'P.npz') == m['npz_sha256']
            if not m['rotation_indices'] or not any(a in range(2, 14) and b in range(2, 14) for a, b in m['bones']): print('BAD', n, m['rotation_indices'], m['bones'])
        r.fields(Path('noise.npz')); left = [x for x in NAMES if x.split('@')[0] in MINE and not (OUT/'runs'/x/f'N2_seed{SEED}'/'complete.json').exists()]; print('seed', SEED, 'mine', len(MINE), 'left', len(left))
        # P loaded through the same class calls must equal the batch target
        case = NAMES[0].split('@')[0]; row = {q['id']: q for q in r.read_json('ready.json')}[case]
        _, mask = r.inputs(r.root, row); rgb, bands = r.target(r.root/'poses'/case, row, mask)
        with np.load(r.root/'poses'/case/'P.npz') as z:
            mine = BoneBands(mask, TEACHERS[case, 'P']['bones'], z['openpose18_px'], z['joints3d_m'])
        assert bool((fixed_rgb_target(r.root/'poses'/case/'P.png') == rgb).all()) and str(mine.bones) == str(bands.bones)
        print('CHECK OK', len(NAMES), 'teachers', len(NAMES), 'runs')
    else:
        import torch, traceback
        real, failed = g.run, []

        def safe(models, name, *rest):
            models[2][1].clear(); torch.cuda.empty_cache()   # 24 GB card: give the memory back before HybrIK starts
            g.LABELS = ('O', 'N2') if name.endswith('@S') else ('N2',)
            try:
                real(models, name, *rest)
            except Exception as e:          # one bad case must not stop the batch
                traceback.print_exc(); print('CASE_FAILED', name, repr(e), flush=True); failed.append(name)
                models[2][1].clear(); torch.cuda.empty_cache()
                if len(failed) >= 4:
                    raise
        g.run = safe
        g.CASES = Shared([x for x in NAMES if x.split('@')[0] in MINE])
        g.main(int(sys.argv[1]))
