param(
    [ValidateSet('ws1auto','ws2auto')][string]$HostAlias = 'ws1auto',
    [string]$Batch = '',
    [string]$DepthRoot = 'D:\Abschlussarbeit\1123\depth_readout_20261122_220054_ws1',
    [string]$RobustRoot = 'D:\Abschlussarbeit\1120\robust_hybrik_20261120_024726_ws1',
    [string]$BaselineRoot = 'D:\Abschlussarbeit\1118\ws1_frozen_rerun_20261118_152243',
    [switch]$Launch,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
$HostAlias = $HostAlias.ToLowerInvariant()
$HostId = $HostAlias.Substring(0, 3)
if (-not $Batch) { $Batch = 'depth_direct_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + "_$HostId" }
if ($Batch -notmatch "^depth_direct_[0-9]{8}_[0-9]{6}_${HostId}$") { throw "Depth/Direct batch name must end in _$HostId" }
if ($PackageOnly -and $Launch) { throw 'Choose -PackageOnly or -Launch' }
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$DepthRoot = (Resolve-Path -LiteralPath $DepthRoot).Path
$RobustRoot = (Resolve-Path -LiteralPath $RobustRoot).Path
$BaselineRoot = (Resolve-Path -LiteralPath $BaselineRoot).Path
foreach ($LocalPath in $ProjectRoot,$DepthRoot,$RobustRoot,$BaselineRoot) {
    if ([IO.Path]::GetPathRoot($LocalPath) -ne 'D:\') { throw "Local paths must be on D: $LocalPath" }
}
$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$Utf8 = [Text.UTF8Encoding]::new($false)
$RemoteBase = if ($HostId -eq 'ws2') {
    '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
} else {
    '/home/haohong/pg_experiments/sdxl_hybrik_action6_s1_black_wider_v1'
}
$RemoteRoot = "$RemoteBase/$Batch"
$InputRoot = Join-Path $ProjectRoot 'inputs\depth-direct'
$ManifestPath = Join-Path $InputRoot 'cases.json'
$HostConfigPath = if ($HostId -eq 'ws2') { Join-Path $InputRoot 'host_ws2.json' } else { Join-Path $InputRoot 'host.json' }
$Manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$HostConfig = Get-Content -Raw -Encoding UTF8 $HostConfigPath | ConvertFrom-Json
if ((Split-Path -Leaf $DepthRoot) -ne $Manifest.z1n_reference_batch -or
    (Split-Path -Leaf $RobustRoot) -ne $Manifest.robust_reference_batch -or
    (Split-Path -Leaf $BaselineRoot) -ne $Manifest.baseline_provenance -or
    $HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias) {
    throw 'Unexpected batch provenance or host'
}

function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}

function Copy-ReferenceRuns([string]$SourceDir, [string]$DestDir, [string[]]$Labels) {
    New-Item -ItemType Directory -Path (Join-Path $DestDir 'package') | Out-Null
    Copy-Item -LiteralPath (Join-Path $SourceDir 'protocol.json'),(Join-Path $SourceDir 'pose_complete.json') -Destination $DestDir
    Copy-Item -Recurse -LiteralPath (Join-Path $SourceDir 'package\inputs') -Destination (Join-Path $DestDir 'package')
    foreach ($Label in $Labels) {
        foreach ($Seed in 100,101) {
            $Tag = "${Label}_seed$Seed"
            $RunDest = Join-Path $DestDir "runs\$Tag"
            $ObsDest = Join-Path $DestDir "observations\$Tag"
            New-Item -ItemType Directory -Path $RunDest,$ObsDest | Out-Null
            Copy-Item -LiteralPath (Join-Path $SourceDir "runs\$Tag\complete.json"),
                (Join-Path $SourceDir "runs\$Tag\final_composited.png") -Destination $RunDest
            Copy-Item -Path (Join-Path $SourceDir "observations\$Tag\*.json"),
                (Join-Path $SourceDir "observations\$Tag\*.npz") -Destination $ObsDest
        }
    }
}

$DeployDir = if ($PackageOnly) { $env:TEMP } else { Join-Path $ProjectRoot 'deploy' }
$Staging = Join-Path $DeployDir $Batch
if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $ProjectRoot 'project') -Destination $Staging
foreach ($File in 'batch.py','status_remote.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
    'analyze_t4.py','analyze_dose.py','analyze_robust_hybrik.py','analyze_depth_readout.py','analyze_official_rg.py',
    'analyze_depth_direct.py','probe_readout_skeleton.py','evaluate_uncorrected.py','test_depth_direct_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath $ManifestPath,(Join-Path $DepthRoot 'text_conditions.npz') -Destination $Staging
Copy-Item -LiteralPath $HostConfigPath -Destination (Join-Path $Staging 'host.json')
Copy-Item -Recurse -LiteralPath (Join-Path $DepthRoot 'source_pose') -Destination $Staging
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), '{"mode":"auto"}' + "`n", $Utf8)

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat","targets\$CasePath") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $DepthRoot $Relative) -Destination $Parent
    }
    Copy-Item -LiteralPath (Join-Path $RobustRoot "targets\$CasePath\consensus_hybrik.json") -Destination (Join-Path $Staging "reference_t4a\$Flat")
    # The compact B0 archive contains only the first four prefix images.
    foreach ($Seed in 100,101) {
        $Tag = "B0_sdxl_baseline_seed$Seed"
        $Prefix = Join-Path $Staging "reference_b0\$Flat\frames\$Tag"
        $Fifth = Join-Path $BaselineRoot "outputs\stage1\$Flat\frames\$Tag\raw_004.png"
        $FrameManifest = Get-Content -Raw -Encoding UTF8 (Join-Path $Prefix 'manifest.json') | ConvertFrom-Json
        if ((Get-FileHash -LiteralPath $Fifth -Algorithm SHA256).Hash -ne $FrameManifest[4].raw_sha256) {
            throw "B0 fifth preview differs from archive: $Fifth"
        }
        Copy-Item -LiteralPath $Fifth -Destination $Prefix
    }
    Copy-ReferenceRuns (Join-Path $DepthRoot "outputs\stage1\$Flat") (Join-Path $Staging "reference_z1n\$Flat") @('Z1n_pose_depth_norm')
    Copy-ReferenceRuns (Join-Path $RobustRoot "outputs\stage1\$Flat") (Join-Path $Staging "reference_d0_h3\$Flat") @('D0_t4a_direct','H3_t4a_moving_nrdf')
    $DepthChecks = Join-Path $Staging "reference_z1n\$Flat\depth_checks"
    New-Item -ItemType Directory -Path $DepthChecks | Out-Null
    foreach ($Seed in 100,101) {
        Copy-Item -LiteralPath (Join-Path $DepthRoot "outputs\stage1\$Flat\depth_checks\seed$Seed.npz") -Destination $DepthChecks
    }
}

