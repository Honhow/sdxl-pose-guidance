"""Run T4 teachers and the native B0 pipeline on sanitized benchmark inputs."""

import argparse
from contextlib import ExitStack, contextmanager
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from uuid import uuid4

from teacher_benchmark_common import (
    CASE_COUNT, GEOMETRY_VERSION, HERE, HYPOTHESIS_COUNTS, OCCLUSION, PROJECT, RUNTIME,
    PROTOCOL, SEEDS, SIZE, digest, hypothesis_failure_path, hypothesis_path, input_dir, load_cases, load_final, load_images,
    load_prepared_cases, load_teacher, output_dir, prepared_path, read_json, run_dir, save_png, write_json,
)

MODEL_MANIFEST = PROJECT / 'model_manifest.json'
RETRY = 75
# Transport, scheduling and cohort selection revisions retain the existing per-case protocol.
LIFECYCLE_FILES = {'run_teacher_benchmark.py', 'hybrik_service.py', 'teacher_benchmark_common.py',
                   'analyze_teacher_benchmark.py', 'run_pose_hypotheses.py'}


def identity(root):
    names = ('run_teacher_benchmark.py', 'teacher_benchmark_common.py',
             'analyze_teacher_benchmark.py', 'run_pose_hypotheses.py')
    files = [HERE / name for name in names] + sorted(RUNTIME.glob('*.py')) + [MODEL_MANIFEST]
    files.extend(root / name for name in ('host.json', 'text_conditions.npz',
                                         'noise_fields.npz', 'teacher_assets.json'))
    return {path.name: digest(path) for path in files}


def batch_identity(root, cases, revision):
    path = root/'protocol.json'
    fields = dict(PROTOCOL, seeds=list(SEEDS), cases=len(cases),
                  geometry_version=GEOMETRY_VERSION, occlusion=OCCLUSION,
                  prompt='archived frozen empty text', baseline='native SDXL with sequential CFG',
                  teacher='T4 step-zero anchors and NRDF; projected and stitched OpenPose18 saved')
    if not path.is_file():
        write_json(path, dict(fields, identity=revision))
        return revision
    saved = read_json(path)
    previous = saved.pop('identity')
    if (fields != saved or previous.keys() != revision.keys()
            or any(revision[name] != previous[name] for name in previous.keys() - LIFECYCLE_FILES)):
        raise ValueError('Batch protocol changed; use a new batch')
    # Keep the exact identity already embedded in all completed output records.
    return previous


def host_setup(root):
    from select_gpu import load_host_config

    host = load_host_config(root, read_json(MODEL_MANIFEST)['model']['revision'])
    os.environ.update(host['environment'])
    os.environ.update(POSEGUIDANCE_HOST_CONFIG=str(root/'host.json'), HF_HUB_OFFLINE='1',
                      TRANSFORMERS_OFFLINE='1', PYTHONDONTWRITEBYTECODE='1')
    return host


def python_command(*args):
    return [sys.executable, '-u', '-B', str(Path(__file__).resolve()), *map(str, args)]


def input_expected(case, protocol):
    return dict(case=case, image_sha256=case['rgb_sha256'], identity=protocol,
                source='input', seed=None)


def teacher_path(root, case_id):
    return output_dir(root, case_id) / 'input_teacher.json'


def final_expected(root, case, seed, protocol, final):
    return dict(case=case, image_sha256=digest(final), identity=protocol, seed=seed, source='b0_final',
                input_teacher_sha256=digest(teacher_path(root, case['id'])))


def crop_record(root, case):
    return checked_crop(output_dir(root, case['id']) / 'crop.json', case)


def checked_crop(path, case):
    from teacher_benchmark_common import checked_record

    row = checked_record(path, dict(case=case))
    if row is not None:
        x0, y0, x1, y1 = row['bbox']
        if not (0 <= x0 < x1 <= SIZE and 0 <= y0 < y1 <= SIZE):
            raise ValueError(f'Invalid masked-input crop: {path}')
    return row


