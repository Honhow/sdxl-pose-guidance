r"""Profile one real step-20 Spatial/Direct operation on one or two CUDA GPUs.

Run with the workstation's readout Python (project/ alongside this file or its
parent). All writes go to a NEW --output directory, never to the input batch:

  python -B profile_memory.py --gpu 1 --config /path/to/config.local.json \
      --case-dir /path/to/cases/ann_477320/arm \
      --visible-pose /path/to/washout/case/package/inputs/visible_pose.json \
      --output /path/to/scratch/memory_profile_unique

--visible-pose is optional; otherwise cached CPU OpenPose is run once. No model
downloads, GPU selection threshold, or changes to project/runtime are involved.
--hybrik-gpu defaults to --gpu (single card); select another index for two cards.
--configs A,B,C,D selects a subset for each invocation, for example --configs B,C.
The default whole-run deadline is 29 minutes; timeouts yield partial results.
"""
from pathlib import Path
from contextlib import contextmanager, nullcontext
import argparse
import functools
import gc
import json
import math
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback


CONFIGS = {"A": ("float32", False), "B": ("bfloat16", False),
           "C": ("bfloat16", True), "D": ("float32", True)}
STAGES = ("weights", "conditioning", "denoise_prefix", "cfg", "spatial", "direct")
METRICS = ("eps", "spatial_gradient", "direct_gradient")
GIB = 1024 ** 3


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def failure_kind(exc):
    message = str(exc).lower()
    if any(s in message for s in ("out of memory", "outofmemoryerror", "cuda_error_out_of_memory")):
        return "oom"
    if "need5gib free" in message:
        return "hybrik_free_memory_guard"
    return "error"


def memory(torch):
    """Allocator peaks belong only to this process; free memory covers the device."""
    values = {}
    for name, function in (("allocated_bytes", torch.cuda.memory_allocated),
                           ("reserved_bytes", torch.cuda.memory_reserved),
                           ("peak_allocated_bytes", torch.cuda.max_memory_allocated),
                           ("peak_reserved_bytes", torch.cuda.max_memory_reserved)):
        try:
            values[name] = int(function(0))
        except Exception:
            values[name] = None
    try:
        free, total = torch.cuda.mem_get_info(0)
        values.update(device_free_bytes=int(free), device_total_bytes=int(total),
                      device_used_bytes=int(total - free))
    except Exception:
        pass
    return values


class Recorder:
    def __init__(self, torch, path, result):
        self.torch, self.path, self.result = torch, path, result
        self.active = "startup"

    @contextmanager
    def stage(self, name):
        self.active = name
        row = dict(status="running")
        self.result["stages"][name] = row
        write(self.path, self.result)
        started = time.monotonic()
        try:
            self.torch.cuda.synchronize(0)
            self.torch.cuda.reset_peak_memory_stats(0)
            row["start"] = memory(self.torch)
            yield row
            self.torch.cuda.synchronize(0)
            row["status"] = "ok"
        except Exception as exc:
            row.update(status=failure_kind(exc), error=str(exc))
            self.result.update(status=row["status"], failure_stage=name, error=str(exc))
            raise
        finally:
            # Do not synchronize again after an OOM; querying allocator counters
            # still preserves the lower bound and the last successful allocation.
            row.update(memory(self.torch))
            row["seconds"] = time.monotonic() - started
            write(self.path, self.result)


def install_checkpoints(module, enabled, kind):
    """Non-reentrant block checkpoints work in eval with frozen weights.

    Native diffusers checkpoint gates differ across versions (some require
    training=True). Wrap actual block forwards without enabling dropout or
    changing any model's eval state. Feature hooks remain the native hooks.
    """
    import torch
    from torch.utils.checkpoint import checkpoint
    if hasattr(module, "disable_gradient_checkpointing"):
        module.disable_gradient_checkpointing()
    audit = dict(enabled=enabled, implementation="non-reentrant block forwards in eval",
                 blocks=0, forward_calls=0, recompute_calls=0)
    if not enabled:
        return audit
    if kind == "unet":
        blocks = [*module.down_blocks, module.mid_block, *module.up_blocks]
    else:
        blocks = [*module.encoder.down_blocks, module.encoder.mid_block,
                  module.decoder.mid_block, *module.decoder.up_blocks]

    @contextmanager
    def recomputing():
        audit["recompute_calls"] += 1
        yield

    for block in blocks:
        original = block.forward

        @functools.wraps(original)
        def wrapped(*args, _original=original, **kwargs):
            if not torch.is_grad_enabled():
                return _original(*args, **kwargs)
            audit["forward_calls"] += 1
            return checkpoint(_original, *args, use_reentrant=False,
                              context_fn=lambda: (nullcontext(), recomputing()), **kwargs)

        block.forward = wrapped
        audit["blocks"] += 1
    return audit


