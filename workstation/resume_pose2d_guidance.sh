#!/usr/bin/env bash
# 12-01: run the 8 guidance trajectories on a free GPU while evaluate_pose2d.py
# (detached from the stopped launcher) keeps running; then mark the batch complete.
set -euo pipefail
sdxl=$1
pose_python=$2
gpu_index=$3
eval_pid=$4

json() {
    printf '%s\n' "$2" > ".$1.$BASHPID.tmp"
    mv -T ".$1.$BASHPID.tmp" "$1.json"
}
stage=guidance
trap 'code=$?; json failure "{\"stage\":\"$stage\",\"exit_code\":$code}"; exit "$code"' ERR
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg"
# OpenPose (controlnet_aux) needs the shared offline Hugging Face cache, not the batch-local XDG cache.
export HF_HOME="$HOME/.cache/huggingface"

exec 9>>"../.kp25d_v2_gpu_$gpu_index.lock"
flock -n 9
json running.guidance "{\"stage\":\"guidance\",\"gpu\":$gpu_index,\"driver\":\"resume_pose2d_guidance.sh\"}"
"$sdxl" -u -B guidance_pose2d.py "$PWD" --gpu "$gpu_index" --pose-python "$pose_python" > guidance.log 2>&1
test -s guidance_complete.json
exec 9>&-

stage=evaluation
while kill -0 "$eval_pid" 2>/dev/null; do sleep 60; done
test -s evaluation_complete.json
json complete '{"experiment":"20261129_readout_pose2d","new_trajectories":8,"analysis":"analysis","note":"guidance ran in parallel with evaluation via resume_pose2d_guidance.sh"}'
