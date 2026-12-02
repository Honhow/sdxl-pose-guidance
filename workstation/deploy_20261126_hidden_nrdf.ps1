param(
    [ValidateSet('ws2auto')][string]$HostAlias = 'ws2auto',
    [string]$Batch = '',
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1124\depth_direct_20261124_043002_ws2',
    [switch]$Launch,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
if (-not $Batch) { $Batch = 'hidden_nrdf_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2' }
if ($Batch -cnotmatch '^hidden_nrdf_[0-9]{8}_[0-9]{6}_ws2$') { throw 'Invalid hidden NRDF batch name' }
if ($PackageOnly -and $Launch) { throw 'Choose either -PackageOnly or -Launch' }
$ProjectRoot = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
foreach ($LocalPath in $ProjectRoot,$ReferenceRoot) {
    if ([IO.Path]::GetPathRoot($LocalPath) -ne 'D:\') { throw "Local paths must be on D: $LocalPath" }
}
$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$Utf8 = [Text.UTF8Encoding]::new($false)

function Read-Json([string]$Path) { Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json }
function Write-Json([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 12) + "`n", $Utf8)
}

$Manifest = Read-Json (Join-Path $ProjectRoot 'inputs\hidden-nrdf\cases.json')
$HostConfigPath = Join-Path $ProjectRoot 'inputs\hidden-nrdf\host.json'
$HostConfig = Read-Json $HostConfigPath
$Prior = Read-Json (Join-Path $ReferenceRoot 'cases.json')
if ((Split-Path -Leaf $ReferenceRoot) -ne $Manifest.reference_batch -or
    $Prior.baseline_provenance -ne $Manifest.baseline_provenance -or
    $Prior.t4a_provenance -ne $Manifest.t4a_provenance -or
    $Prior.robust_reference_batch -ne $Manifest.robust_reference_batch -or
    $HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias) {
    throw 'Unexpected reference provenance or host'
}
$Manifest | Add-Member -NotePropertyName initial_hashes -NotePropertyValue $Prior.initial_hashes

$DeployDir = if ($PackageOnly) { $env:TEMP } else { Join-Path $ProjectRoot 'deploy' }
$Staging = Join-Path $DeployDir $Batch
if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $ProjectRoot 'project') -Destination $Staging
foreach ($File in 'batch.py','status_remote.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
    'analyze_t4.py','analyze_dose.py','analyze_hidden_nrdf.py','evaluate_uncorrected.py','test_hidden_nrdf_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath (Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
Copy-Item -LiteralPath $HostConfigPath -Destination (Join-Path $Staging 'host.json')
Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot 'source_pose') -Destination $Staging
Write-Json (Join-Path $Staging 'cases.json') $Manifest
Write-Json (Join-Path $Staging 'gpu_mode.json') @{mode='auto'}

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat","reference_d0_h3\$Flat") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $T4a = Join-Path $Staging "reference_t4a\$Flat"
    $TargetDir = Join-Path $Staging "targets\$CasePath"
    $PriorInventory = Read-Json (Join-Path $T4a 'prepare_complete.json')
    $TeacherInventory = (Read-Json (Join-Path $ReferenceRoot "targets\$CasePath\prepare_complete.json")).sha256
    $T4Study = (Read-Json (Join-Path $T4a 'protocol.json')).t4_study
    $Inventory = @{}
    $Entries = @('visible_pose_hybrik.json')
    foreach ($Seed in 100,101) {
        $Entries += @("seed$Seed/target_input.json", "seed$Seed/target_input.png", "seed$Seed/teacher_input.npz")
    }
    foreach ($Relative in $Entries) {
        $Source = Join-Path $T4a $Relative
        $Destination = Join-Path $TargetDir $Relative
        $Sha = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()
        $Expected = if ($Relative.EndsWith('/teacher_input.npz')) {
            $TeacherInventory.PSObject.Properties[$Relative].Value
        } else { $PriorInventory.sha256.PSObject.Properties[$Relative].Value }
        if ($Sha -ne $Expected) { throw "Invalid T4a file: $Source" }
        $Inventory[$Relative] = $Sha
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Destination
    }
    Write-Json (Join-Path $TargetDir 'prepare_complete.json') @{
        case=$Case;source_host=$PriorInventory.source_host;sha256=$Inventory;t4a_target_sha256=$T4Study.fixed_target_sha256
    }
}

$Python = $HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'
$EvalPython = $HostConfig.paths.conda_envs + '/readout/bin/python'
$Launcher = @(
    'set -eu'
    'test ! -e launch.json'
    'export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1'
    'mkdir -p agent/tmp'
    "CUDA_VISIBLE_DEVICES='' '$Python' -u -B test_hidden_nrdf_cpu.py --batch . > cpu_test.log 2>&1"
    "grep -Fxq 'ALL PASSED' cpu_test.log"
    "exec '$Python' -u -B batch.py"
)
[IO.File]::WriteAllText((Join-Path $Staging 'launch_hidden_nrdf.sh'), ($Launcher -join "`n") + "`n", $Utf8)
if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

$Archive = Join-Path $DeployDir ($Batch + '.tgz')
if (Test-Path -LiteralPath $Archive) { throw "Archive already exists: $Archive" }
& (Join-Path $env:SystemRoot 'System32\tar.exe') --exclude='__pycache__' -czf $Archive -C $DeployDir $Batch
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
$Ssh = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32\OpenSSH\scp.exe'
$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
& $Ssh @SshOptions $HostAlias "mkdir -p '$RemoteBase' && test ! -e '$RemoteRoot' && test ! -e '$RemoteRoot.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote batch already exists or base setup failed' }
& $Scp @SshOptions $Archive ($HostAlias + ':' + $RemoteBase + '/')
if ($LASTEXITCODE -ne 0) { throw 'scp failed' }
& $Ssh @SshOptions $HostAlias "cd '$RemoteBase' && test ! -e '$Batch' && tar xzf '$Batch.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote unpack failed' }

$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;
    analyze="'$EvalPython' -B analyze_hidden_nrdf.py . --source-pose-dir source_pose";deployed_at=(Get-Date).ToString('o')}
Write-Json (Join-Path $ProjectRoot 'agent\experiments\20261126_hidden_nrdf\deploy.json') $Receipt
Write-Host "Remote batch: $RemoteRoot"
if ($Launch) {
    & $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_hidden_nrdf.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log and failure.json" }
}
