#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")"
test ! -e launch.json
sdxl=$1
requested_gpu=$2
eval_min_free=$3

json() {
    printf '%s\n' "$2" > ".$1.$$"
    mv -T ".$1.$$" "$1.json"
}

stage=startup
trap 'code=$?; json failure "{\"stage\":\"$stage\",\"exit_code\":$code}"; exit "$code"' ERR
trap 'json failure "{\"stage\":\"$stage\",\"signal\":\"terminated\"}"; exit 143' TERM INT
json launch "{\"pid\":$$,\"experiment\":\"20261129_readout_kp25d_v2\"}"
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/matplotlib tmp/xdg
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda"
export MPLCONFIGDIR="$PWD/tmp/matplotlib" XDG_CACHE_HOME="$PWD/tmp/xdg"
[[ "$requested_gpu" == -1 || "$requested_gpu" =~ ^(0|[1-9][0-9]?)$ ]]
[[ "$eval_min_free" =~ ^[0-9]+$ ]]
owner_uid=$(id -u haohong)
stage=preflight
CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B test_readout_kp25d_v2_cpu.py > cpu_test.log 2>&1
grep -Fxq 'ALL PASSED' cpu_test.log
stage=data_reuse
CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B kp25d_data.py "$PWD" > data_reuse.log 2>&1

declare -A train_min=() last_oom_free=() last_oom_at=()
owned_gpus() {
    nvidia-smi -q -x | "$sdxl" -B kp25d_v2_gpu.py "$owner_uid"
}

wait_gpu() {
    local available busy active gpu_id gpu_uuid free min code probe_log
    # This screening floor covers the CUDA context and model weights. The
    # successful full FP16 probe supplies the actual training threshold.
    local probe_floor=7168
    json waiting "{\"stage\":\"$stage\",\"requested_gpu\":$requested_gpu,\"excluded_owner\":\"haohong\"}"
    while :; do
        available=$(nvidia-smi --query-gpu=index,uuid,memory.free --format=csv,noheader,nounits)
        busy=$(owned_gpus)
        while read -r gpu_id gpu_uuid free; do
            [[ -n "$gpu_id" ]] || continue
            if grep -Fxq "$gpu_uuid" <<< "$busy"; then
                continue
            fi
            if [[ "$stage" == training ]]; then
                min=$probe_floor
                if [[ -v "train_min[$gpu_id]" ]]; then
                    min=$(( train_min[gpu_id] ))
                elif [[ -v "last_oom_free[$gpu_id]" ]] && (( SECONDS - last_oom_at[gpu_id] < 600 )); then
                    min=$(( last_oom_free[gpu_id] + 1 ))
                fi
            else
                min=$eval_min_free
            fi
            (( free >= min )) || continue
            exec 9>"../.kp25d_v2_gpu_$gpu_id.lock"
            if ! flock -n 9; then
                exec 9>&-
                continue
            fi
            # Recheck both conditions after taking the lock.
            free=$(nvidia-smi --id="$gpu_uuid" --query-gpu=memory.free --format=csv,noheader,nounits)
            active=$(owned_gpus)
            if (( free < min )) || grep -Fxq "$gpu_uuid" <<< "$active"; then
                exec 9>&-
                continue
            fi
            if [[ "$stage" == training && ! -v "train_min[$gpu_id]" ]]; then
                probe_log="training_memory_gpu$gpu_id.log"
                printf 'PROBE GPU %s %s free_mib=%s\n' "$gpu_id" "$gpu_uuid" "$free" >> "$probe_log"
                if CUDA_VISIBLE_DEVICES="$gpu_uuid" "$sdxl" -u -B project/train_readout_kp25d_v2.py "$PWD" --probe \
                        >> "$probe_log" 2>&1; then
                    min=$(awk '$1=="FP16_MIN_FREE_MIB" { min=$2 } END {print min}' "$probe_log")
                    [[ "$min" =~ ^[0-9]+$ ]]
                    train_min[$gpu_id]=$min
                else
                    code=$?
                    if (( code != 75 )); then
                        return "$code"
                    fi
                    last_oom_free[$gpu_id]=$free
                    last_oom_at[$gpu_id]=$SECONDS
                    exec 9>&-
                    continue
                fi
                free=$(nvidia-smi --id="$gpu_uuid" --query-gpu=memory.free --format=csv,noheader,nounits)
                active=$(owned_gpus)
                if (( free < min )) || grep -Fxq "$gpu_uuid" <<< "$active"; then
                    exec 9>&-
                    continue
                fi
            fi
            gpu=$gpu_uuid
            mv -T waiting.json "$stage.gpu_wait.json"
            json running "{\"stage\":\"$stage\",\"gpu\":$gpu_id,\"gpu_uuid\":\"$gpu_uuid\",\"free_mib\":$free,\"minimum_free_mib\":$min}"
            return
        done < <(awk -F, -v pick="$requested_gpu" '
            pick<0 || $1+0==pick {print $1+0, $2, $3+0}' <<< "$available" |
            sort -k3,3nr)
        sleep 60
    done
}

stage=training
wait_gpu
CUDA_VISIBLE_DEVICES="$gpu" "$sdxl" -u -B project/train_readout_kp25d_v2.py "$PWD" > training.log 2>&1
json training_complete '{"completed":true}'
exec 9>&-
stage=evaluation
wait_gpu
CUDA_VISIBLE_DEVICES="$gpu" "$sdxl" -u -B evaluate_kp25d_v2.py "$PWD" > evaluation.log 2>&1
exec 9>&-
json complete '{"experiment":"20261129_readout_kp25d_v2","analysis":"analysis"}'