def prepare_crops(root, cases):
    """Reuse the project's OpenPose crop calculation on black-masked RGB."""
    import numpy as np
    import torch
    from controlnet_aux import OpenposeDetector
    from visible_pose import visible_geometry

    pending = [case for case in cases if crop_record(root, case) is None]
    if not pending:
        return
    torch.set_num_threads(8)
    detector = OpenposeDetector.from_pretrained('lllyasviel/ControlNet').to('cpu')
    with torch.no_grad():
        for case in pending:
            image, mask = load_images(root, case)
            poses = detector.detect_poses(np.array(image), include_hand=False, include_face=False)
            visible, bbox = visible_geometry(poses, np.asarray(mask) == 255)
            path = output_dir(root, case['id']) / 'crop.json'
            write_json(path, dict(case=case, bbox=bbox, source='OpenPose on black-masked RGB',
                                  visible_joints=sum(point is not None for point in visible)))
            print('CROP', case['id'], bbox, flush=True)


def build_service(root, service_root, host, reuse):
    assets = read_json(root / 'teacher_assets.json')
    if set(assets) != {'nrdf_sha256', 'hybrik_asset_sha256'}:
        raise ValueError('Expected only pinned model hashes in teacher_assets.json')
    package = service_root / 'package'
    shutil.copytree(RUNTIME, package, ignore=shutil.ignore_patterns('__pycache__'))
    (package / 'inputs').mkdir()
    write_json(package / 'reference.json', assets)
    repo = Path(host['paths']['hybrik_repo'])
    envs = Path(host['paths']['conda_envs'])
    selected = dict(repo=str(repo), python=str(envs/'hybrik/bin/python'),
                    config=str(repo/'configs/256x192_adam_lr1e-3-hrw48_cam_2x_w_pw3d_3dhp.yaml'),
                    checkpoint=str(repo/'pretrained_models/hybrik_hrnet.pth'),
                    nrdf_checkpoint=host['paths']['nrdf_checkpoint'], benchmark_case_reload=reuse)
    write_json(service_root / 'discovery.json', dict(selected=selected))
    return package, selected


@contextmanager
def service(service_root, package, assets, gpu):
    import service_client

    # Bind the existing transport to this worker's private service package.
    previous = service_client.PACKAGE
    service_client.PACKAGE = package
    try:
        client = service_client.Client(service_root, assets, gpu)
        try:
            yield client
        finally:
            client.close()
    finally:
        service_client.PACKAGE = previous


@contextmanager
def teacher_session(root, host, gpu, *, reuse=True):
    scratch = root/'worker_scratch'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f'gpu{gpu}_', dir=scratch) as temporary, ExitStack() as stack:
        service_root = Path(temporary)
        package, assets = build_service(root, service_root, host, reuse)
        client, active = None, None

        @contextmanager
        def activate(case, bbox, points):
            nonlocal client, active
            inputs = package/'inputs'
            if case['id'] != active:
                source = input_dir(root, case['id'])
                for name in ('available_rgb.png', 'mask.png'):
                    shutil.copyfile(source/name, inputs/name)
                active = case['id']
            write_json(inputs/'visible_pose.json', dict(bbox=bbox, points=points))
            if not reuse:
                with service(service_root, package, assets, gpu) as fresh:
                    yield fresh, False
            elif client is None:
                client = stack.enter_context(service(service_root, package, assets, gpu))
                yield client, False
            else:
                yield client, True

        yield activate


def pose_call(client, image, nrdf, reload_case):
    import numpy as np

    pixels = np.asarray(image, dtype=np.float32).transpose(2, 0, 1) / 255
    arrays, details, _ = client.call('target', pixels, nrdf=nrdf, include_t4_points=True, render_target=False,
                                     reload_benchmark_case=reload_case)
    if details.pop('benchmark_case_reloaded', False) != reload_case:
        raise RuntimeError('HybrIK did not acknowledge the benchmark case reload')
    if details['source_skeleton_used'] or details['teacher_requested'] != nrdf:
        raise ValueError('Unexpected ground-truth or NRDF mode in HybrIK response')
    return arrays, details


def save_teacher(path, expected, arrays, details, anchors, bbox, crop_fallback):
    import numpy as np
    from t4_geometry import stitch

    for field in ('openpose0', 'openposetarget'):
        if arrays[field].shape != (18, 2) or not np.isfinite(arrays[field]).all():
            raise ValueError(f'Invalid HybrIK service output: {field}')
    assembly_error = None
    try:
        stitched, assembly = stitch(anchors, arrays['openposetarget'])
    except ValueError as error:
        stitched = assembly = None
        assembly_error = str(error)
    geometry = {key: arrays[key].tolist() for key in ('q24', 'rest', 'root', 'focal', 'principal', 'beta')
                } if expected['source'] == 'input' else None
    details = {key: value for key, value in details.items() if key not in ('history', 'ipc_folder')}
    write_json(path, dict(expected, hybrik_px=arrays['openpose0'].tolist(),
                          nrdf_px=arrays['openposetarget'].tolist(), t4_px=stitched,
                          anchors_px=anchors, bbox=bbox, crop_fallback=crop_fallback,
                          assembly=assembly, assembly_error=assembly_error, teacher=details,
                          input_geometry=geometry))
    load_teacher(path, expected)


