param(
    [ValidateSet('ws2auto')][string]$HostAlias = 'ws2auto',
    [string]$Batch = '',
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1124\depth_direct_20261124_043002_ws2',
    [switch]$Launch,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
if (-not $Batch) { $Batch = 'depth_direct_kp_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2' }
if ($Batch -cnotmatch '^depth_direct_kp_[0-9]{8}_[0-9]{6}_ws2$') { throw 'Invalid keypoint batch name' }
if ($PackageOnly -and $Launch) { throw 'Choose -PackageOnly or -Launch' }

$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
foreach ($LocalPath in $ProjectRoot,$ReferenceRoot) {
    if ([IO.Path]::GetPathRoot($LocalPath) -ne 'D:\') { throw "Local paths must be on D: $LocalPath" }
}
$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$Utf8 = [Text.UTF8Encoding]::new($false)
$InputRoot = Join-Path $ProjectRoot 'inputs\depth-direct-kp'
$ManifestPath = Join-Path $InputRoot 'cases.json'
$HostPath = Join-Path $InputRoot 'host.json'
$Manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$HostConfig = Get-Content -Raw -Encoding UTF8 $HostPath | ConvertFrom-Json
$ReferenceManifest = Get-Content -Raw -Encoding UTF8 (Join-Path $ReferenceRoot 'cases.json') | ConvertFrom-Json
if ((Split-Path -Leaf $ReferenceRoot) -ne $Manifest.b0_readout_reference_batch -or
    'B0_readout' -notin $ReferenceManifest.depth_direct_groups -or
    $HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias) {
    throw 'Expected the archived workstation2 depth/Direct batch and keypoint host configuration'
}

function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}

$DeployDir = if ($PackageOnly) { $env:TEMP } else { Join-Path $ProjectRoot 'deploy' }
$Staging = Join-Path $DeployDir $Batch
if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $ProjectRoot 'project') -Destination $Staging
foreach ($File in 'batch.py','status_remote.py','evaluate_uncorrected.py','test_depth_direct_cpu.py',
    'probe_readout_skeleton.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
    'analyze_depth_readout.py','analyze_robust_hybrik.py','analyze_t4.py','analyze_dose.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath $ManifestPath,$HostPath,(Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), '{"mode":"auto"}' + "`n", $Utf8)

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat","targets\$CasePath") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $Original = Join-Path $ReferenceRoot "outputs\stage1\$Flat"
    $Archived = Join-Path $Staging "reference_b0_readout\$Flat"
    $Geometry = Join-Path $Archived 'depth_checks'
    New-Item -ItemType Directory -Path $Geometry | Out-Null
    Copy-Item -LiteralPath (Join-Path $Original 'protocol.json') -Destination $Archived
    foreach ($Seed in 100,101) {
        $Tag = "B0_readout_seed$Seed"
        $Source = Join-Path $Original "runs\$Tag"
        $Run = Join-Path $Archived "runs\$Tag"
        New-Item -ItemType Directory -Path $Run | Out-Null
        $Image = Join-Path $Source 'final_composited.png'
        $Marker = Join-Path $Source 'complete.json'
        $Record = Get-Content -Raw -Encoding UTF8 $Marker | ConvertFrom-Json
        if ((Get-FileHash -LiteralPath $Image -Algorithm SHA256).Hash -ne $Record.final_sha256) {
            throw "Archived B0_readout image hash differs: $Image"
        }
        Copy-Item -LiteralPath $Image,$Marker -Destination $Run
        Copy-Item -LiteralPath (Join-Path $Original "depth_checks\probe_geometry_seed$Seed.npz") -Destination $Geometry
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
[IO.File]::WriteAllText((Join-Path $Staging 'launch_depth_direct_kp.sh'), ($Launcher -join "`n") + "`n", $Utf8)
if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$Archive = Join-Path $DeployDir ($Batch + '.tgz')
if (Test-Path -LiteralPath $Archive) { throw "Archive already exists: $Archive" }
& (Join-Path $env:SystemRoot 'System32\tar.exe') --exclude='__pycache__' -czf $Archive -C $DeployDir $Batch
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }

$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
& ssh @SshOptions $HostAlias "mkdir -p '$RemoteBase' && test ! -e '$RemoteRoot' && test ! -e '$RemoteRoot.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote batch already exists or base setup failed' }
& scp @SshOptions $Archive ($HostAlias + ':' + $RemoteBase + '/')
if ($LASTEXITCODE -ne 0) { throw 'scp failed' }
& ssh @SshOptions $HostAlias "cd '$RemoteBase' && test ! -e '$Batch' && tar xzf '$Batch.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote unpack failed' }

$Analyze = "$EvalPython -B probe_readout_skeleton.py . --source keypoint --output analysis/readout_skeleton_kp"
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent\experiments\20261124_depth_direct\deploy_kp.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
if ($Launch) {
    & ssh @SshOptions $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_depth_direct_kp.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log and failure.json" }
}
Write-Host "Remote batch: $RemoteRoot"
