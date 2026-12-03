#!/usr/bin/env bash
set -Eeuo pipefail

sdxl=$1
pose=$2
hybrik=$3
minimum_free_mib=$4
owner_uid=$(id -u)

json() {
    printf '%s\n' "$2" > ".$1.$BASHPID.tmp"
    mv -T ".$1.$BASHPID.tmp" "$1.json"
}

if test -s complete.json; then exit 0; fi
attempt=$(date +%s%N)
stage=preflight
trap 'code=$?; json failure "{\"stage\":\"$stage\",\"attempt\":\"$attempt\",\"exit_code\":$code}"; exit "$code"' ERR
json launch "{\"pid\":$$,\"attempt\":\"$attempt\",\"experiment\":\"20261203_kn_teacher\"}"
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/xdg tmp/matplotlib
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg" HF_HOME="$HOME/.cache/huggingface"
export PYTHONPATH="$PWD/project/runtime:$PWD/project"

CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 9m "$sdxl" -u -B kn_teacher_batch.py "$PWD" preflight > reference_check.log 2>&1
CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 9m "$sdxl" -u -B test_kn_teacher_cpu.py > cpu_test.log 2>&1
grep -Fxq 'ALL PASSED' cpu_test.log
CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 9m "$sdxl" -u -B project/run_case_kp25d_oracle.py "$PWD" --preflight > kp25d_preflight.log 2>&1
CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 9m "$pose" -u -B evaluate_d0_pose2d.py --preflight > openpose_preflight.log 2>&1

wait_gpu() {
    local gpu=$1 uuid free owned deadline=$((SECONDS + 43200))
    uuid=$(timeout 20 nvidia-smi --id="$gpu" --query-gpu=uuid --format=csv,noheader)
    test -n "$uuid"
    while (( SECONDS < deadline )); do
        exec 9>>"../.kp25d_v2_gpu_$gpu.lock"
        if flock -n 9; then
            free=$(timeout 20 nvidia-smi --id="$uuid" --query-gpu=memory.free --format=csv,noheader,nounits)
            owned=$(timeout 20 nvidia-smi -q -x | timeout 20 "$sdxl" -B kp25d_v2_gpu.py "$owner_uid")
            if (( free >= minimum_free_mib )) && ! grep -Fxq "$uuid" <<< "$owned"; then
                export CUDA_VISIBLE_DEVICES="$uuid"
                return
            fi
        fi
        exec 9>&-
        sleep 60
    done
    return 124
}

worker() (
    gpu=$1
    case_path=$2
    mode=$3
    dest="outputs/stage1/${case_path//\//_}"
    stage=waiting
    trap 'code=$?; json "failure.gpu$gpu" "{\"stage\":\"$stage\",\"attempt\":\"$attempt\",\"case\":\"$case_path\",\"exit_code\":$code}"; exit "$code"' ERR
    progress() {
        stage=$1
        json "gpu$gpu" "{\"stage\":\"$stage\",\"attempt\":\"$attempt\",\"case\":\"$case_path\",\"gpu\":$gpu}"
    }

    for run_attempt in 1 2 3; do
        progress waiting
        wait_gpu "$gpu"
        progress "$mode"
        code=0
        duration=20m
        if [[ $mode == generate ]]; then duration=12h; fi
        timeout --kill-after=30s "$duration" "$sdxl" -u -B project/run_case_kn_teacher.py "$PWD" "$case_path" "$mode" || code=$?
        if (( code == 0 )); then break; fi
        if (( code != 75 || run_attempt == 3 )); then
            json "failure.gpu$gpu" "{\"stage\":\"$stage\",\"attempt\":\"$attempt\",\"case\":\"$case_path\",\"exit_code\":$code}"
            exit "$code"
        fi
        exec 9>&-
        sleep 60
    done
    if [[ $mode == read ]]; then
        progress fit
        timeout --kill-after=30s 12m "$hybrik" -u -B fit_kn_teacher.py "$PWD" "$case_path"
        progress teacher_ready
    else
        progress final_hybrik
        timeout --kill-after=30s 35m "$hybrik" -u -B kn_teacher_batch.py "$PWD" finals --case "$case_path"
        exec 9>&-
        progress openpose
        if ! test -s "$dest/pose_complete.json"; then
            CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 3h "$pose" -u -B -c '
from pathlib import Path
import sys
import evaluate_uncorrected as evaluate

evaluate.ROOT = Path(sys.argv.pop(1)).resolve()
for label, *_ in evaluate.json.loads((evaluate.ROOT / "protocol.json").read_text())["methods"]:
    evaluate.LABELS[label] = label
evaluate.main()
' "$dest"
        fi
        progress complete
    fi
)

both_cases() {
    local mode=$1 first second failed=0
    worker 0 ann_430225/lower_right_region "$mode" >> "worker.$mode.gpu0.log" 2>&1 & first=$!
    worker 1 ann_477320/arm "$mode" >> "worker.$mode.gpu1.log" 2>&1 & second=$!
    wait "$first" || failed=1
    wait "$second" || failed=1
    test "$failed" -eq 0
}

stage=teacher
both_cases read
json preflight_complete "{\"attempt\":\"$attempt\",\"models\":[\"OpenPose\",\"kp25d\",\"HybrIK\",\"NRDF\"]}"
stage=teacher_check
CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 10m "$sdxl" -u -B kn_teacher_batch.py "$PWD" teacher-check > teacher_check.log 2>&1
test -s stage_teacher_complete.json
stage=generation
both_cases generate
stage=analysis
CUDA_VISIBLE_DEVICES='' timeout --kill-after=30s 30m "$sdxl" -u -B kn_teacher_batch.py "$PWD" analyze > analysis.log 2>&1
test -s complete.json
