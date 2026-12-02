#!/usr/bin/env bash
set -euo pipefail

sdxl=$1
pose_python=$2
hybrik_python=$3
train_min=$4
eval_min=$5
guidance_min=$6
owner_uid=$(id -u)

json() {
    printf '%s\n' "$2" > ".$1.$BASHPID.tmp"
    mv -T ".$1.$BASHPID.tmp" "$1.json"
}

stage=preflight
trap 'code=$?; json failure "{\"stage\":\"$stage\",\"exit_code\":$code}"; exit "$code"' ERR
test ! -e launch.json
json launch "{\"pid\":$$,\"experiment\":\"20261129_readout_pose2d\"}"
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/matplotlib tmp/xdg
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg"
# OpenPose (controlnet_aux) needs the shared offline Hugging Face cache, not the batch-local XDG cache.
export HF_HOME="$HOME/.cache/huggingface"

CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B test_readout_pose2d_cpu.py > cpu_test.log 2>&1
grep -Fxq 'ALL PASSED' cpu_test.log
CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B guidance_pose2d.py "$PWD" --preflight > reference_check.log 2>&1
CUDA_VISIBLE_DEVICES='' "$hybrik_python" -u -B pose2d_data.py "$PWD" > train_labels.log 2>&1
json preflight_complete '{"completed":true}'

owned_gpus() {
    nvidia-smi -q -x | "$sdxl" -B kp25d_v2_gpu.py "$owner_uid"
}

wait_gpu() {
    local task=$1 minimum=$2 available owned reserved candidate uuid free
    json "waiting.$task" "{\"stage\":\"$task\",\"minimum_free_mib\":$minimum}"
    while :; do
        available=$(nvidia-smi --query-gpu=index,uuid,memory.free --format=csv,noheader,nounits)
        owned=$(owned_gpus)
        reserved=$("$sdxl" -B pose2d_gpu.py ../readout_kp25d_20261128_175922_ws2)
        while read -r candidate uuid free; do
            [[ -n "$candidate" ]] || continue
            if (( free < minimum )) || [[ "$reserved" == all || "$candidate" == "$reserved" ]] || grep -Fxq "$uuid" <<< "$owned"; then
                continue
            fi
            # Cooperate with the running KP25D v2 launcher during both of its stages.
            exec 9>>"../.kp25d_v2_gpu_$candidate.lock"
            if ! flock -n 9; then
                exec 9>&-
                continue
            fi
            free=$(nvidia-smi --id="$uuid" --query-gpu=memory.free --format=csv,noheader,nounits)
            owned=$(owned_gpus)
            reserved=$("$sdxl" -B pose2d_gpu.py ../readout_kp25d_20261128_175922_ws2)
            if (( free < minimum )) || [[ "$reserved" == all || "$candidate" == "$reserved" ]] || grep -Fxq "$uuid" <<< "$owned"; then
                exec 9>&-
                continue
            fi
            gpu_index=$candidate
            gpu_uuid=$uuid
            json "running.$task" "{\"stage\":\"$task\",\"gpu\":$gpu_index,\"gpu_uuid\":\"$gpu_uuid\",\"free_mib\":$free}"
            mv -T "waiting.$task.json" "gpu_wait.$task.json"
            return
        done < <(awk -F, '{gsub(/ /, "", $2); print $1+0, $2, $3+0}' <<< "$available" | sort -k3,3nr)
        sleep 60
    done
}

train() (
    set -E
    variant=$1
    trap 'code=$?; json "failure.$variant" "{\"stage\":\"training.$variant\",\"exit_code\":$code}"; exit "$code"' ERR
    wait_gpu "training.$variant" "$train_min"
    CUDA_VISIBLE_DEVICES="$gpu_uuid" "$sdxl" -u -B project/train_readout_pose2d.py "$PWD" "$variant" > "training.$variant.log" 2>&1
    test -s "$variant/complete.json"
)

stage=training
train P2b & p2b=$!
train P2f & p2f=$!
failed=0
wait "$p2b" || failed=1
wait "$p2f" || failed=1
test "$failed" -eq 0

stage=evaluation
CUDA_VISIBLE_DEVICES='' "$hybrik_python" -u -B pose2d_data.py "$PWD" --test > test_labels.log 2>&1
wait_gpu "$stage" "$eval_min"
CUDA_VISIBLE_DEVICES="$gpu_uuid" "$sdxl" -u -B evaluate_pose2d.py "$PWD" > evaluation.log 2>&1
test -s evaluation_complete.json
exec 9>&-

stage=guidance
wait_gpu "$stage" "$guidance_min"
CUDA_VISIBLE_DEVICES="$gpu_uuid" "$sdxl" -u -B guidance_pose2d.py "$PWD" --gpu "$gpu_index" --pose-python "$pose_python" > guidance.log 2>&1
test -s guidance_complete.json
exec 9>&-
json complete '{"experiment":"20261129_readout_pose2d","new_trajectories":8,"analysis":"analysis"}'