class DeviceSampler:
    """Sample own-PID driver memory on each selected GPU, including CUDA contexts.

    Samples are a LOWER bound on the true peak; allocator counters are exact for
    each process. Other users' memory is never charged to this run's PID sum.
    """
    def __init__(self, gpu, hybrik_gpu, root, recorder):
        self.gpus = tuple(dict.fromkeys(map(str, (gpu, hybrik_gpu))))
        self.root, self.recorder = root, recorder
        self.stop_event = threading.Event()
        self.rows = {}
        self.by_gpu = {gpu: dict(stages={}) for gpu in self.gpus}
        self.error = None
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def sample(self):
        pids = {os.getpid()}
        pidfile = self.root / "hybrik_pid.json"
        if pidfile.exists():
            pids.add(int(read(pidfile)["pid"]))
        name = self.recorder.active
        own = {}
        for gpu in self.gpus:
            answer = subprocess.run(
                ["nvidia-smi", "-i", gpu, "--query-compute-apps=pid,used_gpu_memory",
                 "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3, check=True)
            device_own = {}
            for line in answer.stdout.splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) == 2 and parts[0].isdigit() and int(parts[0]) in pids:
                    device_own[parts[0]] = int(float(parts[1]) * 1024 ** 2)
            row = self.by_gpu[gpu]["stages"].setdefault(name, dict(samples=0, peak_own_driver_bytes=0))
            row["samples"] += 1
            if device_own and sum(device_own.values()) >= row["peak_own_driver_bytes"]:
                row.update(peak_own_driver_bytes=sum(device_own.values()), pids_at_peak=device_own)
            own.update(device_own)
        row = self.rows.setdefault(name, dict(samples=0, peak_own_driver_bytes=0))
        row["samples"] += 1
        if own and sum(own.values()) >= row["peak_own_driver_bytes"]:
            row.update(peak_own_driver_bytes=sum(own.values()), pids_at_peak=own)
        write(self.root / "driver_memory.json", self.summary())

    def loop(self):
        while not self.stop_event.is_set():
            try:
                self.sample()
            except Exception as exc:
                self.error = str(exc)
            self.stop_event.wait(.2)

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=3 * len(self.gpus) + 1)
        return self.summary()

    def summary(self):
        return dict(stages=self.rows, by_gpu=self.by_gpu, error=self.error, interval_seconds=.2,
                    meaning="own-PID driver peaks are sampled lower bounds; cross-GPU totals sum sequential samples in one polling cycle")


def hybrik_worker(root):
    """Use the original service main/protocol, instrumenting its own CUDA allocator."""
    sys.path.insert(0, str(root / "package"))
    import torch
    import hybrik_service
    original = hybrik_service.Service
    result = dict(status="running", pid=os.getpid(), gpu=int(os.environ["CUDA_VISIBLE_DEVICES"]), stages={})
    recorder = Recorder(torch, root / "hybrik_memory.json", result)
    write(root / "hybrik_pid.json", dict(pid=os.getpid()))

    class ProfileService(original):
        def __init__(self, directory):
            with recorder.stage("weights"):
                super().__init__(directory)
            result["status"] = "ready"
            write(recorder.path, result)

        def request(self, request):
            name = Path(request["folder"]).name + "_" + request["operation"]
            with recorder.stage(name):
                return super().request(request)

    hybrik_service.Service = ProfileService
    sys.argv = [sys.argv[0], "--root", str(root)]
    hybrik_service.main()
    if not result.get("failure_stage"):
        result["status"] = "ok"
    write(recorder.path, result)