def teacher_jobs(root, case, stage, protocol, *, force=False):
    case_id = case['id']
    input_path = teacher_path(root, case_id)
    expected = input_expected(case, protocol)
    input_teacher = load_teacher(input_path, expected)
    if stage == 'input':
        return [(None, input_path, expected)] if force or input_teacher is None else []

    if input_teacher is None:
        raise FileNotFoundError(input_path)
    jobs = []
    for seed in SEEDS:
        final = load_final(root, case, seed, protocol)
        if final is None:
            raise FileNotFoundError(f'B0 final missing: {case_id} seed {seed}')
        path = run_dir(root, case_id, seed) / 'b0_final_teacher.json'
        expected = final_expected(root, case, seed, protocol, final)
        if load_teacher(path, expected) is None or force:
            jobs.append((final, path, expected))
    return jobs


def teach_case(root, case, stage, jobs, activate, destination):
    import numpy as np
    from PIL import Image
    from t4_geometry import normalized, visible_points

    case_id = case['id']
    image, mask = load_images(root, case)
    if stage == 'input':
        crop = crop_record(root, case)
        bbox = crop['bbox']
        fallback = crop['visible_joints'] < 2
        with activate(case, bbox, [None]*18) as (client, reload_case):
            arrays, _ = pose_call(client, image, nrdf=False, reload_case=reload_case)
        anchors = visible_points(arrays['openpose0'], np.asarray(mask) == 255, dilation=8)
    else:
        record = read_json(teacher_path(root, case_id))
        anchors, bbox, fallback = record['anchors_px'], record['bbox'], record['crop_fallback']

    with activate(case, bbox, normalized(anchors)) as (client, reload_case):
        for index, (final, path, expected) in enumerate(jobs):
            if final is None:
                photo = image
            else:
                with Image.open(final) as source:
                    photo = source.convert('RGB')
            arrays, details = pose_call(client, photo, nrdf=True, reload_case=reload_case and index == 0)
            save_teacher(destination/path.relative_to(root), expected, arrays, details, anchors, bbox, fallback)
            print('INPUT TEACHER' if stage == 'input' else 'B0 FINAL TEACHER', case_id, expected['seed'], flush=True)


def verify_teachers(root, cases, stage, gpu, host, protocol):
    jobs = {case['id']: teacher_jobs(root, case, stage, protocol, force=True) for case in cases}
    # Never replace archived or production teachers when checking fresh-vs-persistent parity.
    with tempfile.TemporaryDirectory(prefix='teacher_parity_', dir=root) as temporary:
        fresh, reused = Path(temporary)/'fresh', Path(temporary)/'reused'
        for destination, reuse in ((fresh, False), (reused, True)):
            with teacher_session(root, host, gpu, reuse=reuse) as activate:
                for case in cases:
                    teach_case(root, case, stage, jobs[case['id']], activate, destination)
        for group in jobs.values():
            for _, path, _ in group:
                relative = path.relative_to(root)
                reference, current = digest(fresh/relative), digest(reused/relative)
                if reference != current:
                    raise ValueError(f'Teacher JSON differs for {relative}: fresh {reference}, persistent {current}')
                print('TEACHER BYTE PARITY', relative, current, flush=True)