$EnvironmentArguments = foreach ($Setting in $HostConfig.environment.PSObject.Properties) {
    if ($Setting.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw 'Invalid host environment key' }
    Quote-Posix ($Setting.Name + '=' + [string]$Setting.Value)
}
$EnvironmentPrefix = 'env ' + ($EnvironmentArguments -join ' ') + ' '
$Python = $EnvironmentPrefix + (Quote-Posix ($HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'))
$EvalPython = $EnvironmentPrefix + (Quote-Posix ($HostConfig.paths.conda_envs + '/readout/bin/python'))
$Launcher = @(
    'set -eu'
    'test ! -e launch.json'
    "CUDA_VISIBLE_DEVICES='' $EvalPython -u -B test_depth_direct_cpu.py --batch . > cpu_test.log 2>&1"
    "grep -Fxq 'ALL PASSED' cpu_test.log"
    "exec $Python -u -B batch.py"
)
[IO.File]::WriteAllText((Join-Path $Staging 'launch_depth_direct.sh'), ($Launcher -join "`n") + "`n", $Utf8)
if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

$Archive = Join-Path $DeployDir ($Batch + '.tgz')
if (Test-Path -LiteralPath $Archive) { throw "Archive already exists: $Archive" }
& (Join-Path $env:SystemRoot 'System32\tar.exe') --exclude='__pycache__' -czf $Archive -C $DeployDir $Batch
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
& ssh $HostAlias "mkdir -p '$RemoteBase' && test ! -e '$RemoteRoot' && test ! -e '$RemoteRoot.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote batch already exists or base setup failed' }
& scp $Archive ($HostAlias + ':' + $RemoteBase + '/')
if ($LASTEXITCODE -ne 0) { throw 'scp failed' }
& ssh $HostAlias "cd '$RemoteBase' && test ! -e '$Batch' && tar xzf '$Batch.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote unpack failed' }
if ($Launch) {
    & ssh $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_depth_direct.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log and failure.json" }
}
$Analyze = "$EvalPython -B analyze_depth_direct.py . --source-pose-dir source_pose && $EvalPython -B probe_readout_skeleton.py ."
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptFile = if ($HostId -eq 'ws2') { 'deploy_ws2.json' } else { 'deploy.json' }
$ReceiptPath = Join-Path $ProjectRoot "agent\experiments\20261124_depth_direct\$ReceiptFile"
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
