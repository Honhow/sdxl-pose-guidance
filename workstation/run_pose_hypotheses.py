"""Run the local DPoser-X completion and HuMR inference environments on masked cases."""

import argparse
import hashlib
import os
from pathlib import Path
import pickle
import sys

import numpy as np

from teacher_benchmark_common import (
    HYPOTHESIS_COUNTS, SIZE, digest, hypothesis_path, load_hypotheses, load_prepared_cases,
    load_images, output_dir, read_json, runtime_dir, write_json,
)
from common import freeze_parameters
from geometry import LANDMARKS, PARENTS, axis_angle, mquat

DEFAULT_HOME = Path('/mnt/seagate10tb/haohong/pose_hypotheses')
SMPLX_NEUTRAL = Path('~/HybrIK/model_files/smplx/SMPLX_NEUTRAL.npz').expanduser()
SMPL_NEUTRAL = Path('~/TokenHMR/data/body_models/smpl/SMPL_NEUTRAL.pkl').expanduser()
# SMPL indices 1..21 and SMPL-X body_pose rows 0..20 have identical order.
# The global pelvis goes in global_orient. SMPL's terminal hand joints 22/23
# are outside body_pose, and are preserved when retargeting back to SMPL24.
BODY24 = tuple(range(1, 22))
ROTATION_CHAINS = {
    ('left', 'arm'): (16, 18, 20), ('right', 'arm'): (17, 19, 21),
    ('left', 'leg'): (1, 4, 7, 10), ('right', 'leg'): (2, 5, 8, 11),
}
FACE_SMPLX = (55, 56, 57, 58, 59)  # nose, R eye, L eye, R ear, L ear


def smpl_to_smplx_body(smpl24):
    values = np.asarray(smpl24)
    if values.ndim < 2 or values.shape[-2] != 24:
        raise ValueError('Expected 24 SMPL local rotations')
    return values[..., list(BODY24), :].copy()


def smplx_to_smpl_body(body21, template):
    body21, template = np.asarray(body21), np.asarray(template)
    if body21.ndim < 2 or body21.shape[-2] != 21 or body21.shape[-1] != template.shape[-1]:
        raise ValueError('Expected 21 SMPL-X local body rotations')
    if template.shape != (24, body21.shape[-1]):
        raise ValueError('Expected one SMPL24 rotation template')
    result = np.broadcast_to(template, (*body21.shape[:-2], *template.shape)).copy()
    result[..., list(BODY24), :] = body21
    return result


def masked_body_rows(task, kind):
    if set(task) != {'limb', 'side'} or kind not in ('full', 'half'):
        raise ValueError('Expected a coordinate-free mask intervention label')
    chain = ROTATION_CHAINS[task['side'], task['limb']]
    # The first joint's position stays visible in full, but its rotation steers
    # the hidden segment. In half, its rotation stays fixed as well.
    selected = chain if kind == 'full' else chain[1:]
    return [BODY24.index(joint) for joint in selected]


def humr_bbox(image_size):
    if tuple(image_size) != (SIZE, SIZE):
        raise ValueError('HuMR expects the benchmark canvas dimensions')
    return [0, 0, SIZE, SIZE]


def select_asset(path):
    if not path.is_file():
        raise FileNotFoundError(f'Required local asset is missing: {path}')
    return path


def openpose_tensor(joints, face):
    """Select OpenPose18 from native body and facial joints in the same coordinates."""
    by_index = {op: joints[..., smpl, :] for smpl, op in LANDMARKS}
    by_index[1] = (joints[..., 16, :] + joints[..., 17, :]) / 2
    by_index.update(zip((0, 14, 15, 16, 17), face.unbind(dim=-2)))
    import torch
    return torch.stack([by_index[i] for i in range(18)], dim=-2)


def axis_to_quat(axes):
    angles = np.linalg.norm(axes, axis=-1, keepdims=True)
    return np.concatenate((np.cos(angles/2), .5*np.sinc(angles/(2*np.pi))*axes), axis=-1)


