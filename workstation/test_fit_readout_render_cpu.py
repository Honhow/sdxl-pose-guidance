"""CPU acceptance checks on rendered poses and archived T4 target PNGs."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import torch

from fit_readout_render import (
    COLORS, LINKS, SEEDS, Renderer, case_inputs, compose_body, direction_errors,
    fit, limb_geometry, neutral_pose, npz, read_json, teacher_pose,
)
from geometry import mquat, project, qmat


def synthetic_fixture():
    rest = np.array([
        [0, 0, 0], [-.11, .03, 0], [.11, .03, 0], [0, -.10, 0],
        [-.13, .42, .02], [.13, .42, .02], [0, -.23, 0], [-.14, .80, .06],
        [.14, .80, .06], [0, -.36, 0], [-.14, .86, -.06], [.14, .86, -.06],
        [0, -.47, 0], [-.08, -.42, 0], [.08, -.42, 0], [0, -.60, 0],
        [-.20, -.42, 0], [.20, -.42, 0], [-.44, -.41, -.02], [.44, -.41, -.02],
        [-.67, -.36, -.08], [.67, -.36, -.08], [-.74, -.34, -.08], [.74, -.34, -.08],
    ])
    q = np.zeros((24, 4))
    q[:, 0] = 1.
    face_xyz = rest[15] + np.array([[0, -.023, -.09], [.027, -.046, -.075],
                                   [-.027, -.046, -.075], [.070, -.032, 0], [-.070, -.032, 0]])
    root = np.array([.06, -.06, 3.])
    focal = np.array([1270., 1270.])
    principal = np.array([511.5, 511.5])
    openpose = np.zeros((18, 2))
    openpose[[0, 14, 15, 16, 17]], _ = project(face_xyz, root, focal, principal)
    return dict(rest=rest, q24=q, qtarget=q[1:22], root=root,
                focal=focal, principal=principal, openposetarget=openpose)


def roll_fixture(fixed, turns):
    angle = turns * np.pi / 2
    c, s = round(np.cos(angle)), round(np.sin(angle))
    roll = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    fixed = fixed.copy()
    fixed['q24'] = fixed['q24'].copy()
    fixed['q24'][0] = mquat(roll @ qmat(fixed['q24'][0]))
    fixed['root'] = roll @ fixed['root']
    center = 511.5
    fixed['principal'] = (fixed['principal'] - center) @ roll[:2, :2].T + center
    fixed['openposetarget'] = (fixed['openposetarget'] - center) @ roll[:2, :2].T + center
    return fixed


def test_synthetic():
    bones = [(16, 18), (18, 20), (17, 19), (19, 21), (1, 4), (4, 7), (2, 5), (5, 8)]
    for turns in range(4):
        fixed = roll_fixture(synthetic_fixture(), turns)
        renderer = Renderer(fixed)
        neutral = neutral_pose(fixed)
        delta = torch.zeros(21, 3)
        delta[[15, 16, 17, 18, 0, 1, 3, 4]] = torch.tensor([
            [.04, -.16, .36], [-.04, .17, -.30], [.06, -.24, -.37], [-.04, .24, .38],
            [.19, 0, -.10], [-.16, 0, .12], [-.21, 0, -.05], [.19, 0, .03],
        ])
        with torch.no_grad():
            truth = compose_body(renderer.tensor(neutral), delta)
            xyz, head = renderer.forward_joints(truth)
            uv = renderer.project(xyz).numpy()
            rgb = renderer.pose_image(renderer.openpose(xyz, head))
            inverse, _ = renderer.depth_image(xyz)
        p = fit(renderer, neutral, rgb, iterations=45)
        pd = fit(renderer, neutral, rgb, inverse, use_depth=True, iterations=70)
        e2 = max(direction_errors(p['uv'], uv, bones)['per_bone_deg'])
        e3 = max(direction_errors(pd['xyz'], xyz.numpy(), bones)['per_bone_deg'])
        print(f'Synthetic camera roll {turns * 90:3d}°  P max 2D {e2:.3f}°  PD max 3D {e3:.3f}°', flush=True)
        assert e2 < 3 and e3 < 10, (turns, e2, e3)
        assert pd['depth_weight'] > 0
        np.testing.assert_allclose(pd['xyz'][0], fixed['root'], atol=1e-6)
        np.testing.assert_allclose(pd['q'][0], fixed['q24'][0], atol=1e-6)


def test_fixed_targets(batch, checks=None):
    if checks is not None:
        checks.mkdir(parents=True, exist_ok=False)
    for case in read_json(batch / 'cases.json')['cases']:
        for seed in SEEDS:
            seed_dir, dest, _ = case_inputs(batch, case, seed)
            fixed = npz(seed_dir / 'teacher_input.npz')
            target = read_json(seed_dir / 'target_input.json')
            renderer = Renderer(fixed)
            teacher = teacher_pose(fixed)
            path = dest / 'package/inputs' / f't4_target_seed{seed}.png'
            with Image.open(path) as image:
                png = np.asarray(image.convert('RGB'), dtype=np.float32).transpose(2, 0, 1) / 255
            with torch.no_grad():
                xyz, head = renderer.forward_joints(renderer.tensor(teacher))
                uv = renderer.openpose(xyz, head).numpy()
                render = renderer.pose_image(renderer.tensor(target['points_px'])).numpy()
                smpl_bones, _ = limb_geometry(target['masked_bones'])
                parents = sorted({parent for parent, _ in smpl_bones if 0 < parent < 22})
                delta = torch.zeros(21, 3)
                delta[[parent - 1 for parent in parents]] = torch.tensor([.12, -.08, .17])
                start = compose_body(renderer.tensor(teacher), delta)
                start_xyz, start_head = renderer.forward_joints(start)
                start_uv = renderer.openpose(start_xyz, start_head).numpy()
            np.testing.assert_allclose(uv, fixed['openposetarget'], atol=.01)
            cosine = float(np.vdot(render, png) / (np.linalg.norm(render) * np.linalg.norm(png)))
            fitted = fit(renderer, start.numpy(), renderer.tensor(png), iterations=45)
            bones = target['masked_bones']
            initial_error = max(direction_errors(start_uv, uv, bones)['per_bone_deg'])
            stitched = direction_errors(fitted['px'], target['points_px'], bones)['per_bone_deg']
            original = direction_errors(fitted['px'], uv, bones)['per_bone_deg']
            print(f'{case} seed {seed}: RGB cosine {cosine:.4f}, start {initial_error:.3f}°, max target {max(stitched):.3f}°, '
                  f'max teacher {max(original):.3f}°', flush=True)
            if checks is not None:
                rgb = renderer.pose_image(renderer.tensor(fitted['px'])).numpy()
                panes = [png, render, rgb]
                board = Image.new('RGB', (768, 278))
                for i, (pane, label) in enumerate(zip(panes, ('T4 target PNG', 'Same joints, soft render', 'P fit, soft render'))):
                    pixels = np.rint(255 * pane.transpose(1, 2, 0)).astype(np.uint8)
                    board.paste(Image.fromarray(pixels).resize((256, 256)), (i * 256, 22))
                    ImageDraw.Draw(board).text((i * 256 + 6, 4), label, fill='white')
                board.save(checks / f"{case.replace('/', '_')}_seed{seed}.png")
            assert cosine > .9, (case, seed, cosine)
            assert initial_error > 5, (case, seed, initial_error)
            assert max(stitched) < 5 and max(original) < 5, (case, seed, stitched, original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    parser.add_argument('--checks', type=Path, help='Optional output for raster comparisons')
    args = parser.parse_args()
    torch.set_num_threads(2)
    test_synthetic()
    test_fixed_targets(args.batch, args.checks)
    print('ALL PASSED')


if __name__ == '__main__':
    main()