class NativeB0:
    def __init__(self, root, host):
        import numpy as np
        import torch
        from diffusers import AutoPipelineForInpainting, EulerDiscreteScheduler
        from low_memory import cuda_sampling_class
        from select_gpu import allocation_plan
        from sequential_cfg import install

        free, total = torch.cuda.mem_get_info(0)
        budget = allocation_plan(free, total, shared=False)
        torch.cuda.set_per_process_memory_fraction(budget['fraction'], 0)
        for backend in (torch.backends, torch.backends.cuda.matmul, torch.backends.cudnn,
                        torch.backends.cudnn.conv):
            backend.fp32_precision = 'ieee'
        manifest = read_json(MODEL_MANIFEST)
        model = Path(host['paths']['sdxl_snapshot'])
        for relative, record in manifest['model']['files'].items():
            if digest(model / relative) != record['sha256']:
                raise ValueError(f'SDXL weights changed: {relative}')
        pipe = AutoPipelineForInpainting.from_pretrained(
            str(model), torch_dtype=torch.float16, variant='fp16', use_safetensors=True,
            local_files_only=True, add_watermarker=False)
        for module, device in ((pipe.unet, 'cuda'), (pipe.vae, 'cuda'),
                               (pipe.text_encoder, 'cpu'), (pipe.text_encoder_2, 'cpu')):
            module.to(device, dtype=torch.float32).eval().requires_grad_(False)
        pipe.__class__ = cuda_sampling_class(type(pipe))
        pipe.set_progress_bar_config(disable=True)
        install(pipe)
        self.pipe = pipe
        self.scheduler_config = manifest['scheduler']
        self.scheduler_class = EulerDiscreteScheduler
        with np.load(root/'text_conditions.npz', allow_pickle=False) as data:
            shapes = dict(context=(2, 77, 2048), text_embeds=(2, 1280), time_ids=(2, 6))
            if set(data.files) != set(shapes):
                raise ValueError('Expected only the three archived text-conditioning tensors')
            for name, shape in shapes.items():
                if data[name].shape != shape or not np.isfinite(data[name]).all():
                    raise ValueError(f'Invalid text tensor {name}')
            if not np.array_equal(data['time_ids'], [[SIZE, SIZE, 0, 0, SIZE, SIZE]]*2):
                raise ValueError('Archived time IDs differ from the native 1024 canvas settings')
            self.context = torch.from_numpy(data['context'].copy()).cuda().float()
            self.text_embeds = torch.from_numpy(data['text_embeds'].copy()).cuda().float()
        self.noise = {}
        self.noise_records = {}
        with np.load(root/'noise_fields.npz', allow_pickle=False) as data:
            if set(data.files) != set(map(str, SEEDS)):
                raise ValueError('Expected the archived B0 seed noise fields')
            for seed in SEEDS:
                field = data[str(seed)]
                if field.shape != (1, 4, 128, 128) or not np.isfinite(field).all():
                    raise ValueError(f'Invalid archived noise tensor for {seed}')
                raw = torch.from_numpy(field.copy()).cuda().float()
                rounded = raw.half().float()
                self.noise[seed] = rounded
                self.noise_records[str(seed)] = dict(source='archived CUDA FP32 field', fp32_sha256=tensor_digest(raw),
                                                     fp16_rounded_fp32_sha256=tensor_digest(rounded))

    def generate(self, image, mask, seeds):
        import torch
        from PIL import Image
        from native_runtime import render

        pipe = self.pipe
        with torch.no_grad(), torch.autocast('cuda', enabled=False):
            # Match run_case.py's B0 VAE preparation independently of the denoising seed.
            preparation = torch.Generator(device='cuda').manual_seed(100)
            torch.randn((1, 4, 128, 128), device='cuda', dtype=torch.float32, generator=preparation)
            rgb = pipe.image_processor.preprocess(image, height=SIZE, width=SIZE).cuda().float()
            binary = pipe.mask_processor.preprocess(mask, height=SIZE, width=SIZE).cuda().float()
            _, masked_latents = pipe.prepare_mask_latents(binary, rgb*(binary < .5), 1, SIZE, SIZE,
                                                          torch.float32, 'cuda', preparation, True)
            for seed in seeds:
                pipe.scheduler = self.scheduler_class.from_config(self.scheduler_config)
                # The native loop supplies its own epsilon and advances the unmodified latent.
                latents = pipe(prompt=None, image=image, mask_image=mask, height=SIZE, width=SIZE,
                               strength=PROTOCOL['strength'], num_inference_steps=PROTOCOL['steps'],
                               guidance_scale=PROTOCOL['cfg'], latents=self.noise[seed].clone(),
                               masked_image_latents=masked_latents[:1].clone(),
                               generator=torch.Generator(device='cuda').manual_seed(100),
                               prompt_embeds=self.context[1:2], negative_prompt_embeds=self.context[:1],
                               pooled_prompt_embeds=self.text_embeds[1:2],
                               negative_pooled_prompt_embeds=self.text_embeds[:1],
                               output_type='latent').images
                raw, _ = render(pipe, latents)
                yield seed, Image.composite(raw, image, mask)