def pose_medoid(body_quats, rows):
    """DPoser provides unordered completions. Select a sample medoid over hidden rotations."""
    quats = np.asarray(body_quats, dtype=float)[:, rows]
    quats = quats / np.linalg.norm(quats, axis=-1, keepdims=True)
    dot = np.einsum('ajr,bjr->abj', quats, quats)
    distance = 2*np.arccos(np.clip(np.abs(dot), 0, 1))
    return int(distance.sum(axis=(1, 2)).argmin())


def refine_nrdf(q24, projector, anchors, prior):
    """Apply the T4 prior and visible-anchor line search in the candidate's camera."""
    import torch
    from nrdf_math import canonicalize_quat, nrdf_rdfgrad
    from plan import TEACHER_ETA, TEACHER_STEPS, VISIBLE_SCALE_PX, VISIBLE_SLACK_PX, VISIBLE_WEIGHT

    q24 = canonicalize_quat(torch.nn.functional.normalize(q24, dim=-1))
    body = q24[1:22].detach()
    known = [op for _, op in LANDMARKS if anchors[op] is not None]
    visible = q24.new_tensor([anchors[i] for i in known]).reshape(-1, 2)

    def full(quats):
        return torch.cat((q24[:1], quats, q24[22:]), dim=0)

    with torch.no_grad():
        slack = (projector(q24)[known]-visible).norm(dim=-1) + VISIBLE_SLACK_PX

    def objective(quats):
        raw = prior(quats[None]).mean()
        error = (projector(full(quats))[known]-visible).norm(dim=-1)
        visible_loss = (torch.relu(error-slack)/VISIBLE_SCALE_PX).square().sum()/max(len(known), 1)
        return raw + VISIBLE_WEIGHT*visible_loss, raw

    accepted = 0
    raw_start = float(prior(body[None]).mean())
    for _ in range(TEACHER_STEPS):
        with torch.enable_grad():
            candidate = body.detach().requires_grad_(True)
            loss, raw = objective(candidate)
            grad, = torch.autograd.grad(loss, candidate)
        if not torch.isfinite(grad).all():
            raise RuntimeError('Non-finite NRDF quaternion gradient')
        with torch.no_grad():
            for backtrack in range(12):
                step = nrdf_rdfgrad(grad[None], candidate[None], raw.detach().reshape(1, 1, 1),
                                    TEACHER_ETA/(2**backtrack))[0]
                after, distance = objective(step)
                if after < loss and distance <= raw+1e-8:
                    body = step
                    accepted += 1
                    break
            else:
                break
    with torch.no_grad():
        return projector(full(body)).cpu().numpy(), dict(accepted=accepted, prior_before=raw_start,
            prior_after=float(prior(body[None]).mean()), visible_anchor_count=len(known))


