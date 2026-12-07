#!/usr/bin/env bash
# Pre-run the stage1 guidance trajectories on an idle GPU while the launcher is still in offline evaluation
# (user 2026-12-07: a GPU may hold several of our tasks). Same entry point as the launcher; finished
# trajectories are skipped by the launcher later. Writes prestage1_phase.<case>.json.
#   cd <batch> && nohup bash prestage1.sh <sdxl python> <gpu index> <case> >> prestage1.<case>.log 2>&1 &
set -Eeuo pipefail
sdxl=$1
gpu=$2
case=$3
minimum=${4:-22528}
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/matplotlib tmp/xdg
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg" HF_HOME="$HOME/.cache/huggingface"
export PYTHONPATH="$PWD/project/runtime:$PWD/project:$PWD"
export POSEGUIDANCE_HOST_CONFIG="$PWD/host.json"
flat=${case%%/*}
note() { printf '%s %s\n' "$(date '+%m-%d %H:%M')" "$*"; printf '{"stage":"%s","gpu":%s,"time":"%s"}\n' "$1" "$gpu" "$(date '+%m-%d %H:%M')" > "prestage1_phase.$flat.json"; }
uuid=$(timeout 20 nvidia-smi --id="$gpu" --query-gpu=uuid --format=csv,noheader)
export CUDA_VISIBLE_DEVICES="$uuid"
for try in 1 2 3; do
    while (( $(timeout 20 nvidia-smi --id="$uuid" --query-gpu=memory.free --format=csv,noheader,nounits) < minimum )); do
        note waiting_memory; sleep 60
    done
    note running
    code=0
    timeout --kill-after=30s 8h "$sdxl" -u -B project/run_case_nocontext.py "$PWD" "$case" || code=$?
    if (( code == 0 )); then note done; exit 0; fi
    note "fail_$code"
    if (( code != 75 || try == 3 )); then exit "$code"; fi
    sleep 120
done