@contextmanager
def held_lock(path):
    import fcntl

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True


def tensor_digest(value):
    import hashlib
    return hashlib.sha256(value.detach().cpu().contiguous().numpy().tobytes()).hexdigest()


def record_noise(root, records, gpu):
    path = root/'seed_noise.json'
    # Workers may race to establish the same immutable hashes.
    while True:
        with held_lock(root/'locks'/'seed_noise.lock') as owns_lock:
            if owns_lock:
                if path.is_file() and read_json(path)['fields'] != records:
                    raise ValueError(f'GPU {gpu} noise differs from the established batch noise')
                if not path.is_file():
                    write_json(path, dict(first_gpu=gpu, fields=records))
                return
        time.sleep(.1)


def gpu_settings(root):
    path = root / 'gpu_mode.json'
    config = read_json(path) if path.is_file() else {}
    allowed = config.get('gpus', [0, 1])
    mode = config.get('mode', 'auto')
    if (not allowed or len(set(allowed)) != len(allowed)
            or any(type(gpu) is not int or gpu < 0 for gpu in allowed)
            or mode not in ('auto', 'single', 'dual')):
        raise ValueError('Invalid benchmark gpu_mode.json')
    return allowed, 1 if mode == 'single' else len(allowed)


def eligible_gpus(root, minimum):
    allowed, _ = gpu_settings(root)
    rows = subprocess.check_output(
        ['nvidia-smi', '--query-gpu=index,memory.free', '--format=csv,noheader,nounits'], text=True)
    free = [tuple(map(int, row.split(','))) for row in rows.splitlines() if row.strip()]
    return [gpu for gpu, mib in sorted(free, key=lambda row: -row[1]) if gpu in allowed and mib >= minimum*1024]


def generation_worker(root, cases, gpu, host, protocol):
    from resource_guard import check

    model = None
    with held_lock(root / 'locks' / f'gpu{gpu}.lock') as owns_gpu:
        if not owns_gpu:
            return RETRY
        for case in cases:
            if gpu not in gpu_settings(root)[0]:
                return 0
            case_id = case['id']
            with held_lock(root / 'locks' / f'{case_id}.lock') as owns_case:
                if not owns_case:
                    continue
                seeds = [seed for seed in SEEDS if load_final(root, case, seed, protocol) is None]
                if not seeds:
                    continue
                image, mask = load_images(root, case)
                if model is None:
                    model = NativeB0(root, host)
                    record_noise(root, model.noise_records, gpu)
                check()
                print('B0 START', case_id, seeds, 'GPU', gpu, flush=True)
                for seed, final in model.generate(image, mask, seeds):
                    folder = run_dir(root, case_id, seed)
                    attempt = root/'generation_attempts'/f'{case_id}_{seed}_{uuid4().hex}'
                    path = attempt / 'final_composited.png'
                    save_png(path, final)
                    write_json(attempt / 'complete.json', dict(PROTOCOL, case=case, seed=seed,
                               identity=protocol, final_sha256=digest(path), gpu=gpu,
                               noise=model.noise_records[str(seed)]))
                    folder.parent.mkdir(parents=True, exist_ok=True)
                    attempt.rename(folder)
                    print('B0 COMPLETE', case_id, seed, flush=True)
    return 0