class DPoser:
    def __init__(self, repo):
        import torch
        from smplx import SMPLXLayer
        from configs.body.subvp.timefc import get_config
        from lib.algorithms.advanced.model import create_model
        from lib.algorithms.advanced.sde_lib import subVPSDE
        from lib.algorithms.completion import DPoserComp
        from lib.dataset.utils import Posenormalizer
        from lib.utils.generic import load_model

        config = get_config()
        ckpt = select_asset(repo/'pretrained_models/body/BaseMLP/last.ckpt')
        normalizer = repo/'data/body_data/body_normalizer'
        normfile = select_asset(normalizer/f'{config.data.rot_rep}_normalize{1 if config.data.min_max else 2}.pt')
        smplx = select_asset(SMPLX_NEUTRAL)
        self.body = SMPLXLayer(str(smplx), num_betas=10).cuda().eval().requires_grad_(False)
        if not np.array_equal(self.body.parents.detach().cpu().numpy()[1:22], PARENTS[1:22]):
            raise ValueError('SMPL-X asset does not have the shared SMPL body kinematic order')
        with torch.no_grad():
            self.neutral = self.body().joints[0, :22]
        dim = {'axis': 3, 'rot6d': 6}[config.data.rot_rep]
        model = create_model(config.model, len(BODY24), dim).cuda().eval().requires_grad_(False)
        load_model(model, config.model, str(ckpt), 'cuda:0', is_ema=True)
        sde = subVPSDE(beta_min=config.model.beta_min, beta_max=config.model.beta_max, N=config.model.num_scales)
        self.completion = DPoserComp(model, sde, config.training.continuous, improve_baseline=False)
        self.normalizer = Posenormalizer(str(normalizer), min_max=config.data.min_max,
                                        rot_rep=config.data.rot_rep, device='cuda:0')
        self.provenance = {path.name: digest(path) for path in (ckpt, normfile, smplx)}

    def infer(self, image, teacher, task, kind, *, body_rows=None):
        import torch
        from torch_geometry import qmat, project

        source = teacher['input_geometry']
        template = np.asarray(source['q24'], np.float32)
        rows = masked_body_rows(task, kind) if body_rows is None else list(body_rows)
        if not rows or len(set(rows)) != len(rows) or any(row not in range(len(BODY24)) for row in rows):
            raise ValueError('Invalid missing SMPL-X body rows')
        pose = axis_angle(smpl_to_smplx_body(template)).astype(np.float32)
        axes = torch.from_numpy(pose.reshape(1, -1)).cuda()
        normalized = self.normalizer.offline_normalize(axes, from_axis=True)
        observed = torch.ones_like(normalized, dtype=torch.bool)
        observed.reshape(1, len(BODY24), -1)[:, rows] = False
        observation = torch.where(observed, normalized, torch.randn_like(normalized))
        samples = []
        for _ in range(HYPOTHESIS_COUNTS['dposer']):
            sample = self.completion.optimize(observation, observed, lr=.1).detach()
            samples.append(self.normalizer.offline_denormalize(sample, to_axis=True).reshape(21, 3))
        body_quats = axis_to_quat(torch.stack(samples).cpu().numpy())
        full_quats = smplx_to_smpl_body(body_quats, template)
        mode = pose_medoid(body_quats, rows)

        rest, root, focal, principal = (axes.new_tensor(source[k]) for k in ('rest', 'root', 'focal', 'principal'))
        parents = PARENTS[1:22].tolist()
        scale = ((rest[1:22]-rest[parents]).norm(dim=-1) /
                 (self.neutral[1:22]-self.neutral[parents]).norm(dim=-1)).median()

        def projector(q24):
            rotations = qmat(q24[:22])[None]
            joints = self.body(global_orient=rotations[:, :1], body_pose=rotations[:, 1:],
                               betas=q24.new_zeros((1, 10))).joints[0]
            points = (joints-joints[:1])*scale
            pixels = project(points, root, focal, principal)
            return openpose_tensor(pixels, pixels[list(FACE_SMPLX)])

        quats = axes.new_tensor(full_quats)
        with torch.no_grad():
            points = torch.stack([projector(q) for q in quats]).cpu().numpy()
        metadata = dict(unobserved_smplx_body_rows=rows, unobserved_smpl_joint_indices=[BODY24[i] for i in rows],
                        camera='HybrIK masked input', mode='rotation medoid on the unobserved joints',
                        smplx_neutral_scale_to_hybrik=float(scale))
        return points, mode, quats[mode], projector, metadata


