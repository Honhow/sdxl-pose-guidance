#!/usr/bin/env bash
set -Eeuo pipefail

sdxl=$1
pose_python=$2
minimum_free_mib=$3
owner_uid=$(id -u)

json() {
    printf '%s\n' "$2" > ".$1.$BASHPID.tmp"
    mv -T ".$1.$BASHPID.tmp" "$1.json"
}

test ! -e launch.json
stage=preflight
trap 'code=$?; json failure "{\"stage\":\"$stage\",\"exit_code\":$code}"; exit "$code"' ERR
json launch "{\"pid\":$$,\"experiment\":\"20261202_d0_pose2d_add1\",\"revision\":2}"
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/matplotlib tmp/xdg
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg" HF_HOME="$HOME/.cache/huggingface"

CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B sx_pose2d.py "$PWD" --preflight > reference_check.log 2>&1
CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B test_sx_pose2d_cpu.py --teachers "$PWD/targets" > cpu_test.log 2>&1
grep -Fxq 'ALL PASSED' cpu_test.log
CUDA_VISIBLE_DEVICES='' "$pose_python" -u -B evaluate_d0_pose2d.py --preflight > openpose_preflight.log 2>&1
json preflight_complete '{"completed":true}'

wait_gpu() {
    local gpu=$1 uuid free owned
    uuid=$(nvidia-smi --id="$gpu" --query-gpu=uuid --format=csv,noheader)
    test -n "$uuid"
    while :; do
        # Same per-GPU lease and free-memory threshold as D0.
        exec 9>>"../.kp25d_v2_gpu_$gpu.lock"
        if flock -n 9; then
            free=$(nvidia-smi --id="$uuid" --query-gpu=memory.free --format=csv,noheader,nounits)
            owned=$(nvidia-smi -q -x | "$sdxl" -B kp25d_v2_gpu.py "$owner_uid")
            if (( free >= minimum_free_mib )) && ! grep -Fxq "$uuid" <<< "$owned"; then
                return
            fi
        fi
        exec 9>&-
        sleep 60
    done
}

worker() (
    gpu=$1
    case_path=$2
    experiment_phase=$3
    phase=waiting
    trap 'code=$?; json "failure.gpu$gpu" "{\"stage\":\"$phase\",\"phase\":\"$experiment_phase\",\"gpu\":$gpu,\"case\":\"$case_path\",\"exit_code\":$code}"; exit "$code"' ERR
    while :; do
        phase=waiting
        json "gpu$gpu" "{\"stage\":\"$phase\",\"phase\":\"$experiment_phase\",\"case\":\"$case_path\",\"gpu\":$gpu,\"minimum_free_mib\":$minimum_free_mib}"
        wait_gpu "$gpu"
        phase=generation
        json "gpu$gpu" "{\"stage\":\"$phase\",\"phase\":\"$experiment_phase\",\"case\":\"$case_path\",\"gpu\":$gpu}"
        code=0
        "$sdxl" -u -B sx_pose2d.py "$PWD" --phase "$experiment_phase" --case "$case_path" --gpu "$gpu" --pose-python "$pose_python" || code=$?
        exec 9>&-
        if (( code == 0 )); then break; fi
        if (( code != 75 )); then
            json "failure.gpu$gpu" "{\"stage\":\"$phase\",\"phase\":\"$experiment_phase\",\"gpu\":$gpu,\"case\":\"$case_path\",\"exit_code\":$code}"
            exit "$code"
        fi
        phase=waiting
        json "gpu$gpu" "{\"stage\":\"$phase\",\"phase\":\"$experiment_phase\",\"case\":\"$case_path\",\"gpu\":$gpu,\"reason\":\"GPU memory retry\"}"
        sleep 60
    done
    phase=openpose
    json "gpu$gpu" "{\"stage\":\"$phase\",\"phase\":\"$experiment_phase\",\"case\":\"$case_path\",\"gpu\":$gpu}"
    CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B sx_pose2d.py "$PWD" --phase "$experiment_phase" --case "$case_path" --evaluate --pose-python "$pose_python"
    json "gpu$gpu" "{\"stage\":\"complete\",\"phase\":\"$experiment_phase\",\"case\":\"$case_path\",\"gpu\":$gpu}"
)

for experiment_phase in t4a d0 sx idea2; do
    stage="$experiment_phase/workers"
    worker 0 ann_430225/lower_right_region "$experiment_phase" > "worker.$experiment_phase.gpu0.log" 2>&1 & first=$!
    worker 1 ann_477320/arm "$experiment_phase" > "worker.$experiment_phase.gpu1.log" 2>&1 & second=$!
    failed=0
    wait "$first" || failed=1
    wait "$second" || failed=1
    test "$failed" -eq 0
    stage="$experiment_phase/analysis"
    CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B sx_pose2d.py "$PWD" --phase "$experiment_phase" --analyze > "analysis.$experiment_phase.log" 2>&1
    test -s "stage_${experiment_phase}_complete.json"
done
json complete '{"experiment":"20261202_d0_pose2d_add1","revision":2,"new_trajectories":88,"reused_trajectories":36,"analysis":"analysis/index.html"}'
