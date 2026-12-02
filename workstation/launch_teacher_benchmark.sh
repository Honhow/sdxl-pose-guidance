#!/usr/bin/env bash
set -Eeuo pipefail
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
envs=/home/haohong/miniconda3/envs
sdxl="$envs/readout_sdxl/bin/python"
eval_python="$envs/readout/bin/python"

stage=${1:-}
if [[ $stage == prepare ]]; then
    exec 9>benchmark.lock
    flock -n 9 || { echo 'Benchmark already active' >&2; exit 1; }
    exec env CUDA_VISIBLE_DEVICES='' "$eval_python" -u -B analyze_teacher_benchmark.py . --prepare-data
fi

if [[ $stage == run ]]; then
    exec 9>benchmark.lock
    flock -n 9 || { echo 'Benchmark already running' >&2; exit 1; }
    [[ -f prepare_complete.json ]] || { echo 'Run Stage prepare and review the overview first' >&2; exit 1; }
    if [[ -f complete.json ]]; then
        echo 'Benchmark already complete'
        exit 0
    fi
    mkdir -p launch_attempts
    attempt=$(mktemp -d launch_attempts/attempt.XXXXXXXX)
    nohup bash launch_teacher_benchmark.sh --run "$attempt" >"$attempt/run.log" 2>&1 </dev/null &
    pid=$!
    "$eval_python" -B - "$pid" "${attempt##*/}" <<'PY'
from pathlib import Path
import sys
from teacher_benchmark_common import write_json
write_json(Path('launch.json'), dict(pid=int(sys.argv[1]), attempt=sys.argv[2]))
PY
    echo "Started PID $pid. Log: $attempt/run.log"
    exit 0
fi

[[ $stage == --run && -f prepare_complete.json ]] || { echo 'Usage: launch_teacher_benchmark.sh prepare|run' >&2; exit 2; }
attempt=$2
trap 'rc=$?; echo "$rc" >"$attempt/failed"; exit "$rc"' ERR
echo cpu_tests >"$attempt/phase"
CUDA_VISIBLE_DEVICES='' "$eval_python" -u -B test_teacher_benchmark_cpu.py --tmp "$attempt"
"$sdxl" -u -B run_teacher_benchmark.py run . --attempt "$attempt"
echo analysis >"$attempt/phase"
CUDA_VISIBLE_DEVICES='' "$eval_python" -u -B analyze_teacher_benchmark.py .
cp analysis/summary.json "$attempt/batch_complete.json"
mv "$attempt/batch_complete.json" complete.json