class HuMR:
    def __init__(self, repo):
        import torch
        from easy_vitpose.model import ViTPose
        from easy_vitpose.util import dyn_model_import
        from smplx import SMPL
        from train.core import config
        from train.core.constants import SMPL45_TO_COCO25
        from train.models.humr_model import Humr

        smpl, smplx = select_asset(SMPL_NEUTRAL), select_asset(SMPLX_NEUTRAL)
        config.SMPLX_MODEL_DIR = str(smplx)
        options = config.update_hparams(str(repo/'configs/default_config.yaml'))
        ckpt = select_asset(repo/'data/ckpt/humr_best.ckpt')
        vitpose = select_asset(repo/'data/ckpt/vitpose-h-multi-coco.pth')
        transfer = select_asset(repo/config.SMPLX2SMPL)
        mean_pose = select_asset(repo/config.SMPL_MEAN_PARAMS)
        backbone = options.MODEL.BACKBONE.split('-')[0]
        pretrained = select_asset(repo/config.PRETRAINED_CKPT_FOLDER[f'{backbone}-{options.TRAINING.PRETRAINED_CKPT}'])
        self.resolution = options.DATASET.IMG_RES
        self.model = Humr(options.MODEL.BACKBONE, self.resolution,
                          options.TRAINING.PRETRAINED_CKPT, options).cuda().eval().requires_grad_(False)
        weights = torch.load(str(ckpt), map_location='cpu')['state_dict']
        renamed = {name[6:] if name.startswith('model.') else name: value for name, value in weights.items()}
        missing, _ = self.model.load_state_dict(renamed, strict=False)
        if set(missing) & dict(self.model.named_parameters()).keys():
            raise ValueError(f'HuMR checkpoint did not load all learned parameters: {missing}')
        self.detector = ViTPose(dyn_model_import('coco', 'h')).cuda().eval().requires_grad_(False)
        weights = torch.load(str(vitpose), map_location='cpu')
        self.detector.load_state_dict(weights.get('state_dict', weights), strict=True)
        self.smpl = SMPL(str(smpl), create_transl=False).cuda().eval().requires_grad_(False)
        with transfer.open('rb') as stream:
            matrix = pickle.load(stream)['matrix']
        self.transfer = torch.as_tensor(matrix, device='cuda', dtype=torch.float32)
        self.face_indices = [SMPL45_TO_COCO25[i] for i in (0, 15, 16, 17, 18)]
        self.provenance = {p.name: digest(p) for p in (ckpt, vitpose, smpl, smplx, transfer, mean_pose, pretrained)}

    def project(self, vertices, cam, intrinsic):
        from train.utils.geometry import perspective_projection

        mesh = self.transfer @ vertices
        joints = self.smpl.J_regressor @ mesh
        joints = self.smpl.vertex_joint_selector(mesh, joints)
        xy = perspective_projection(joints, cam_intrinsics=intrinsic, translation=cam)
        return openpose_tensor(xy, xy[:, self.face_indices])

    def infer(self, image, teacher, task, kind):
        import torch
        from easy_vitpose.top_down_eval import keypoints_from_heatmaps
        from train.dataset.demo_dataset import DetectDataset
        from train.dataset.dataset import j2d_processing
        from torch_geometry import qmat

        bbox = humr_bbox(image.size)
        boxes = np.array([[*bbox, 1.]], dtype=np.float32)
        dataset = DetectDataset(np.asarray(image).copy(), boxes, crop_size=self.resolution, dilate=1.)
        batch = {key: value[None].cuda() for key, value in dataset[0].items()}
        center = batch['center'].cpu().numpy()
        scale = batch['scale'].cpu().numpy()
        scale_xy = scale[:, None]*np.array([[150., 200.]], dtype=np.float32)
        n = HYPOTHESIS_COUNTS['humr']
        with torch.no_grad():
            heatmaps = self.detector(batch['img2']).cpu().numpy()
            points, confidences = keypoints_from_heatmaps(
                heatmaps=heatmaps, center=center, scale=scale_xy, unbiased=True, use_udp=True)
            conditioned = j2d_processing(np.concatenate((points, confidences), axis=-1)[0],
                                          center[0], scale[0], self.resolution)
            batch['cond_keypoints'] = batch['img'].new_tensor(conditioned)[None]
            height, width = batch['orig_shape'][0]
            pred = self.model(batch, n, bbox_scale=batch['scale'], bbox_center=batch['center'],
                              img_w=width[None], img_h=height[None], fl=None)
            intrinsic = pred['cam_intrinsics']
            cam = pred['pred_cam_t'][0]
            vertices = pred['vertices'][0]
            poses = self.project(vertices, cam, intrinsic.expand(n, -1, -1)).cpu().numpy()
            params = pred['pred_smpl_params']
            roots = params['global_orient'][0, 0].reshape(1, 3, 3)
            body = params['body_pose'][0, 0].reshape(21, 3, 3)
            q22 = mquat(torch.cat((roots, body)).cpu().numpy())
            q24 = batch['img'].new_tensor(np.concatenate((q22, [[1, 0, 0, 0]]*2), axis=0))
            shape = params['betas'][0, :1]

        def projector(q):
            rot = qmat(q[:22])[None]
            mesh = self.model.smpl.smplx(betas=shape, global_orient=rot[:, :1].contiguous(),
                                         body_pose=rot[:, 1:].contiguous(), pose2rot=False).vertices
            return self.project(mesh, cam[:1], intrinsic)[0]

        with torch.no_grad():
            np.testing.assert_allclose(projector(q24).cpu().numpy(), poses[0], rtol=1e-5, atol=.05)
        return poses, 0, q24, projector, dict(bbox_xyxy=bbox, bbox_source='whole masked canvas',
                                              mode='HuMR zero-latent sample at index 0', camera='HuMR full image')


