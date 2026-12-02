param(
    [ValidateSet('ws1auto','ws2auto')][string]$HostAlias = 'ws1auto',
    [string]$Batch = '',
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1120\robust_hybrik_20261120_024726_ws1',
    [string]$T4Targets = 'D:\Abschlussarbeit\1119\t4_teacher_oracle_20261118_231904_ws1\targets',
    [switch]$Launch,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
$HostAlias = $HostAlias.ToLowerInvariant()
$HostId = $HostAlias.Substring(0, 3)
if (-not $Batch) { $Batch = 't4_projection_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + "_$HostId" }
if ($Batch -notmatch "^t4_projection_[0-9]{8}_[0-9]{6}_${HostId}$") { throw "Unexpected batch name for $HostAlias" }
if ($PackageOnly -and $Launch) { throw 'Choose -PackageOnly or -Launch' }

$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
$T4Targets = (Resolve-Path -LiteralPath $T4Targets).Path
foreach ($Path in $ProjectRoot,$ReferenceRoot,$T4Targets) {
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
$InputRoot = Join-Path $ProjectRoot 'inputs\t4-projection'
$ManifestPath = Join-Path $InputRoot 'cases.json'
$Manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$Prior = Get-Content -Raw -Encoding UTF8 (Join-Path $ReferenceRoot 'cases.json') | ConvertFrom-Json
$HostConfigPath = if ($HostId -eq 'ws2') { Join-Path $InputRoot 'host_ws2.json' } else { Join-Path $InputRoot 'host.json' }
$HostConfig = Get-Content -Raw -Encoding UTF8 $HostConfigPath | ConvertFrom-Json
$H3 = 'H3_t4a_moving_nrdf'
if ((Split-Path -Leaf $ReferenceRoot) -ne $Manifest.reference_batch -or
    (Split-Path -Leaf (Split-Path -Parent $T4Targets)) -ne $Manifest.t4_target_provenance -or
    $H3 -notin $Prior.robust_hybrik_groups -or
    $Prior.baseline_provenance -ne $Manifest.baseline_provenance -or
    $Prior.t4a_provenance -ne $Manifest.t4a_provenance -or
    $Prior.t4_target_provenance -ne $Manifest.t4_target_provenance -or
    $HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias) {
    throw 'Unexpected reference provenance or host configuration'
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
    'analyze_t4.py','analyze_dose.py','analyze_robust_hybrik.py','evaluate_uncorrected.py','test_t4_projection_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath $ManifestPath,(Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
Copy-Item -LiteralPath $HostConfigPath -Destination (Join-Path $Staging 'host.json')
Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot 'source_pose') -Destination $Staging
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), '{"mode":"auto"}' + "`n", $Utf8)

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    if ($Case -notin $Prior.cases) { throw "Case missing in the robust batch: $Case" }
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $TargetSource = Join-Path $ReferenceRoot "targets\$CasePath"
    $TargetDest = Join-Path $Staging "targets\$CasePath"
    $Prepared = Get-Content -Raw -Encoding UTF8 (Join-Path $TargetSource 'prepare_complete.json') | ConvertFrom-Json
    New-Item -ItemType Directory -Path $TargetDest | Out-Null
    Copy-Item -LiteralPath (Join-Path $TargetSource 'prepare_complete.json') -Destination $TargetDest
    foreach ($Entry in $Prepared.sha256.PSObject.Properties) {
        $Relative = $Entry.Name.Replace('/','\')
        $Source = Join-Path $TargetSource $Relative
        $Dest = Join-Path $TargetDest $Relative
        if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash -ne $Entry.Value) {
            throw "Archived target hash mismatch: $Source"
        }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Dest
    }
    $H3Source = Join-Path $ReferenceRoot "outputs\stage1\$Flat"
    $H3Dest = Join-Path $Staging "reference_h3\$Flat"
    New-Item -ItemType Directory -Path (Join-Path $H3Dest 'package\inputs') | Out-Null
    Copy-Item -LiteralPath (Join-Path $H3Source 'protocol.json'),(Join-Path $H3Source 'pose_complete.json') -Destination $H3Dest
    Copy-Item -LiteralPath (Join-Path $H3Source 'package\inputs\mask.png') -Destination (Join-Path $H3Dest 'package\inputs')
    New-Item -ItemType Directory -Path (Join-Path $H3Dest 'runs'),(Join-Path $H3Dest 'observations') | Out-Null
    foreach ($Seed in 100,101) {
        foreach ($File in 'target_input.json','target_input.png','teacher_input.npz') {
            $Original = Join-Path $T4Targets "$CasePath\seed$Seed\$File"
            $Archived = Join-Path $TargetDest "seed$Seed\$File"
            if ((Get-FileHash -LiteralPath $Original -Algorithm SHA256).Hash -ne
                (Get-FileHash -LiteralPath $Archived -Algorithm SHA256).Hash) {
                throw "Input teacher differs from the original T4 preparation: $Archived"
            }
        }
        $Tag = "${H3}_seed$Seed"
        foreach ($Relative in "runs\$Tag","observations\$Tag") {
            Copy-Item -Recurse -LiteralPath (Join-Path $H3Source $Relative) -Destination (Join-Path $H3Dest $Relative)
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
    "CUDA_VISIBLE_DEVICES='' $Python -u -B test_t4_projection_cpu.py --batch . > cpu_test.log 2>&1"
    "grep -Fxq 'ALL PASSED' cpu_test.log"
    "exec $Python -u -B batch.py"
)
[IO.File]::WriteAllText((Join-Path $Staging 'launch_t4_projection.sh'), ($Launcher -join "`n") + "`n", $Utf8)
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

if ($Launch) {
    & $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_t4_projection.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log and failure.json" }
}
$Analyze = (Quote-Posix ($HostConfig.paths.conda_envs + '/readout/bin/python')) + ' -B analyze_robust_hybrik.py . --source-pose-dir source_pose'
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptName = if ($HostId -eq 'ws2') { 'deploy_ws2.json' } else { 'deploy.json' }
$ReceiptPath = Join-Path (Join-Path $ProjectRoot 'agent\experiments\20261125_t4_projection') $ReceiptName
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
