param(
    [ValidateSet('ws1auto')][string]$HostAlias = 'ws1auto',
    [string]$Batch = ('depth_readout_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws1'),
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1120\robust_hybrik_20261120_024726_ws1',
    [switch]$Launch,
    [switch]$PackageOnly,
    [switch]$NormalizeGradients
)

$ErrorActionPreference = 'Stop'
if ($Batch -notmatch '^depth_readout_[0-9]{8}_[0-9]{6}_ws1$') { throw 'Unexpected depth batch name' }
if ($PackageOnly -and $Launch) { throw 'Choose -PackageOnly or -Launch' }
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
foreach ($Path in $ProjectRoot,$ReferenceRoot) {
    if ([IO.Path]::GetPathRoot($Path) -ne 'D:\') { throw "Local paths must be on D: $Path" }
}
$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$Utf8 = [Text.UTF8Encoding]::new($false)
$RemoteBase = '/home/haohong/pg_experiments/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$InputRoot = Join-Path $ProjectRoot 'inputs\depth-readout'
$ManifestName = if ($NormalizeGradients) { 'cases_norm.json' } else { 'cases.json' }
$ManifestPath = Join-Path $InputRoot $ManifestName
$Manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$Reference = Get-Content -Raw -Encoding UTF8 (Join-Path $ReferenceRoot 'cases.json') | ConvertFrom-Json
$HostConfig = Get-Content -Raw -Encoding UTF8 (Join-Path $InputRoot 'host.json') | ConvertFrom-Json
if ((Split-Path -Leaf $ReferenceRoot) -ne $Manifest.t4a_reference_batch -or
    $Reference.baseline_provenance -ne $Manifest.baseline_provenance -or
    $Reference.t4a_provenance -ne $Manifest.t4a_provenance -or
    $Reference.t4_target_provenance -ne $Manifest.t4_target_provenance) {
    throw 'Unexpected B0 or T4a reference provenance'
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
    'analyze_t4.py','analyze_dose.py','analyze_robust_hybrik.py','analyze_depth_readout.py',
    'evaluate_uncorrected.py','test_depth_readout_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath $ManifestPath -Destination (Join-Path $Staging 'cases.json')
Copy-Item -LiteralPath (Join-Path $InputRoot 'host.json'),
    (Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot 'source_pose') -Destination $Staging
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), '{"mode":"auto"}' + "`n", $Utf8)

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $TargetSource = Join-Path $ReferenceRoot "targets\$CasePath"
    $TargetDest = Join-Path $Staging "targets\$CasePath"
    New-Item -ItemType Directory -Path $TargetDest | Out-Null
    Copy-Item -LiteralPath (Join-Path $TargetSource 'prepare_complete.json') -Destination $TargetDest
    foreach ($Seed in 100,101) {
        $SeedDest = Join-Path $TargetDest "seed$Seed"
        New-Item -ItemType Directory -Path $SeedDest | Out-Null
        foreach ($File in 'b0_final_consensus.npz','b0_final_consensus.json','t4a_final_consensus.npz','t4a_final_consensus.json') {
            Copy-Item -LiteralPath (Join-Path $TargetSource "seed$Seed\$File") -Destination $SeedDest
        }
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
    "CUDA_VISIBLE_DEVICES='' $Python -u -B test_depth_readout_cpu.py --batch . > cpu_test.log 2>&1"
    "grep -Fxq 'ALL PASSED' cpu_test.log"
    "exec $Python -u -B batch.py"
)
[IO.File]::WriteAllText((Join-Path $Staging 'launch_depth.sh'), ($Launcher -join "`n") + "`n", $Utf8)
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
    & ssh $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_depth.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log and failure.json" }
}
$Analyze = $HostConfig.paths.conda_envs + '/readout/bin/python -B analyze_depth_readout.py . --source-pose-dir source_pose'
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent\experiments\20261122_depth_readout\deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
