#!/usr/bin/env bash
set -Eeuo pipefail

mode=$1
sdxl=$2
pose=$3
hybrik=$4
train_min=$5
eval_min=$6
guidance_min=$7
owner_uid=$(id -u)

json() {
    local path=$1 tmp=".$1.$BASHPID.tmp"
    printf '%s\n' "$2" > "$tmp"
    mv -T "$tmp" "$path.json"
}

attempt=$(date +%s%N)
stage=preflight
task=launcher
trap 'code=$?; json "failure.$task" "{\"stage\":\"$stage\",\"attempt\":\"$attempt\",\"exit_code\":$code}"; exit "$code"' ERR
json launch "{\"pid\":$$,\"attempt\":\"$attempt\",\"experiment\":\"20261206_readout_nocontext\",\"host\":\"$mode\"}"
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=''
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/matplotlib tmp/xdg
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg" HF_HOME="$HOME/.cache/huggingface"
export PYTHONPATH="$PWD/project/runtime:$PWD/project:$PWD"
export POSEGUIDANCE_HOST_CONFIG="$PWD/host.json"

mark() {
    stage=$1
    json "phase.$task" "{\"attempt\":\"$attempt\",\"task\":\"$task\",\"stage\":\"$stage\",\"gpu\":${gpu_index:-null}}"
}

owned_gpus() {
    timeout 20 nvidia-smi -q -x | timeout 20 "$sdxl" -B kp25d_v2_gpu.py "$owner_uid"
}

wait_gpu() {
    local minimum=$1 available owned reserved index uuid free
    mark waiting
    while :; do
        available=$(timeout 20 nvidia-smi --query-gpu=index,uuid,memory.free --format=csv,noheader,nounits)
        while read -r index uuid free; do
            [[ -n "$index" ]] || continue
            if (( free < minimum )); then continue; fi
            exec 9>>"../.kp25d_v2_gpu_$index.lock"
            if flock -n 9; then
                free=$(timeout 20 nvidia-smi --id="$uuid" --query-gpu=memory.free --format=csv,noheader,nounits)
                owned=$(owned_gpus)
                reserved=$("$sdxl" -B pose2d_gpu.py ../readout_kp25d_20261128_175922_ws2)
                if (( free >= minimum )) && [[ "$reserved" != all && "$reserved" != "$index" ]] &&
                    ! grep -Fxq "$uuid" <<< "$owned"; then
                    gpu_index=$index
                    export CUDA_VISIBLE_DEVICES="$uuid"
                    return
                fi
            fi
            exec 9>&-
        done < <(awk -F, '{gsub(/ /, "", $2); print $1+0, $2, $3+0}' <<< "$available" | sort -k3,3nr)
        sleep 60
    done
}

release_gpu() {
    exec 9>&-
    unset gpu_index
    export CUDA_VISIBLE_DEVICES=''
}

train() (
    task="training.$1"
    if test -s "$1/complete.json"; then mark complete; return; fi
    wait_gpu "$train_min"
    mark training
    "$sdxl" -u -B project/train_readout_nocontext.py "$PWD" "$1" >> "$task.log" 2>&1
    test -s "$1/complete.json"
    mark complete
)

wait_pair() {
    local failed=0
    wait "$1" || failed=1
    wait "$2" || failed=1
    test "$failed" -eq 0
}

export_training() (
    task=training_export
    mark exporting
    "$sdxl" -u -B nocontext_transfer.py "$PWD" export_training > training_export.log 2>&1
    mark complete
)

if [[ "$mode" == ws1 ]]; then
    test -s training_inputs_verified.json
    export LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu
    stage=base_snapshot
    HF_HUB_OFFLINE=0 timeout --kill-after=30s 4h "$sdxl" -u -B nocontext_transfer.py "$PWD" resolve_base >> base_snapshot.log 2>&1
    stage=training
    train S25aB & first=$!
    train S25bB & second=$!
    wait_pair "$first" "$second"
    stage=base_export
    "$sdxl" -u -B nocontext_transfer.py "$PWD" export_base
    exit 0
fi

[[ "$mode" == ws2 ]]
if test -s complete.json; then exit 0; fi
if ! test -s preflight_complete.json; then
    timeout --kill-after=30s 12m "$sdxl" -u -B test_readout_nocontext_cpu.py --batch "$PWD" > cpu_test.log 2>&1
    grep -Fxq 'ALL PASSED' cpu_test.log
    timeout --kill-after=30s 12m "$sdxl" -u -B nocontext_batch.py "$PWD" preflight > reference_check.log 2>&1
    timeout --kill-after=30s 12m "$pose" -u -B evaluate_d0_pose2d.py --preflight > openpose_preflight.log 2>&1
    json preflight_complete '{"completed":true}'
fi
export_training & export_pid=$!

stage=training
train S25aF & first=$!
train S25bF & second=$!
wait_pair "$first" "$second"
wait "$export_pid"

task=launcher
mark waiting_for_base_checkpoints
while ! test -s base_transfer_complete.json; do
    sleep 60
done

if ! test -s evaluation_complete.json; then
    task=evaluation
    wait_gpu "$eval_min"
    mark evaluation
    "$sdxl" -u -B evaluate_readout_nocontext.py "$PWD" >> evaluation.log 2>&1
    test -s evaluation_complete.json
    release_gpu
    mark complete
fi

generate() (
    local case=$1 flat=${1//\//_}
    task="guidance.$flat"
    local dest="outputs/stage1/$flat"
    local code
    for generation_attempt in 1 2 3; do
        wait_gpu "$guidance_min"
        mark generation
        code=0
        timeout --kill-after=30s 8h "$sdxl" -u -B project/run_case_nocontext.py "$PWD" "$case" || code=$?
        if (( code == 0 )); then break; fi
        if (( code != 75 || generation_attempt == 3 )); then
            json "failure.$task" "{\"stage\":\"$stage\",\"attempt\":\"$attempt\",\"exit_code\":$code}"
            exit "$code"
        fi
        release_gpu
        mark waiting
        sleep 60
    done
    test -s "$dest/complete.json"
    mark final_hybrik
    timeout --kill-after=30s 30m "$hybrik" -u -B nocontext_batch.py "$PWD" finals --case "$case"
    release_gpu
    mark openpose
    if ! test -s "$dest/pose_complete.json"; then
        timeout --kill-after=30s 4h "$pose" -u -B -c '
from pathlib import Path
import sys
import evaluate_uncorrected as evaluate

evaluate.ROOT = Path(sys.argv.pop(1)).resolve()
for label, *_ in evaluate.json.loads((evaluate.ROOT / "protocol.json").read_text())["methods"]:
    evaluate.LABELS[label] = label
evaluate.main()
' "$dest"
    fi
    mark complete
)

task=launcher
stage=guidance
generate ann_430225/lower_right_region >> guidance.ann_430225.log 2>&1 & first=$!
generate ann_477320/arm >> guidance.ann_477320.log 2>&1 & second=$!
wait_pair "$first" "$second"
stage=analysis
timeout --kill-after=30s 30m "$sdxl" -u -B nocontext_batch.py "$PWD" analyze > analysis.log 2>&1
test -s complete.json