def open_hypothesis_model(base, method):
    repo = (base / ('DPoser-X' if method == 'dposer' else 'humr')).resolve(strict=True)
    os.chdir(repo)
    sys.path.insert(0, str(repo))
    return (DPoser if method == 'dposer' else HuMR)(repo)


def inference_seed(method, case_id):
    return int.from_bytes(hashlib.sha256(f'{method}:{case_id}:20261125'.encode()).digest()[:4], 'little')


def configure_inference_environment(base):
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      XDG_CACHE_HOME=str(base/'cache'), TORCH_HOME=str(base/'cache'/'torch'),
                      HF_HOME=str(base/'cache'/'hf'), MPLCONFIGDIR=str(base/'cache'/'matplotlib'))


def run(root, base, method, only_case, *, output_root=None):
    if output_root is None:
        output_root = root
    else:
        output_root = output_root.resolve()
        if not only_case or output_root == root or root in output_root.parents:
            raise ValueError('--output-dir requires one --case and a directory outside the batch')
    import torch
    from run_teacher_benchmark import host_setup, input_expected
    from teacher_benchmark_common import load_teacher

    host = host_setup(root)
    protocol = read_json(root/'protocol.json')['identity']
    count = HYPOTHESIS_COUNTS[method]
    tasks = read_json(runtime_dir(root)/'mask_tasks.json') if method == 'dposer' else {}
    cases = load_prepared_cases(root)
    if only_case:
        cases = [case for case in cases if case['id'] == only_case]
        if not cases:
            raise ValueError(f'Unknown benchmark case: {only_case}')
    checkpoint = select_asset(Path(host['paths']['nrdf_checkpoint']))
    expected_hash = read_json(root/'teacher_assets.json')['nrdf_sha256']
    if digest(checkpoint) != expected_hash:
        raise ValueError('NRDF checkpoint differs from the benchmark teacher')
    model, nrdf = None, None
    for case in cases:
        case_id = case['id']
        input_path = output_dir(root, case_id)/'input_teacher.json'
        teacher = load_teacher(input_path, input_expected(case, protocol))
        if teacher is None:
            raise FileNotFoundError(input_path)
        output = hypothesis_path(output_root, case_id, method)
        expected = dict(case=case, method=method, input_teacher_sha256=digest(input_path))
        if load_hypotheses(output, expected, count) is not None:
            continue
        image, _ = load_images(root, case)
        if model is None:
            model = open_hypothesis_model(base, method)
            nrdf = freeze_parameters(torch.jit.load(str(checkpoint), map_location='cuda:0'))
        seed = inference_seed(method, case_id)
        torch.manual_seed(seed)
        points, mode, q24, projector, info = model.infer(
            image, teacher, tasks.get(case_id), case_id.rsplit('_', 1)[1])
        refined, nrdf_info = refine_nrdf(q24, projector, teacher['anchors_px'], nrdf)
        if points.shape != (count, 18, 2) or refined.shape != (18, 2):
            raise ValueError(f'Wrong projected hypothesis shape for {method}: {case_id}')
        write_json(output, dict(expected, hypotheses_px=points.tolist(), mode_index=mode,
                                nrdf_mode_px=refined.tolist(), seed=seed, nrdf=nrdf_info,
                                nrdf_sha256=expected_hash, asset_sha256=model.provenance,
                                torch_version=str(torch.__version__), **info))
        load_hypotheses(output, expected, count)
        print('HYPOTHESES', method, case_id, count, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--method', choices=HYPOTHESIS_COUNTS, required=True)
    parser.add_argument('--hypotheses-home', type=Path, default=DEFAULT_HOME)
    parser.add_argument('--case')
    parser.add_argument('--output-dir', type=Path, help='Write a single-case smoke run outside the batch')
    args = parser.parse_args()
    base = args.hypotheses_home.resolve()
    configure_inference_environment(base)
    run(args.root.resolve(), base, args.method, args.case, output_root=args.output_dir)


if __name__ == '__main__':
    main()