def make_client(root, asset, gpu):
    """Keep Client transport/VJP semantics, replacing only its owned worker entry."""
    from service_client import Client

    class ProfileClient(Client):
        def __init__(self):
            self.root, self.messages, self.counter = root, queue.Queue(), 0
            env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTHONDONTWRITEBYTECODE="1")
            self.stderr = (root / "hybrik_process_stderr.log").open("w", encoding="utf-8")
            self.process = subprocess.Popen(
                [asset["python"], "-u", "-B", str(Path(__file__).resolve()),
                 "--role", "hybrik", "--output", str(root)],
                cwd=asset["repo"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.stderr, text=True, bufsize=1)

            def reader():
                for line in self.process.stdout:
                    self.messages.put(line.rstrip("\n"))
                self.messages.put("@@EXIT@@")

            self.thread = threading.Thread(target=reader, daemon=True)
            self.thread.start()
            try:
                self.wait("@@READY@@")
            except Exception:
                self.close()
                raise

        def call(self, operation, image, **kwargs):
            kwargs["keep"] = True  # Retain this profile's evidence; no result deletion.
            return super().call(operation, image, **kwargs)

    return ProfileClient()


def configuration_worker(args):
    import numpy as np
    import torch
    from PIL import Image
    from diffusers import AutoPipelineForInpainting, EulerDiscreteScheduler
    root = args.output.resolve()
    plan = read(root.parent / "plan.json")
    sys.path.insert(0, str(root / "package"))
    from common import digest
    from low_memory import cuda_sampling_class
    from sequential_cfg import install as install_cfg
    from model import load_head, forward, spatial_loss
    from engine import differentiable_rgb
    from spatial_update import rms_candidate
    from hybrik_service import render_pose

    precision, checkpointing = CONFIGS[args.variant]
    dtype = getattr(torch, precision)
    result = dict(config=args.variant, precision=precision, checkpointing=checkpointing,
                  status="running", pid=os.getpid(), gpu=args.gpu, hybrik_gpu=args.hybrik_gpu,
                  layout="single_gpu" if args.gpu == args.hybrik_gpu else "dual_gpu",
                  stages={name: dict(status="not_run", peak_allocated_bytes=None,
                                     peak_reserved_bytes=None, seconds=None) for name in STAGES},
                  artifacts={}, notes=[
                      "Readout head, HybrIK, NRDF, Euler state and losses stay FP32.",
                      "BF16 applies to UNet and VAE decode; mask encoding stays FP32 for identical conditioning.",
                      "Native sequential CFG and save_on_cpu(pin_memory=True) retained."])
    recorder = Recorder(torch, root / "result.json", result)
    sampler = DeviceSampler(args.gpu, args.hybrik_gpu, root, recorder)
    client, hooks = None, None
    started = time.monotonic()

    def save_tensor(name, tensor):
        array = tensor.detach().float().cpu().numpy().copy()
        np.save(root / (name + ".npy"), array, allow_pickle=False)
        finite = bool(np.isfinite(array).all())
        result["artifacts"][name] = dict(finite=finite, shape=list(array.shape),
                                         l2_norm=float(np.linalg.norm(array.astype(np.float64))) if finite else None)
        write(recorder.path, result)
        if not finite:
            raise RuntimeError("Nonfinite " + name)

    try:
        if torch.cuda.device_count() != 1:
            raise RuntimeError("Expose exactly the selected GPU")
        torch.cuda.set_device(0)
        result.update(torch_version=torch.__version__, gpu_name=torch.cuda.get_device_name(0))
        sampler.thread.start()
        with recorder.stage("weights") as row:
            for obj in (torch.backends, torch.backends.cuda.matmul, torch.backends.cudnn,
                        getattr(torch.backends.cudnn, "conv", torch.backends.cudnn)):
                if hasattr(obj, "fp32_precision"):
                    obj.fp32_precision = "ieee"
            if not hasattr(torch.backends.cuda.matmul, "fp32_precision"):
                torch.backends.cuda.matmul.allow_tf32 = False
                torch.backends.cudnn.allow_tf32 = False
            pipe = AutoPipelineForInpainting.from_pretrained(
                plan["settings"]["sdxl_snapshot"], torch_dtype=torch.float16, variant="fp16",
                use_safetensors=True, local_files_only=True, add_watermarker=False)
            if pipe.unet.config.in_channels != 9:
                raise RuntimeError("Expected native SDXL inpainting UNet")
            pipe.unet.to("cuda", dtype=dtype)
            pipe.vae.to("cuda", dtype=dtype)
            pipe.text_encoder.to("cpu", dtype=torch.float32)
            pipe.text_encoder_2.to("cpu", dtype=torch.float32)
            pipe.__class__ = cuda_sampling_class(type(pipe))
            pipe.set_progress_bar_config(disable=True)
            for module in (pipe.unet, pipe.vae, pipe.text_encoder, pipe.text_encoder_2):
                module.eval().requires_grad_(False)
            install_cfg(pipe)
            result["checkpoints"] = dict(
                unet=install_checkpoints(pipe.unet, checkpointing, "unet"),
                vae=install_checkpoints(pipe.vae, checkpointing, "vae"))
            ref = read(root / "package/reference.json")
            head_path = plan["settings"]["spatial_head"]
            if digest(head_path) != ref["spatial_sha256"]:
                raise RuntimeError("Spatial checkpoint differs from case reference")
            head, hooks, spec = load_head(head_path, pipe)
            # model.forward casts feature maps to float, but the timestep
            # embedding follows UNet dtype. Keep this trained head entirely FP32.
            original_head = head

            def head(features, emb):
                return original_head(features.float(), None if emb is None else emb.float())

            row["before_hybrik"] = memory(torch)
            client = make_client(root, plan["asset"], args.hybrik_gpu)
            row["after_hybrik"] = memory(torch)
            row["loaded_allocated_bytes"] = torch.cuda.memory_allocated(0)
            row["loaded_reserved_bytes"] = torch.cuda.memory_reserved(0)

        with recorder.stage("conditioning"):
            with np.load(plan["settings"]["frozen_text_conditions"], allow_pickle=False) as data:
                common = {key: torch.from_numpy(data[key].copy()).to("cuda", dtype=torch.float32)
                          for key in ("context", "text_embeds", "time_ids")}
            image = Image.open(root / "package/inputs/available_rgb.png").convert("RGB")
            mask = Image.open(root / "package/inputs/mask.png").convert("L")
            rgb, missing = np.asarray(image), np.asarray(mask) > 127
            if rgb.shape != (1024, 1024, 3) or np.any(rgb[missing]):
                raise ValueError("Expected black-masked 1024-square baseball input")
            fixture = root.parent / "step20.npz"
            if fixture.exists():
                with np.load(fixture, allow_pickle=False) as data:
                    common = {key: torch.from_numpy(data[key].copy()).cuda()
                              for key in (*common, "mask", "masked_image_latent")}
                    z = torch.from_numpy(data["latent"].copy()).cuda()
                result["prefix_source"] = read(root.parent / "step20_source.json")
            else:
                generator = torch.Generator(device="cuda").manual_seed(100)
                noise = torch.randn((1, 4, 128, 128), device="cuda", dtype=torch.float32,
                                    generator=generator).half().float()
                # Match run_case.py: preparation consumes the unrounded noise
                # draw before VAE sampling, independently of the denoising RNG.
                pipe.vae.to(dtype=torch.float32)
                preparation = torch.Generator(device="cuda").manual_seed(100)
                torch.randn((1, 4, 128, 128), device="cuda", generator=preparation)
                with torch.no_grad():
                    im = pipe.image_processor.preprocess(image, height=1024, width=1024).cuda().float()
                    binary = pipe.mask_processor.preprocess(mask, height=1024, width=1024).cuda().float()
                    common["mask"], common["masked_image_latent"] = pipe.prepare_mask_latents(
                        binary, im * (binary < .5), 1, 1024, 1024, torch.float32, "cuda", preparation, True)
                del im, binary
                pipe.vae.to(dtype=dtype)
            available = torch.from_numpy(rgb.copy().transpose(2, 0, 1)).cuda().float()[None] / 255
            pixelmask = torch.from_numpy(missing.astype(np.float32)).cuda()[None, None]
            points = read(root / "package/inputs/visible_pose.json")["points"]
            raster = render_pose([None if p is None else (p["x"] * 1024, p["y"] * 1024)
                                  for p in points], missing)
            target = torch.from_numpy(raster.transpose(2, 0, 1)[None] - .5).cuda()
            hidden = missing.reshape(128, 8, 128, 8).any(axis=(1, 3))
            support = torch.from_numpy(((raster.max(axis=2) > .04) & ~hidden)[None, None]).cuda()
            if not bool(support.any()):
                raise RuntimeError("No visible Spatial support")
            # UNet linear projections need matching condition/weight dtypes.
            conditions = {key: common[key].to(dtype=dtype)
                          for key in ("context", "text_embeds", "time_ids")}
            # The production decoder helper deliberately requests float input.
            # Adapt just that boundary for the explicit BF16 VAE experiment.
            native_decode = pipe.vae.decode

            def decode(value, *args, **kwargs):
                return native_decode(value.to(dtype=dtype), *args, **kwargs)

            pipe.vae.decode = decode

        pipe.scheduler = EulerDiscreteScheduler.from_config(plan["scheduler"])
        scheduler = pipe.scheduler
        scheduler.set_timesteps(100, device="cuda")

        def evaluate(value, timestep, need_rgb=False):
            eps, readout = forward(pipe, value, timestep, common["mask"], common["masked_image_latent"],
                                   conditions["context"], {k: conditions[k] for k in ("text_embeds", "time_ids")},
                                   hooks, head, use_emb=spec["use_emb"])
            decoded = differentiable_rgb(pipe, value - sigma * eps, available, pixelmask) if need_rgb else None
            return eps, readout, decoded

        with recorder.stage("denoise_prefix") as row:
            if fixture.exists():
                # Euler's step_index is stateful. Restore it without executing a
                # redundant prefix; scale_model_input initializes it to step 20.
                scheduler.scale_model_input(z, scheduler.timesteps[19])
                row["reused_prefix"] = True
            else:
                z = noise * scheduler.init_noise_sigma
                with torch.no_grad():
                    for timestep in scheduler.timesteps[:19]:
                        eps, _, _ = evaluate(z, timestep)
                        z = scheduler.step(eps, timestep, z, s_churn=0).prev_sample
                        hooks.clear()
                result["prefix_source"] = dict(config=args.variant, precision=precision,
                                                group="B0_sdxl_baseline", seed=100, unguided_steps=19)
                write(root.parent / "step20_source.json", result["prefix_source"])
                pending = fixture.with_name("step20_pending.npz")
                np.savez(pending, latent=z.cpu().numpy(), **{k: v.cpu().numpy() for k, v in common.items()})
                pending.replace(fixture)
            timestep = scheduler.timesteps[19]
            sigma = scheduler.sigmas[19].to(z)
            row.update(step=20, timestep=float(timestep), sigma=float(sigma))

        hooks.clear()
        with recorder.stage("cfg"):
            with torch.no_grad():
                eps, _, _ = evaluate(z, timestep)
            save_tensor("eps", eps)
        hooks.clear()

        with recorder.stage("spatial") as row:
            with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
                value = z.detach().clone().requires_grad_(True)
                _, readout, _ = evaluate(value, timestep)
                loss = spatial_loss(readout, target, support)
                gradient = torch.autograd.grad(loss, value)[0]
            save_tensor("spatial_gradient", gradient)
            moved, _ = rms_candidate(z, gradient, common["mask"][:1], 1. / 20)
            row.update(loss=float(loss.detach()), step_size=.05)
            # Include the production post-update readout/loss evaluation.
            with torch.no_grad():
                _, after, _ = evaluate(moved, timestep)
                row["loss_after"] = float(spatial_loss(after, target, support))
            if args.variant == "A":
                np.save(root.parent / "direct_origin_A.npy", moved.cpu().numpy(), allow_pickle=False)
            del value, readout, loss, gradient, after
        hooks.clear()
        gc.collect()

        with recorder.stage("direct") as row:
            # Hold the Direct evaluation point fixed as well: a BF16 Spatial
            # perturbation must not confound the Direct gradient comparison.
            shared_origin = root.parent / "direct_origin_A.npy"
            if shared_origin.exists():
                moved = torch.from_numpy(np.load(shared_origin, allow_pickle=False)).cuda()
                row["origin_source"] = "A Spatial RMS update at step 20"
            else:
                row["origin_source"] = "own Spatial update; A point unavailable"
            with torch.no_grad():
                _, _, rgb_preview = evaluate(moved, timestep, True)
            _, teacher_info, own_target = client.call("target", rgb_preview, nrdf=True)
            row["teacher"] = teacher_info
            shared_target = root.parent / "direct_teacher_A.npz"
            if args.variant == "A":
                shutil.copyfile(own_target, shared_target)
            target_path = shared_target if shared_target.exists() else own_target
            row["target_source"] = "A frozen teacher" if shared_target.exists() else "own teacher; A unavailable"
            del rgb_preview
            hooks.clear()
            with torch.enable_grad(), torch.autograd.graph.save_on_cpu(pin_memory=True):
                value = moved.detach().clone().requires_grad_(True)
                _, _, decoded = evaluate(value, timestep, True)
                arrays, tracking, _ = client.call("track", decoded, target=str(target_path), backward=True, adapter=True)
                rgb_gradient = torch.from_numpy(arrays["rgb_gradient"]).to(decoded)[None]
                gradient = torch.autograd.grad(decoded, value, grad_outputs=rgb_gradient)[0] * common["mask"][:1]
            save_tensor("direct_gradient", gradient)
            row["tracking"] = tracking
            # Include the real fixed-teacher Direct line search (one inner step).
            from engine import mask_rms
            from plan import LR, LINE_SCALES
            rms = mask_rms(gradient, common["mask"][:1])
            row["trials"] = []
            del value, decoded, rgb_gradient
            hooks.clear()
            if bool(rms > 0):
                direction = gradient / rms
                for k in range(LINE_SCALES):
                    lr = LR / 2 ** k
                    candidate = torch.where(common["mask"][:1].bool(), moved - lr * direction, moved).detach()
                    with torch.no_grad():
                        _, _, preview = evaluate(candidate, timestep, True)
                    _, info, _ = client.call("track", preview, target=str(target_path), backward=False, adapter=False)
                    accepted = math.isfinite(info["loss"]) and info["loss"] < tracking["loss"] - max(1e-12, tracking["loss"] * 1e-6)
                    row["trials"].append(dict(lr=lr, loss=info["loss"], accepted=accepted))
                    if accepted:
                        break
            for kind, audit in result["checkpoints"].items():
                if checkpointing and audit["recompute_calls"] == 0:
                    raise RuntimeError(kind + " checkpointing did not recompute during backward")
        result["status"] = "ok"
    except Exception as exc:
        result.update(status=failure_kind(exc), failure_stage=recorder.active,
                      error=str(exc), traceback=traceback.format_exc())
    finally:
        try:
            if hooks is not None:
                hooks.close()
            if client is not None:
                client.close()
        except Exception as exc:
            result["cleanup_error"] = str(exc)
        finally:
            if sampler.thread.ident is not None:
                result["driver_memory"] = sampler.close()
            result["seconds"] = time.monotonic() - started
            write(recorder.path, result)


def compare(root, variants):
    import numpy as np
    for name, result in variants.items():
        diffs = result.setdefault("relative_to_A", {})
        for metric in METRICS:
            reference, candidate = root / "A" / (metric + ".npy"), root / name / (metric + ".npy")
            if not reference.exists() or not candidate.exists():
                absent = "A" if not reference.exists() else name
                reason = ("A was not selected in this invocation" if absent == "A" and "A" not in variants
                          else f"{absent} did not finish this metric; see failure_stage")
                diffs[metric] = dict(status="unavailable", reason=reason)
                continue
            try:
                a = np.load(reference, allow_pickle=False).astype(np.float64).ravel()
                b = np.load(candidate, allow_pickle=False).astype(np.float64).ravel()
            except (OSError, ValueError, EOFError) as exc:
                diffs[metric] = dict(status="unavailable", reason="Incomplete tensor artifact: " + str(exc))
                continue
            if a.shape != b.shape or not (np.isfinite(a).all() and np.isfinite(b).all()):
                diffs[metric] = dict(status="invalid", reason="nonfinite values or different shapes")
                continue
            an, bn = float(np.linalg.norm(a)), float(np.linalg.norm(b))
            diffs[metric] = dict(status="ok", relative_l2=float(np.linalg.norm(b - a)) / max(an, 1e-12),
                                 cosine=float(np.dot(a, b) / (an * bn)) if an * bn > 0 else None,
                                 reference_l2=an, candidate_l2=bn, max_abs=float(np.max(np.abs(b - a))))


def stop_owned_group(process):
    """A fresh session contains only this configuration and its own service."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
        time.sleep(.5)
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def gpu_peaks(result, main_gpu, hybrik_gpu):
    """Map exact per-process allocator peaks to their physical device indices."""
    devices = {}
    for role, gpu in (("main", main_gpu), ("hybrik", hybrik_gpu)):
        rows = (result if role == "main" else result["hybrik"])["stages"].values()
        peaks = {field: max((r[field] for r in rows if r.get(field) is not None), default=None)
                 for field in ("peak_allocated_bytes", "peak_reserved_bytes")}
        device = devices.setdefault(str(gpu), dict(process_peaks={}))
        device["process_peaks"][role] = peaks
    sampled = result.get("driver_memory", {}).get("by_gpu", {})
    for gpu, device in devices.items():
        rows = sampled.get(gpu, {}).get("stages", {}).values()
        device["sampled_own_driver_peak_bytes"] = max((r["peak_own_driver_bytes"] for r in rows), default=None)
        # On one card, summing the two processes' separate maxima is an upper
        # bound for their allocator usage, not a simultaneous measured peak.
        for field in ("allocated", "reserved"):
            values = [p["peak_" + field + "_bytes"] for p in device["process_peaks"].values()]
            device[field + "_peak_sum_upper_bound_bytes"] = sum(values) if all(v is not None for v in values) else None
    return devices


def supervisor(args):
    if os.name != "posix":
        raise SystemExit("Run on Linux with the workstation's readout Python")
    started = time.monotonic()
    deadline = started + args.timeout
    root = args.output.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=False)
    # Do not let Python, model libraries, or compilers put temporary caches into
    # a batch directory or the system temp directory.
    scratch = root / "tmp"
    scratch.mkdir()
    os.environ.update(TMPDIR=str(scratch), TEMP=str(scratch), TMP=str(scratch),
                      PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(args.gpu))
    os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", str(scratch / "inductor"))
    os.environ["CUDA_CACHE_PATH"] = str(scratch / "cuda")
    configuration = args.config.resolve()
    settings = read(configuration)

    def local(value):
        return str((configuration.parent / Path(value).expanduser()).resolve())

    resolved = {key: local(settings[key]) for key in ("sdxl_snapshot", "spatial_head", "frozen_text_conditions")}
    asset = {key: local(settings["hybrik"][key]) for key in ("repo", "python", "config", "checkpoint")}
    asset["nrdf_checkpoint"] = local(settings["nrdf_checkpoint"])
    project = args.project.resolve() if args.project else next(
        (p for p in (Path(__file__).resolve().parent / "project", Path(__file__).resolve().parent.parent / "project")
         if (p / "run_case.py").is_file()), None)
    if project is None:
        raise ValueError("Cannot locate project/; pass --project")
    manifest = read(project / "model_manifest.json")
    case = args.case_dir.resolve()
    if read(case / "reference.json")["case"] != "ann_477320/arm":
        raise ValueError("This profile requires baseball ann_477320/arm")
    package = root / "package"
    shutil.copytree(project / "runtime", package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (package / "inputs").mkdir()
    shutil.copyfile(case / "reference.json", package / "reference.json")
    for name in ("available_rgb.png", "mask.png"):
        shutil.copyfile(case / "inputs" / name, package / "inputs" / name)
    visible = args.visible_pose or case / "inputs/visible_pose.json"
    report = dict(schema_version=2, status="running", gpu=args.gpu, hybrik_gpu=args.hybrik_gpu,
                  layout="single_gpu" if args.gpu == args.hybrik_gpu else "dual_gpu",
                  requested_configs=args.configs, case="ann_477320/arm", seed=100,
                  step=20, target_budget_bytes=20 * GIB, configurations={},
                  comparisons="L2(candidate-A)/max(L2(A),1e-12); identical shared prefix and A Direct point/teacher when available",
                  limits="One baseline prefix and one guidance step, not a full-trajectory capacity guarantee; driver sampling is a lower bound.")
    write(root / "profile_memory.json", report)
    try:
        if visible.is_file():
            shutil.copyfile(visible, package / "inputs/visible_pose.json")
        else:
            subprocess.run([args.pose_python or sys.executable, "-B", str(package / "visible_pose.py"),
                            str(package / "inputs")], env=dict(os.environ, CUDA_VISIBLE_DEVICES=""),
                           check=True, timeout=min(120, max(.1, deadline - time.monotonic())))
        # Verify SDXL assets once, without occupying CUDA memory in the supervisor.
        import hashlib
        for relative, expected in manifest["model"]["files"].items():
            h = hashlib.sha256()
            with (Path(resolved["sdxl_snapshot"]) / relative).open("rb") as stream:
                for chunk in iter(lambda: stream.read(8 * 1024 ** 2), b""):
                    h.update(chunk)
            if h.hexdigest() != expected["sha256"]:
                raise RuntimeError("SDXL asset mismatch: " + relative)
        write(root / "plan.json", dict(settings=resolved, asset=asset, scheduler=manifest["scheduler"]))
        for name in args.configs:
            folder = root / name
            folder.mkdir()
            shutil.copytree(package, folder / "package")
            write(folder / "discovery.json", dict(selected=asset))
            remaining = deadline - time.monotonic()
            if remaining <= 1:
                report["configurations"][name] = dict(status="not_run_deadline", stages={})
                continue
            with (folder / "stdout.log").open("w", encoding="utf-8") as log:
                process = subprocess.Popen(
                    [sys.executable, "-u", "-B", str(Path(__file__).resolve()), "--role", "configuration",
                     "--variant", name, "--gpu", str(args.gpu), "--hybrik-gpu", str(args.hybrik_gpu),
                     "--output", str(folder)],
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                timed_out = False
                try:
                    process.wait(timeout=min(args.config_timeout, remaining))
                except subprocess.TimeoutExpired:
                    timed_out = True
                finally:
                    # Also reap a worker left behind by a crashed configuration.
                    stop_owned_group(process)
            result = read(folder / "result.json") if (folder / "result.json").exists() else dict(stages={})
            if timed_out or process.returncode:
                active = next((k for k, v in result["stages"].items() if v["status"] == "running"), "startup")
                result.update(status="timeout" if timed_out else "process_error", failure_stage=active,
                              returncode=process.returncode)
            result["hybrik"] = read(folder / "hybrik_memory.json") if (folder / "hybrik_memory.json").exists() else dict(status="not_started", stages={})
            worker_rows = result["hybrik"]["stages"].values()
            result["hybrik"]["peak_allocated_bytes"] = max((r.get("peak_allocated_bytes") or 0 for r in worker_rows), default=0)
            result["hybrik"]["peak_reserved_bytes"] = max((r.get("peak_reserved_bytes") or 0 for r in worker_rows), default=0)
            result["hybrik"]["seconds"] = sum(r.get("seconds") or 0 for r in worker_rows)
            if result["hybrik"].get("failure_stage"):
                result.update(failure_process="hybrik", worker_failure_stage=result["hybrik"]["failure_stage"])
            if "driver_memory" not in result and (folder / "driver_memory.json").exists():
                result["driver_memory"] = read(folder / "driver_memory.json")
            result["sampled_combined_driver_peak_bytes"] = max(
                (r["peak_own_driver_bytes"] for r in result.get("driver_memory", {}).get("stages", {}).values()), default=None)
            main_reserved = max((r.get("peak_reserved_bytes") or 0 for r in result["stages"].values()), default=0)
            result["allocator_peak_sum_upper_bound_bytes"] = main_reserved + result["hybrik"]["peak_reserved_bytes"]
            result.update(gpu=args.gpu, hybrik_gpu=args.hybrik_gpu, layout=report["layout"],
                          gpu_peaks=gpu_peaks(result, args.gpu, args.hybrik_gpu))
            report["configurations"][name] = result
            compare(root, report["configurations"])
            write(root / "profile_memory.json", report)
    except Exception as exc:
        report.update(status="error", error=str(exc), traceback=traceback.format_exc())
    finally:
        report["seconds"] = time.monotonic() - started
        if report["status"] == "running":
            report["status"] = "complete" if len(report["configurations"]) == len(args.configs) and all(
                r.get("status") == "ok" for r in report["configurations"].values()) else "partial"
        write(root / "profile_memory.json", report)
        print(f"Layout: {report['layout']}; main GPU {args.gpu}, HybrIK GPU {args.hybrik_gpu}; configs {','.join(args.configs)}")
        print("Config status(stage)    weights    CFG        Spatial    Direct     HybrIK     own driver GiB by GPU    rel eps/spatial/direct")
        print("Memory cells: peak allocated/reserved GiB; Spatial/Direct include seconds")
        for name, result in report["configurations"].items():
            cells = []
            for stage in ("weights", "cfg", "spatial", "direct", "hybrik"):
                row = result.get("hybrik", {}) if stage == "hybrik" else result["stages"].get(stage, {})
                a, r = row.get("peak_allocated_bytes"), row.get("peak_reserved_bytes")
                cell = f"{a/GIB:.2f}/{r/GIB:.2f}" if a is not None and r is not None else "--"
                if stage in ("spatial", "direct") and row.get("seconds") is not None:
                    cell += f"@{row['seconds']:.1f}s"
                cells.append(cell)
            differences = "/".join(f"{result.get('relative_to_A', {}).get(k, {}).get('relative_l2'):.3g}"
                                   if result.get("relative_to_A", {}).get(k, {}).get("status") == "ok" else "n/a" for k in METRICS)
            combined = ",".join(f"{gpu}:{row['sampled_own_driver_peak_bytes']/GIB:.2f}"
                                if row.get("sampled_own_driver_peak_bytes") is not None else f"{gpu}:--"
                                for gpu, row in result.get("gpu_peaks", {}).items()) or "--"
            print(name, result.get("status", "unknown") + "(" + result.get("failure_stage", "-") + ")", *cells, combined, differences)
        print("JSON:", root / "profile_memory.json", "elapsed:", round(report["seconds"], 1), "s", flush=True)
    return 0 if report["status"] in ("complete", "partial") else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gpu", type=int)
    parser.add_argument("--hybrik-gpu", type=int, help="Physical HybrIK GPU index; default: same as --gpu")
    parser.add_argument("--configs", default="A,B,C,D", help="Comma-separated configuration subset, e.g. B,C; default: A,B,C,D")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--case-dir", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New private scratch directory (must not exist)")
    parser.add_argument("--project", type=Path)
    parser.add_argument("--visible-pose", type=Path, help="Reuse visible-only anchors from the washout case")
    parser.add_argument("--pose-python", help="Python with cached CPU OpenPose")
    parser.add_argument("--timeout", type=float, default=1740, help="Whole-run deadline in seconds, maximum 1740")
    parser.add_argument("--config-timeout", type=float, default=390, help="Maximum seconds per configuration")
    parser.add_argument("--role", choices=("supervisor", "configuration", "hybrik"), default="supervisor", help=argparse.SUPPRESS)
    parser.add_argument("--variant", choices=CONFIGS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.role == "hybrik":
        hybrik_worker(args.output.resolve())
        return 0
    if args.gpu is None or args.gpu < 0:
        parser.error("--gpu must be a nonnegative physical GPU index")
    if args.hybrik_gpu is None:
        args.hybrik_gpu = args.gpu
    if args.hybrik_gpu < 0:
        parser.error("--hybrik-gpu must be a nonnegative physical GPU index")
    selected = [name.strip() for name in args.configs.split(",")]
    if not selected or any(name not in CONFIGS for name in selected) or len(set(selected)) != len(selected):
        parser.error("--configs must contain distinct names from A,B,C,D")
    # Run A first whenever requested so it remains the precision reference.
    args.configs = [name for name in CONFIGS if name in selected]
    if args.role == "configuration":
        configuration_worker(args)
        return 0
    if args.config is None or args.case_dir is None:
        parser.error("--config and --case-dir are required")
    if not 0 < args.timeout <= 1740 or args.config_timeout <= 0:
        parser.error("Require 0 < --timeout <= 1740 and --config-timeout > 0")
    return supervisor(args)


if __name__ == "__main__":
    raise SystemExit(main())