def status(root):
    launch = read_json(root/'launch.json') if (root/'launch.json').is_file() else {}
    cases = load_cases(root) if prepared_path(root).is_file() else []
    pid = launch.get('pid')
    cmdline = Path(f'/proc/{pid}/cmdline')
    try:
        alive = b'launch_teacher_benchmark.sh' in cmdline.read_bytes()
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        alive = False
    attempt = root/'launch_attempts'/launch.get('attempt', 'missing')
    failure = None
    if (attempt/'failed').is_file():
        failure = {'log': str(attempt/'run.log'), 'tail': (attempt/'run.log').read_text(
            encoding='utf-8', errors='replace').splitlines()[-10:]}
    phase_file = attempt/'phase'
    phase = phase_file.read_text().strip() if phase_file.is_file() else ('prepared' if cases else 'queued')
    by_case = []
    for case in cases:
        name = case['id']
        runs = [run_dir(root, name, seed) for seed in SEEDS]
        by_case.append(dict(case=name, input_teacher=teacher_path(root, name).is_file(),
                            generated=sum((run/'complete.json').is_file() for run in runs),
                            evaluated=all((run/'b0_final_teacher.json').is_file() for run in runs),
                            final_teachers=sum((run/'b0_final_teacher.json').is_file() for run in runs)))
    state = ('complete' if (root/'complete.json').is_file() else 'failed' if failure else
             'queued' if not launch else 'running' if alive else 'stopped')
    print('BATCH_STATUS ' + json.dumps(dict(
        checked_epoch=time.time(), state=state, pid=pid, phase=phase,
        total=CASE_COUNT*len(SEEDS),
        generated=sum(row['generated'] for row in by_case),
        input_teachers=sum(row['input_teacher'] for row in by_case),
        final_teachers=sum(row['final_teachers'] for row in by_case),
        hypotheses={method: sum(hypothesis_path(root, case['id'], method).is_file() for case in cases)
                    for method in HYPOTHESIS_COUNTS}, cases=by_case, failure=failure)), flush=True)


def run_teachers(root, cases, stage, host, protocol):
    pending = [path for case in cases for _, path, _ in teacher_jobs(root, case, stage, protocol)]
    if not pending:
        return

    def progress():
        return sum(path.is_file() for path in pending)

    run_gpu_workers(root, stage, host['memory_gib']['hybrik_start'], len(pending), progress, 'HYBRIK')


def teacher_worker(root, cases, stage, gpu, host, protocol):
    with held_lock(root/'locks'/f'gpu{gpu}.lock') as owns_gpu:
        if not owns_gpu:
            return RETRY
        with teacher_session(root, host, gpu) as activate:
            for case in cases:
                if gpu not in gpu_settings(root)[0]:
                    return 0
                with held_lock(root/'locks'/f'{case["id"]}.lock') as owns_case:
                    if owns_case:
                        jobs = teacher_jobs(root, case, stage, protocol)
                        if jobs:
                            teach_case(root, case, stage, jobs, activate, root)
    return 0


def run_generation(root, cases, host):
    def progress():
        return sum((run_dir(root, case['id'], seed)/'complete.json').is_file()
                   for case in cases for seed in SEEDS)

    run_gpu_workers(root, 'generate-worker', host['memory_gib']['dual_main_start'],
                    len(cases)*len(SEEDS), progress, 'B0')


def run_gpu_workers(root, action, minimum, total, progress, label):
    processes, retries, failed = {}, {}, {}
    try:
        while processes or progress() < total:
            completed = progress()
            for gpu, (process, started_at) in list(processes.items()):
                code = process.poll()
                if code is None:
                    continue
                del processes[gpu]
                if code not in (0, RETRY):
                    failed[gpu] = code
                    print(label, 'WORKER FAILED', gpu, code, flush=True)
                retries[gpu] = retries.get(gpu, 0)+1 if code == RETRY and completed <= started_at else 0
            if completed == total:
                if processes:
                    time.sleep(2)
                continue
            _, capacity = gpu_settings(root)
            available = eligible_gpus(root, minimum)
            for gpu in available:
                if len(processes) >= capacity:
                    break
                if gpu not in processes and gpu not in failed and retries.get(gpu, 0) < 3:
                    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu))
                    cmd = python_command(action, root, '--gpu', gpu)
                    processes[gpu] = subprocess.Popen(cmd, env=env), completed
            if not processes:
                allowed, _ = gpu_settings(root)
                if all(gpu in failed or retries.get(gpu, 0) >= 3 for gpu in allowed):
                    raise RuntimeError(f'No {label} worker can continue; exit codes {failed}, retries {retries}')
                print('WAITING FOR', 'SDXL' if label == 'B0' else label, 'GPU', completed, '/', total, flush=True)
            time.sleep(15)
    finally:
        # Let already started workers finish and retain their completed runs.
        for process, _ in processes.values():
            process.wait()


