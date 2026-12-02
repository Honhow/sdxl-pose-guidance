# Package the v2 2.5D training and evaluation workflow for workstation2.
param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('^readout_kp25d_v2_[0-9_]+_ws2$')][string]$Batch = ('readout_kp25d_v2_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [ValidateRange(-1, 99)][int]$Gpu = -1,
    [ValidateRange(1024, 100000)][int]$EvalMinFreeMiB = 22528,
    [string]$Bone3dCsv = 'D:\Abschlussarbeit\1128\readout_bone3d_20261127_015607_ws2\analysis\coco_test_angles.csv'
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$Bone3dCsv = (Resolve-Path -LiteralPath $Bone3dCsv).Path
if ([IO.Path]::GetPathRoot($ProjectRoot) -ne 'D:\' -or [IO.Path]::GetPathRoot($Bone3dCsv) -ne 'D:\') {
    throw 'Local deployment files must be on D:'
}
if ($PackageOnly -and $Launch) { throw '-PackageOnly and -Launch are mutually exclusive' }
$Scratch = Join-Path $ProjectRoot 'agent\tmp'
$env:TEMP = $Scratch
$env:TMP = $Scratch
$Staging = Join-Path $Scratch $Batch
$Archive = Join-Path $Scratch ($Batch + '.tgz')
$SourceFile = Join-Path $ProjectRoot 'inputs/readout-kp25d/source_ws2.json'
$Source = Get-Content -Raw -Encoding UTF8 $SourceFile | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $Bone3dCsv -Algorithm SHA256).Hash -ne $Source.comparison_csv_sha256) {
    throw 'Bone3D comparison CSV differs from the pinned download'
}
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
if ($Source.source_batch -ne "$RemoteBase/readout_bone3d_20261127_015607_ws2") {
    throw 'Unexpected Bone3D source batch'
}
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) { throw "Local package exists: $Batch" }
New-Item -ItemType Directory -Path $Staging,(Join-Path $Staging 'project/runtime') | Out-Null
$Utf8 = [Text.UTF8Encoding]::new($false)
$ConfigFile = Join-Path $ProjectRoot 'inputs/t4/host_ws2.json'
$Config = Get-Content -Raw -Encoding UTF8 $ConfigFile | ConvertFrom-Json
Copy-Item -LiteralPath $ConfigFile -Destination (Join-Path $Staging 'host.json')
Copy-Item -LiteralPath $SourceFile -Destination (Join-Path $Staging 'source.json')
Copy-Item -LiteralPath $Bone3dCsv -Destination (Join-Path $Staging 'bone3d_coco_test_angles.csv')
foreach ($Name in 'bone3d_eft.py','prepare_bone3d_data.py','evaluate_bone3d.py','test_readout_bone3d_cpu.py','kp25d_data.py','evaluate_kp25d.py','test_readout_kp25d_cpu.py','kp25d_v2_data.py','kp25d_v2_gpu.py','evaluate_kp25d_v2.py','test_readout_kp25d_v2_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $Name) -Destination $Staging
}
foreach ($Name in 'train_readout_bone3d.py','train_readout_kp25d.py','train_readout_kp25d_v2.py','model_manifest.json') {
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "project/$Name") -Destination (Join-Path $Staging 'project')
}
foreach ($Name in 'readout_bone3d.py','readout_kp25d.py','readout_kp25d_v2.py','aggregation_network.py','common.py','geometry.py','model.py','hybrik_native.py','heatmap_shift.py') {
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "project/runtime/$Name") -Destination (Join-Path $Staging 'project/runtime')
}
$Status = @'
"""Expose KP25D v2 stages to remote_status.ps1 and watch_batch.ps1."""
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
    alive = str(root / 'launch_kp25d_v2.sh').encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
except (FileNotFoundError, ProcessLookupError):
    alive = False

failure, complete, running, waiting, training = map(read, ('failure', 'complete', 'running', 'waiting', 'training_progress'))
markers = [('data_reuse', 'data_reuse.json'), ('training', 'training_complete.json'), ('evaluation', 'complete.json')]
phases = [dict(case=stage, generated=int((root / marker).is_file()), evaluated=(root / marker).is_file())
          for stage, marker in markers]
state = ('complete' if complete else 'failed' if failure else
         'queued' if not launch else 'stopped' if not alive else 'queued' if waiting else 'running')
print('BATCH_STATUS ' + json.dumps(dict(checked_epoch=time.time(), state=state, pid=pid,
      generated=sum(p['generated'] for p in phases), total=len(phases), cases=phases,
      failure=failure, waiting=waiting, running=running, training=training)))
'@
$Launcher = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'launch_kp25d_v2.sh')
$SdxlPython = ([string]$Config.paths.conda_envs).TrimEnd('/') + '/readout_sdxl/bin/python'
if ($SdxlPython -notmatch '^/[A-Za-z0-9/_.-]+$') { throw 'Unexpected SDXL Python path' }
[IO.File]::WriteAllText((Join-Path $Staging 'launch_kp25d_v2.sh'), $Launcher.Replace([string][char]13, ''), $Utf8)
[IO.File]::WriteAllText((Join-Path $Staging 'status_remote.py'), $Status.Replace([string][char]13, '') + [char]10, $Utf8)
if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
& $Tar -czf $Archive -C $Staging .
if ($LASTEXITCODE -ne 0) { throw 'Could not archive the KP25D package' }
$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
& $Ssh @SshOptions $HostAlias "$StorageCheck && test -f '$($Source.source_batch)/complete.json' && mkdir '$RemoteRoot'"
if ($LASTEXITCODE -ne 0) { throw 'Remote data volume or source batch is unavailable, or the new batch already exists' }
& $Scp @SshOptions $Archive ($HostAlias + ':' + $RemoteRoot + '/code.tgz')
if ($LASTEXITCODE -ne 0) { throw 'Upload failed' }
& $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && tar xzf code.tgz"
if ($LASTEXITCODE -ne 0) { throw 'Remote extract failed' }
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze='';deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent/experiments/20261129_readout_kp25d_v2/deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
if ($Launch) {
    $RemoteCommand = "cd '$RemoteRoot' && (nohup flock -n launch.lock bash '$RemoteRoot/launch_kp25d_v2.sh' '$SdxlPython' $Gpu $EvalMinFreeMiB >> launcher.log 2>&1 < /dev/null &)"
    & $Ssh @SshOptions $HostAlias $RemoteCommand
    if ($LASTEXITCODE -ne 0) { throw "Could not start $RemoteRoot/launch_kp25d_v2.sh" }
}
Write-Host "Remote batch: $RemoteRoot"
