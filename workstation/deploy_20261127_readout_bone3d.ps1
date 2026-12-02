# Package the MPII/LSPet EFT training and COCO EFT evaluation workflow for workstation2.
param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('^readout_bone3d_[0-9_]+_ws2$')][string]$Batch = ('readout_bone3d_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [ValidateRange(-1, 99)][int]$Gpu = -1,
    [ValidateRange(1024, 100000)][int]$MinFreeMiB = 22528
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
if ([IO.Path]::GetPathRoot($ProjectRoot) -ne 'D:\') { throw 'Local deployment staging must be on D:' }
if ($PackageOnly -and $Launch) { throw '-PackageOnly and -Launch are mutually exclusive' }
$Scratch = Join-Path $ProjectRoot 'agent\tmp'
$Staging = Join-Path $Scratch $Batch
$Archive = Join-Path $Scratch ($Batch + '.tgz')
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) { throw "Local package exists: $Batch" }
New-Item -ItemType Directory -Path $Staging,(Join-Path $Staging 'project/runtime') | Out-Null
$env:TEMP = $Scratch
$env:TMP = $Scratch
$Utf8 = [Text.UTF8Encoding]::new($false)
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$ConfigFile = Join-Path $ProjectRoot 'inputs/t4/host_ws2.json'
$Config = Get-Content -Raw -Encoding UTF8 $ConfigFile | ConvertFrom-Json
$DataConfig = Get-Content -Raw -Encoding UTF8 (Join-Path $ProjectRoot 'inputs/readout-bone3d/eft_ws2.json') | ConvertFrom-Json
if ($DataConfig.datasets_root -notmatch '^/mnt/seagate10tb/[A-Za-z0-9_/.-]+$') {
    throw 'EFT dataset root must be a path on /mnt/seagate10tb'
}
$Config | Add-Member -NotePropertyName bone3d_data -NotePropertyValue $DataConfig
[IO.File]::WriteAllText((Join-Path $Staging 'host.json'), ($Config | ConvertTo-Json -Depth 12), $Utf8)
foreach ($Name in 'bone3d_eft.py','prepare_bone3d_data.py','evaluate_bone3d.py','test_readout_bone3d_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $Name) -Destination $Staging
}
foreach ($Name in 'train_readout_bone3d.py','model_manifest.json') {
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "project/$Name") -Destination (Join-Path $Staging 'project')
}
foreach ($Name in 'readout_bone3d.py','aggregation_network.py','common.py','geometry.py','model.py','hybrik_native.py','heatmap_shift.py') {
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "project/runtime/$Name") -Destination (Join-Path $Staging 'project/runtime')
}
foreach ($Case in 'ann_430225/lower_right_region','ann_477320/arm','ann_422536/arm') {
    $From = Join-Path $ProjectRoot "inputs/fixed-shape/cases/$Case"
    $To = Join-Path $Staging "cases/$Case"
    New-Item -ItemType Directory -Path (Join-Path $To 'inputs') | Out-Null
    Copy-Item -LiteralPath (Join-Path $From 'reference.json') -Destination $To
    foreach ($Name in 'available_rgb.png','mask.png') {
        Copy-Item -LiteralPath (Join-Path $From "inputs/$Name") -Destination (Join-Path $To 'inputs')
    }
}
$Status = @'
"""Expose the offline pipeline through remote_status.ps1 and watch_batch.ps1."""
import json
from pathlib import Path
import sys
import time

root = Path(sys.argv[1]).resolve()
def read(name):
    path = root / (name + '.json')
    return json.loads(path.read_text()) if path.is_file() else None

launch = read('launch') or {}
pid = launch.get('pid')
try:
    alive = str(root / 'launch_bone3d.sh').encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
except (FileNotFoundError, ProcessLookupError):
    alive = False

failure, complete, running, waiting, training = map(read, ('failure', 'complete', 'running', 'waiting', 'training_progress'))
markers = [('labeling', 'data.json'), ('training', 'training_complete.json'), ('evaluation', 'complete.json')]
phases = [dict(case=stage, generated=int((root / marker).is_file()), evaluated=(root / marker).is_file())
          for stage, marker in markers]
state = ('complete' if complete else 'failed' if failure else
         'queued' if not launch else 'stopped' if not alive else 'queued' if waiting else 'running')
print('BATCH_STATUS ' + json.dumps(dict(checked_epoch=time.time(), state=state, pid=pid,
      generated=sum(p['generated'] for p in phases), total=len(phases), cases=phases,
      failure=failure, waiting=waiting, running=running, training=training)))
