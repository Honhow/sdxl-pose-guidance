# SDXL pose guidance experiments

This project contains the SDXL inpainting and pose evaluation code from a four-image experiment with two paired Gaussian fields and nine methods. It uses a frozen Spatial readout head and an optional HybrIK/NRDF worker that supplies RGB gradients for Direct guidance.

## Experiment design

| Group | Runs per image and seed |
|---|---:|
| SDXL baseline | 1 |
| Spatial guidance with AdamW at 0.02 | 1 |
| Spatial guidance with reciprocal, exponential to 0.02, or exponential to zero updates | 3 |
| NRDF alone | 1 |
| Direct NRDF with each of the three Spatial schedules | 3 |

Each trajectory uses 100 Euler steps, inpainting strength 1, a black masked region and a fixed visible-image condition. Seeds 100 and 101 are paired across methods. Guided updates occur at steps 5, 10, …, 50. The evaluator computes OpenPose statistics from the original composited RGB and exports synchronized image and skeleton GIFs, including every step from 40 through 60. Optional harmonic color correction is applied to inspection images.

## Run an experiment

The generation runner uses Linux and two CUDA GPUs. Its original resource checks require at least 40.75 GiB of free memory on the SDXL device and 5 GiB on the HybrIK worker device. Install CUDA PyTorch with the same FP32 precision APIs as the original run, then install `requirements-sdxl.txt` in the SDXL environment. Use the HybrIK project's own environment and model assets for the worker. For evaluation, install CPU PyTorch and `requirements-eval.txt`, and make the `lllyasviel/ControlNet` OpenPose weights available to `controlnet-aux`.

Copy `config.example.json` to `config.local.json` and set the local asset paths. Relative paths resolve from the configuration file. `model_manifest.json` records the SDXL snapshot revision, tested weight hashes and Euler scheduler settings. The frozen text NPZ supplies `context`, `text_embeds` and `time_ids`.

Each case directory contains:

```text
reference.json
inputs/
  available_rgb.png
  mask.png
  target_pose.png
  source_openpose.json
```

Use 1024 × 1024 images and a binary mask, with white pixels marking the missing region. `available_rgb.png` has black pixels at every missing location. The evaluator uses an interior rectangular mask for display correction. `reference.json` records `case` in `image_id/mask_kind` form, `fixed_bbox_xyxy`, `spatial_sha256`, `nrdf_sha256` and `hybrik_asset_sha256`. The last field maps paths relative to the HybrIK checkout to their SHA-256 hashes. The runner also accepts the archived HybrIK path format. The source keypoint JSON contains the 18 `selected_body_keypoints`, each a normalized `x`/`y` pair or null.

```bash
python run_case.py --config config.local.json --case-dir data/example/arm --output runs/example_arm
python runs/example_arm/case_eval.py
```

Run the second command in the evaluation environment. Repeat for each case using a fresh output directory. `--finite-difference` checks the first NRDF gradient path, as in the original baseball run. `--reference-conditioning` and `--reference-noise` can check exact parity against compatible prior NPZ files. Generated frames, optimization diagnostics and pose metrics are written to the case output directory.

## Source and dependencies

The source comes from the completed 72-trajectory experiment. Local asset paths were moved to configuration and the archived experiment entry point was adapted to run against a supplied case directory. The published tree contains source and configuration examples. Use your own local inputs and compatible model assets to reproduce a run.

- Diffusion backbone and pipeline: [SDXL Inpainting](https://huggingface.co/diffusers/stable-diffusion-xl-1.0-inpainting-0.1) and [Diffusers](https://github.com/huggingface/diffusers).
- `runtime/aggregation_network.py` adapts [Diffusion Hyperfeatures](https://github.com/diffusion-hyperfeatures/diffusion_hyperfeatures) and adds support for a Spatial output head. The original copyright notice and [Apache 2.0 license](LICENSES/Diffusion-Hyperfeatures-Apache-2.0.txt) are included.
- Pose inference uses an external [HybrIK](https://github.com/jeffffffli/HybrIK) checkout. The quaternion projection helper adapts [NRDF](https://github.com/hynann/NRDF) by He et al., CVPR 2024, and carries its [non-commercial research, education and artistic use terms](LICENSES/NRDF.txt).
