param(
    [ValidateSet('ws1auto','ws2auto')][string]$HostAlias = 'ws1auto',
    [string]$Batch = '',
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1123\depth_readout_20261122_220054_ws1',
    [string]$BaselineRoot = 'D:\Abschlussarbeit\1118\ws1_frozen_rerun_20261118_152243',
    [switch]$Launch,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
$HostAlias = $HostAlias.ToLowerInvariant()
$HostId = $HostAlias.Substring(0, 3)
if (-not $Batch) { $Batch = 'official_rg_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + "_$HostId" }
if ($Batch -notmatch "^official_rg_[0-9]{8}_[0-9]{6}_${HostId}$") { throw "Official RG batch name must end in _$HostId" }
if ($PackageOnly -and $Launch) { throw 'Choose -PackageOnly or -Launch' }
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
$BaselineRoot = (Resolve-Path -LiteralPath $BaselineRoot).Path
foreach ($Path in $ProjectRoot,$ReferenceRoot,$BaselineRoot) {
    if ([IO.Path]::GetPathRoot($Path) -ne 'D:\') { throw "Local paths must be on D: $Path" }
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
$InputRoot = Join-Path $ProjectRoot 'inputs\official-rg'
$ManifestPath = Join-Path $InputRoot 'cases.json'
$Manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$Reference = Get-Content -Raw -Encoding UTF8 (Join-Path $ReferenceRoot 'cases.json') | ConvertFrom-Json
$HostConfigPath = if ($HostId -eq 'ws2') { Join-Path $InputRoot 'host_ws2.json' } else { Join-Path $InputRoot 'host.json' }
$HostConfig = Get-Content -Raw -Encoding UTF8 $HostConfigPath | ConvertFrom-Json
if ((Split-Path -Leaf $ReferenceRoot) -ne $Manifest.z1n_reference_batch -or
    (Split-Path -Leaf $BaselineRoot) -ne $Manifest.baseline_provenance -or
    'Z1n_pose_depth_norm' -notin $Reference.depth_readout_groups -or
    $Reference.t4a_reference_batch -ne $Manifest.t4a_reference_batch -or
    $Reference.baseline_provenance -ne $Manifest.baseline_provenance -or
    $Reference.t4a_provenance -ne $Manifest.t4a_provenance -or
    $Reference.t4_target_provenance -ne $Manifest.t4_target_provenance) {
    throw 'Unexpected Z1n, B0 or T4a reference provenance'
}

function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}

$DeployDir = if ($PackageOnly) { $env:TEMP } else { Join-Path $ProjectRoot 'deploy' }
$Staging = Join-Path $DeployDir $Batch
if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $ProjectRoot 'project') -Destination $Staging
foreach ($File in 'batch.py','status_remote.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
    'analyze_t4.py','analyze_dose.py','analyze_robust_hybrik.py','analyze_depth_readout.py','analyze_official_rg.py',
    'evaluate_uncorrected.py','test_depth_readout_cpu.py','test_official_rg_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath $ManifestPath,(Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
Copy-Item -LiteralPath $HostConfigPath -Destination (Join-Path $Staging 'host.json')
Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot 'source_pose') -Destination $Staging
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), '{"mode":"auto"}' + "`n", $Utf8)

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    # The depth batch already contains the robust study's read-only B0 and T4a references.
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat","targets\$CasePath") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $DepthSource = Join-Path $ReferenceRoot "outputs\stage1\$Flat"
    $DepthDest = Join-Path $Staging "reference_z1n\$Flat"
    New-Item -ItemType Directory -Path (Join-Path $DepthDest 'package') | Out-Null
    Copy-Item -LiteralPath (Join-Path $DepthSource 'protocol.json'),
        (Join-Path $DepthSource 'pose_complete.json') -Destination $DepthDest
    Copy-Item -Recurse -LiteralPath (Join-Path $DepthSource 'package\inputs') -Destination (Join-Path $DepthDest 'package')
    foreach ($Seed in 100,101) {
        # O1s has a fifth unguided step. The compact depth-study archive stops at raw_003.
        $B0Tag = "B0_sdxl_baseline_seed$Seed"
        $PrefixDest = Join-Path $Staging "reference_b0\$Flat\frames\$B0Tag"
        $Fifth = Join-Path $BaselineRoot "outputs\stage1\$Flat\frames\$B0Tag\raw_004.png"
        $FrameManifest = Get-Content -Raw -Encoding UTF8 (Join-Path $PrefixDest 'manifest.json') | ConvertFrom-Json
        if ((Get-FileHash -LiteralPath $Fifth -Algorithm SHA256).Hash -ne $FrameManifest[4].raw_sha256) {
            throw "B0 prefix frame differs from archive: $Fifth"
        }
        Copy-Item -LiteralPath $Fifth -Destination $PrefixDest

        $Tag = "Z1n_pose_depth_norm_seed$Seed"
        $RunDest = Join-Path $DepthDest "runs\$Tag"
        $ObsDest = Join-Path $DepthDest "observations\$Tag"
        New-Item -ItemType Directory -Path $RunDest,$ObsDest | Out-Null
        Copy-Item -LiteralPath (Join-Path $DepthSource "runs\$Tag\complete.json"),
            (Join-Path $DepthSource "runs\$Tag\final_composited.png") -Destination $RunDest
        Copy-Item -Path (Join-Path $DepthSource "observations\$Tag\*.json"),
            (Join-Path $DepthSource "observations\$Tag\*.npz") -Destination $ObsDest
    }
}

$EnvironmentArguments = foreach ($Setting in $HostConfig.environment.PSObject.Properties) {
    if ($Setting.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw 'Invalid host environment key' }
    Quote-Posix ($Setting.Name + '=' + [string]$Setting.Value)
}
$Python = 'env ' + ($EnvironmentArguments -join ' ') + ' ' + (Quote-Posix ($HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'))
$Launcher = @(
    'set -eu'
    'test ! -e launch.json'
    "CUDA_VISIBLE_DEVICES='' $Python -u -B test_official_rg_cpu.py --batch . > cpu_test.log 2>&1"
    "grep -Fxq 'ALL PASSED' cpu_test.log"
    "exec $Python -u -B batch.py"
)
[IO.File]::WriteAllText((Join-Path $Staging 'launch_official_rg.sh'), ($Launcher -join "`n") + "`n", $Utf8)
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
    & ssh $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_official_rg.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log and failure.json" }
}
$Analyze = (Quote-Posix ($HostConfig.paths.conda_envs + '/readout/bin/python')) + ' -B analyze_official_rg.py . --source-pose-dir source_pose'
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent\experiments\20261123_official_rg\deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
