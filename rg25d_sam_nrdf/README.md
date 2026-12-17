# RG 2.5D + SAM + NRDF (current method)

RG 2.5D = 2.5D readout guidance (skeleton, depth, body probability) with a SAM 3D Body pose target and the NRDF pose prior.

Pose-guided outpainting of an occluded limb with SDXL inpainting. This folder holds the code of the current main method; the shared runtime (readout heads, engine, HybrIK service, NRDF) is in `../runtime` and the batch helpers in `../` and `coco/`.

## Pipeline

1. **Pose target from the masked image** (`teacher/`). SAM 3D Body reads the person from the image with the black occlusion box (`sam3d_read.py`). Its MHR mesh is converted to SMPL vertices (`to_smpl_mesh.py`) and an SMPL body is fitted to them (`fit_smpl.py`), which gives joint rotations, 3D joints and a 2D skeleton with a known camera.
2. **NRDF correction of the target, step 0** (`teacher/build_variants.py` for the 16 hard images, `teacher/build_rest84.py` for the other 84). Only the rotations of the occluded limb are optimised against the NRDF pose prior (`nrdf_fit.py`, rule `hg`), with the visible joints held in place. The result is the fixed pose target used for the whole generation.
3. **Guidance during generation** (`guidance/`). SDXL inpainting, Euler 20 steps, guidance at steps 1–10. Each step first applies the readout guidance **O** (`calibrate.py`, `limb_mask_o.py`): the skeleton readout is pushed towards the target, and depth plus body-probability readouts are pushed inside a body region drawn around the target skeleton (scaled to the person, extended to hands and feet). Then an **NRDF step** (`generate.py`, label `N2`): the x0 preview is decoded, read with HybrIK, and the latent is moved down the NRDF distance through the occluded-limb rotations only, inside the hole. The step size starts at min(0.02, 0.5 × the O step) and is halved up to 4 times; a step is kept only if the NRDF distance drops, the visible joints move by at most 6 px and the body probability drops by at most 0.02.
4. **Final image**: the generated hole is composited into the input and harmonised (Poisson colour blending, shape unchanged).

`gen_t5.py` runs the batch (`hg` targets, label `N2`); `gen_ws1.py` is only needed on 24 GB cards (it parks the U-Net in RAM during the NRDF decode). With `teachers/S` instead of `teachers/hg` the same scripts give the variant without step-0 correction, and label `O` gives guidance without NRDF steps.

## Evaluation

100 COCO val2017 people with a black box over one limb (`coco/`), seeds 99 / 100 / 101. The main measure is visual quality judged in blind comparisons; the 2D direction of the occluded bones against the human keypoint annotation is secondary (`coco/truth_coco100.py`, `coco/evaluate_coco100.py`). `teacher/visible_fixed_v2.py` is the offline geometric-correction (IK) ablation; set `POSEGUIDANCE_DATA` to the data folder.

Model weights (SDXL inpainting, readout heads, HybrIK, NRDF, SAM 3D Body) are not included; see `../model_manifest.json` and the upstream projects.