def run_hypotheses(root, cases, host):
    base = Path(os.environ.get('POSE_HYPOTHESES_HOME', '/mnt/seagate10tb/haohong/pose_hypotheses'))
    for method in HYPOTHESIS_COUNTS:
        failure_path = hypothesis_failure_path(root, method)
        previous = read_json(failure_path) if failure_path.is_file() else None
        if (previous is None or not previous['active']) and all(
                hypothesis_path(root, case['id'], method).is_file() for case in cases):
            continue
        minimum = max(host['memory_gib']['hybrik_start'], 8 if method == 'humr' else 5)
        available = eligible_gpus(root, minimum)
        while not available:
            print('WAITING FOR HYPOTHESIS GPU', method, flush=True)
            time.sleep(30)
            available = eligible_gpus(root, minimum)
        python = base/'envs'/method/'bin/python'
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(available[0]), PYTHONNOUSERSITE='1')
        try:
            subprocess.run([str(python), '-u', '-B', str(HERE/'run_pose_hypotheses.py'),
                            str(root), '--method', method, '--hypotheses-home', str(base)], env=env, check=True)
        except (subprocess.CalledProcessError, OSError) as error:
            write_json(failure_path, dict(method=method, active=True, error_type=type(error).__name__,
                                          message=str(error), returncode=getattr(error, 'returncode', None)))
            print('HYPOTHESIS FAILED', method, error, flush=True)
        else:
            if previous is not None and previous['active']:
                write_json(failure_path, dict(previous, active=False))


def run(root, cases, host, revision, attempt):
    protocol = batch_identity(root, cases, revision)
    write_json(attempt/'code_revision.json',
               dict(identity=revision, preparation_sha256=digest(prepared_path(root))))
    for case in cases:
        load_images(root, case)
    crop_python = str(Path(host['paths']['conda_envs'])/'readout/bin/python')
    (attempt/'phase').write_text('input_teacher\n', encoding='utf-8')
    subprocess.run([crop_python, '-u', '-B', str(Path(__file__).resolve()), 'crops', str(root)],
                   env=dict(os.environ, CUDA_VISIBLE_DEVICES=''), check=True)
    run_teachers(root, cases, 'input', host, protocol)
    (attempt/'phase').write_text('b0_generation\n', encoding='utf-8')
    run_generation(root, cases, host)
    (attempt/'phase').write_text('b0_final_teacher\n', encoding='utf-8')
    run_teachers(root, cases, 'final', host, protocol)
    (attempt/'phase').write_text('pose_hypotheses\n', encoding='utf-8')
    run_hypotheses(root, cases, host)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'crops', 'input', 'final', 'verify-teacher',
                                           'generate-worker', 'status'))
    parser.add_argument('root', type=Path)
    parser.add_argument('--case', action='append')
    parser.add_argument('--stage', choices=('input', 'final'), default='input')
    parser.add_argument('--gpu', type=int)
    parser.add_argument('--attempt', type=Path)
    args = parser.parse_args()
    if args.action in ('input', 'final', 'verify-teacher', 'generate-worker') and args.gpu is None:
        parser.error(f'{args.action} requires --gpu')
    if args.case and args.action not in ('input', 'final', 'verify-teacher'):
        parser.error('--case requires a teacher worker or parity check')
    root = args.root.resolve()
    if args.action == 'status':
        status(root)
        return
    host = host_setup(root)
    cases = load_prepared_cases(root)
    if args.action == 'crops':
        prepare_crops(root, cases)
        return
    protocol = identity(root) if args.action == 'run' else read_json(root/'protocol.json')['identity']
    if args.case:
        selected = [case for case in cases if case['id'] in args.case]
        if len(selected) != len(args.case):
            parser.error('Unknown or duplicate --case')
        cases = selected
    if args.action == 'verify-teacher':
        if not args.case:
            parser.error('Teacher parity requires at least one --case')
        with held_lock(root/'locks'/f'gpu{args.gpu}.lock') as owns_gpu:
            if not owns_gpu:
                raise RuntimeError(f'Benchmark GPU {args.gpu} is busy')
            verify_teachers(root, cases, args.stage, args.gpu, host, protocol)
        return
    from resource_guard import is_memory_error
    from select_gpu import InsufficientFreeMemory
    try:
        if args.action == 'run':
            run(root, cases, host, protocol, args.attempt)
        elif args.action == 'generate-worker':
            return generation_worker(root, cases, args.gpu, host, protocol)
        else:
            return teacher_worker(root, cases, args.action, args.gpu, host, protocol)
    except RuntimeError as error:
        if args.action != 'run' and (isinstance(error, InsufficientFreeMemory) or is_memory_error(error)):
            traceback.print_exc()
            return RETRY
        raise


if __name__ == '__main__':
    sys.exit(main())