'@
$Launcher = @'
#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")"
test ! -e launch.json
json() {
    printf '%s\n' "$2" > ".$1.$$"
    mv -T ".$1.$$" "$1.json"
}
stage=startup
trap 'code=$?; json failure "{\"stage\":\"$stage\",\"exit_code\":$code}"; exit "$code"' ERR
trap 'json failure "{\"stage\":\"$stage\",\"signal\":\"terminated\"}"; exit 143' TERM INT
json launch "{\"pid\":$$,\"experiment\":\"20261127_readout_bone3d\"}"
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p tmp/cuda tmp/matplotlib
export TMPDIR="$PWD/tmp" TMP="$PWD/tmp" TEMP="$PWD/tmp" CUDA_CACHE_PATH="$PWD/tmp/cuda" MPLCONFIGDIR="$PWD/tmp/matplotlib"
sdxl='__CONDA__/readout_sdxl/bin/python'
hybrik='__CONDA__/hybrik/bin/python'
stage=preflight
CUDA_VISIBLE_DEVICES='' "$sdxl" -u -B test_readout_bone3d_cpu.py > cpu_test.log 2>&1
grep -Fxq 'ALL PASSED' cpu_test.log
stage=downloads
fetch_log='__DATASETS__/fetch.log'
json waiting '{"stage":"downloads","dataset":"EFT/MPII/LSPet"}'
until [[ -s "$fetch_log" && "$(tail -n 1 "$fetch_log")" =~ (^|[[:space:]])done[[:space:]]*$ ]]; do
    sleep 60
done
mv -T waiting.json downloads.finished.json
wait_gpu() {
    local minimum="$1" available
    json waiting "{\"stage\":\"$stage\",\"minimum_free_mib\":$minimum,\"requested_gpu\":__GPU__}"
    while :; do
        available=$(nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits)
        gpu=$(awk -F, -v min="$minimum" -v pick=__GPU__ '
            $2+0>=min && (pick<0 || $1+0==pick) && $2+0>best {gpu=$1+0; best=$2+0}
            END {if (best>0) print gpu}' <<< "$available")
        if [[ -n "$gpu" ]]; then break; fi
        sleep 60
    done
    mv -T waiting.json "$stage.gpu_wait.json"
    json running "{\"stage\":\"$stage\",\"gpu\":$gpu}"
}
stage=labeling
wait_gpu 3072
CUDA_VISIBLE_DEVICES="$gpu" "$hybrik" -u -B prepare_bone3d_data.py "$PWD" > labeling.log 2>&1
stage=training
wait_gpu __MIN_FREE__
CUDA_VISIBLE_DEVICES="$gpu" "$sdxl" -u -B project/train_readout_bone3d.py "$PWD" > training.log 2>&1
json training_complete '{"completed":true}'
stage=evaluation
wait_gpu __MIN_FREE__
CUDA_VISIBLE_DEVICES="$gpu" "$sdxl" -u -B evaluate_bone3d.py "$PWD" > evaluation.log 2>&1
json complete '{"experiment":"20261127_readout_bone3d","analysis":"analysis"}'
'@
$Launcher = $Launcher.Replace('__CONDA__', [string]$Config.paths.conda_envs).Replace('__DATASETS__', [string]$DataConfig.datasets_root).Replace('__GPU__', "$Gpu").Replace('__MIN_FREE__', "$MinFreeMiB")
[IO.File]::WriteAllText((Join-Path $Staging 'launch_bone3d.sh'), $Launcher.Replace("`r`n","`n") + "`n", $Utf8)
[IO.File]::WriteAllText((Join-Path $Staging 'status_remote.py'), $Status.Replace("`r`n","`n") + "`n", $Utf8)
if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
& $Tar -czf $Archive -C $Staging .
if ($LASTEXITCODE -ne 0) { throw 'Could not archive the Bone3D package' }
$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
& $Ssh @SshOptions $HostAlias "$StorageCheck && mkdir -p '$RemoteBase' && mkdir '$RemoteRoot'"
if ($LASTEXITCODE -ne 0) { throw 'Remote data volume is unavailable, batch exists, or directory creation failed' }
& $Scp @SshOptions $Archive ($HostAlias + ':' + $RemoteRoot + '/code.tgz')
if ($LASTEXITCODE -ne 0) { throw 'Upload failed' }
& $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && tar xzf code.tgz"
if ($LASTEXITCODE -ne 0) { throw 'Remote extract failed' }
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze='';deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent/experiments/20261127_readout_bone3d/deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
if ($Launch) {
    $RemoteCommand = "cd '$RemoteRoot' && (nohup flock -n launch.lock bash '$RemoteRoot/launch_bone3d.sh' >> launcher.log 2>&1 < /dev/null &)"
    & $Ssh @SshOptions $HostAlias $RemoteCommand
    if ($LASTEXITCODE -ne 0) { throw "Could not start $RemoteRoot/launch_bone3d.sh" }
}
Write-Host "Remote batch: $RemoteRoot"
