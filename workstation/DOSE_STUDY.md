# 剂量实验（2026-11-16）

目的：弄清 Direct NRDF 没有效果，是因为引导太弱，还是因为经过 VAE 和 HybrIK 的梯度路径有问题。

## 分组

| 组 | 引导 | 引导步 | Direct 内迭代 |
|---|---|---|---|
| C0_visible_spatial | 只做可见 Spatial（对照） | 5, 10, …, 50 | – |
| C1_direct_every5 | 可见 Spatial + Direct（现行方法） | 5, 10, …, 50 | 1 |
| C2a_direct_each_5to50 | 同 C1 | 5–50 每一步 | 1 |
| C2b_direct_each_1to50 | 同 C1 | 1–50 每一步 | 1 |
| C3_direct_every5_inner4 | 同 C1 | 5, 10, …, 50 | 4（q₃ 固定，每次都做回溯验收） |
| C4_nrdf2d_each_5to50 | NRDF 老师投影到 2D，用全身 Spatial 损失追踪 | 5–50 每一步 | – |

- 图片：网球 430225、棒球 477320、女子网球 422536、滑板 450790。seed 100 和 101。
- 其它条件和固定骨长批次相同：Euler 100 步、CFG 7.5、strength 1、黑色遮挡输入、Spatial RMS 1/s，骨长逐步估计。
- 所有组在第 5、10、…、50 步都记录 HybrIK 和 NRDF 老师。C0 只记录，不引导。如果 HybrIK 输出 `maxvals`，也一并记录关节置信度。
- 分两阶段：先对四张图跑 C0、C1、C2a，再跑 C3、C4、C2b。

## 运行

1. 先停掉 3D Readout 批次（见对话记录），否则新批次会一直排队。
2. 在 Windows PowerShell 中运行（所有本地文件都留在 D 盘）：
   `powershell -ExecutionPolicy Bypass -File D:\Abschlussarbeit\Masterarbeit\PoseGuidance\workstation\deploy_dose_study.ps1 -Launch`
3. 脚本最后会打印状态查询和汇总分析的命令。

## 显卡模式（gpu_mode.json，放在批次目录里，随时可以改）

调度器在每次分配显卡前都会重新读这个文件，改完不用重启（已经在跑的那张图不受影响，从下一张图开始生效）。

- `{"mode": "auto"}`（默认）：先尝试双卡（SDXL 一张卡要空闲 ≥ 28 GiB，HybrIK 另一张卡要空闲 ≥ 10 GiB），不行再用单卡（一张卡空闲 ≥ 43 GiB）。
- `{"mode": "dual"}`：只用双卡。
- `{"mode": "single"}`：只用单卡，SDXL 和 HybrIK 共用一张卡。
- 可以加 `"gpus": [1]` 限定只用某几张卡，例如 `{"mode": "single", "gpus": [1]}`。

排队时，`waiting.json` 会写明在等多少显存。

## 每条轨迹的图像输出（工作站：outputs/stage*/<case>/）

- `gifs/<组>_seed<种子>_full.gif` 和 `_steps040-060.gif`：每帧三栏，分别是生成图、OpenPose 骨骼（叠在可见骨骼参考上）、内部 Spatial readout。
- `gifs/<组>_seed<种子>_nrdf_teacher.gif`：每个记录步上，HybrIK 姿态（青色）和 NRDF 老师目标（红色）叠在预览图上，右侧是 readout。
- `gifs/comparison_seed100_full.gif` 和 `comparison_seed101_full.gif`：同一阶段内各组并排。
- `frames/<组>_seed<种子>/readout_000…099.png`：100 步全部的 readout 图。`inspection/` 里有逐步的图像和骨骼。

## 汇总（analyze_dose.py）

- `closer_fraction`：第 s 步的 HybrIK 姿态是否比第 s−5 步更靠近第 s−5 步的老师目标。只统计被遮挡肢体的旋转关节。参考值：固定骨长批次是 0.14–0.16。
- `openpose_turn_10_100`：被遮挡远端骨段在第 10 步和最终图上的方向差（OpenPose）。参考值：约 50°。
- `final_mask_error_diag`：最终图遮挡区关节与原图 OpenPose 的距离，按图像对角线归一化。网球 430225 没有原图骨骼，这一项为空。
- 另外还有每步的 Spatial 和 Direct 损失降幅、接受的步幅、内迭代接受次数、耗时。

## 代码改动

- `project/run_case.py`：新增 `--dose-study` 和 `--dose-groups`。
- `project/runtime/engine.py`：Direct 内迭代、只记录的探测。
- `project/runtime/hybrik_service.py`：记录 `maxvals`。
- `workstation/batch.py`：`dose_stages` 分阶段运行。
- `workstation/status_remote.py`、`workstation/evaluate_uncorrected.py`：适配新输出。
- 新增 `workstation/analyze_dose.py`、`workstation/deploy_dose_study.ps1`、`inputs/dose-study/`。

改动前的原文件在 `_backup_before_dose_study_20261116/`。
