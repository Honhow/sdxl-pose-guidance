param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('^readout_pose2d_[0-9]{8}_[0-9]{6}_ws2$')]
    [string]$Batch = ('readout_pose2d_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1124\depth_direct_20261124_043002_ws2',
    [ValidateRange(1024,28610)][int]$TrainMinFreeMiB = 20480,
    [ValidateRange(1024,28610)][int]$EvalMinFreeMiB = 22528,
    [ValidateRange(1024,28610)][int]$GuidanceMinFreeMiB = 24576
)

$ErrorActionPreference = 'Stop'
if ($PackageOnly -and $Launch) { throw '-PackageOnly and -Launch are mutually exclusive' }
$Root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
foreach ($Path in $Root,$ReferenceRoot) {
    if ([IO.Path]::GetPathRoot($Path) -ne 'D:\') { throw "Local files must be on D: $Path" }
}
$Scratch = Join-Path $Root 'agent/tmp'
$env:TEMP = $Scratch
$env:TMP = $Scratch
$Staging = Join-Path $Scratch $Batch
$Archive = Join-Path $Scratch ($Batch + '.tgz')
$Utf8 = [Text.UTF8Encoding]::new($false)

function Read-Json([string]$Path) {
    Get-Content -LiteralPath $Path -Encoding UTF8 -Raw | ConvertFrom-Json
}
function Write-Json([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 12) + "`n", $Utf8)
}

$CasesFile = Join-Path $Root 'inputs/readout-pose2d/cases.json'
$Cases = Read-Json $CasesFile
$Prior = Read-Json (Join-Path $ReferenceRoot 'cases.json')
if ((Split-Path -Leaf $ReferenceRoot) -ne $Cases.reference_batch -or
    $Prior.baseline_provenance -ne $Cases.baseline_provenance -or
    $Prior.t4a_provenance -ne $Cases.t4a_provenance) { throw 'Unexpected T4a or B0 archive' }
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) {
    throw "Local package already exists: $Batch"
}

New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $Root 'project') -Destination $Staging
Copy-Item -LiteralPath $CasesFile -Destination (Join-Path $Staging 'cases.json')
Copy-Item -LiteralPath (Join-Path $Root 'inputs/readout-kp25d/source_ws2.json') -Destination (Join-Path $Staging 'source.json')
Copy-Item -LiteralPath (Join-Path $Root 'inputs/readout-bone3d/eft_ws2.json') -Destination (Join-Path $Staging 'eft_paths.json')
$HostConfig = Read-Json (Join-Path $Root 'inputs/t4/host_ws2.json')
$HostConfig.environment | Add-Member -NotePropertyName POSEGUIDANCE_HOST_ALIAS -NotePropertyValue 'ws2auto'
Write-Json (Join-Path $Staging 'host.json') $HostConfig
foreach ($File in 'bone3d_eft.py','prepare_bone3d_data.py','kp25d_data.py','kp25d_v2_data.py','kp25d_v2_gpu.py',
    'evaluate_bone3d.py','evaluate_kp25d.py','evaluate_kp25d_v2.py','probe_readout_skeleton.py',
    'pose2d_data.py','pose2d_gpu.py','evaluate_pose2d.py','evaluate_pose2d_case.py','guidance_pose2d.py',
    'analyze_dose.py','analyze_t4.py','analyze_hidden_nrdf.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
    'evaluate_uncorrected.py','test_readout_pose2d_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'status_pose2d.py') -Destination (Join-Path $Staging 'status_remote.py')
$Launcher = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'launch_pose2d.sh')
[IO.File]::WriteAllText((Join-Path $Staging 'launch_pose2d.sh'), $Launcher.Replace([string][char]13, ''), $Utf8)
Copy-Item -LiteralPath (Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
New-Item -ItemType Directory -Path (Join-Path $Staging 'source_pose') | Out-Null
foreach ($Case in $Cases.cases) {
    $Flat = $Case.Replace('/', '_')
    foreach ($Relative in "cases/$Case","reference_b0/$Flat","reference_t4a/$Flat") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $SourcePose = Join-Path $ReferenceRoot ('source_pose/' + $Case.Split('/')[0] + '.json')
    if (Test-Path -LiteralPath $SourcePose) {
        Copy-Item -LiteralPath $SourcePose -Destination (Join-Path $Staging 'source_pose')
    }
}
if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$Paths = Read-Json (Join-Path $Staging 'source.json')
$SdxlPython = $HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'
$PosePython = $HostConfig.paths.conda_envs + '/readout/bin/python'
$HybrikPython = $HostConfig.paths.conda_envs + '/hybrik/bin/python'
$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
& $Tar --exclude='__pycache__' -czf $Archive -C $Staging .
if ($LASTEXITCODE -ne 0) { throw 'Could not archive the Pose2D batch' }
$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
& $Ssh @SshOptions $HostAlias "$StorageCheck && test -f '$($Paths.source_batch)/complete.json' && mkdir '$RemoteRoot'"
if ($LASTEXITCODE -ne 0) { throw 'Remote volume or pinned source unavailable, or batch already exists' }
& $Scp @SshOptions $Archive ($HostAlias + ':' + $RemoteRoot + '/code.tgz')
if ($LASTEXITCODE -ne 0) { throw 'Pose2D upload failed' }
& $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && tar xzf code.tgz"
if ($LASTEXITCODE -ne 0) { throw 'Pose2D extract failed' }
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze='';
    deployed_at=(Get-Date).ToString('o')}
Write-Json (Join-Path $Root 'agent/experiments/20261129_readout_pose2d/deploy.json') $Receipt
if ($Launch) {
    $Command = "cd '$RemoteRoot' && (nohup flock -n launch.lock bash '$RemoteRoot/launch_pose2d.sh' '$SdxlPython' '$PosePython' '$HybrikPython' $TrainMinFreeMiB $EvalMinFreeMiB $GuidanceMinFreeMiB >> launcher.log 2>&1 < /dev/null &)"
    & $Ssh @SshOptions $HostAlias $Command
    if ($LASTEXITCODE -ne 0) { throw "Could not start $RemoteRoot/launch_pose2d.sh" }
}
Write-Host "Remote batch: $RemoteRoot"
