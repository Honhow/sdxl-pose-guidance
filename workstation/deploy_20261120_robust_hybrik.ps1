param(
    [ValidateSet('prepare','generate')][string]$Stage = 'prepare',
    [ValidateSet('ws1auto')][string]$HostAlias = 'ws1auto',
    [string]$Batch,
    [string]$T4Root = 'D:\Abschlussarbeit\1120\t4_teacher_oracle_20261119_141448_ws1',
    [string]$T4Targets = 'D:\Abschlussarbeit\1119\t4_teacher_oracle_20261118_231904_ws1\targets',
    [switch]$Launch,
    [switch]$PackageOnly
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
if ([IO.Path]::GetPathRoot($ProjectRoot) -ne 'D:\') { throw 'Local files must be on D:' }
$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$Utf8 = [Text.UTF8Encoding]::new($false)
$RemoteBase = '/home/haohong/pg_experiments/sdxl_hybrik_action6_s1_black_wider_v1'
$InputRoot = Join-Path $ProjectRoot 'inputs\robust-hybrik'
$Manifest = Get-Content -Raw -Encoding UTF8 (Join-Path $InputRoot 'cases.json') | ConvertFrom-Json
$HostConfig = Get-Content -Raw -Encoding UTF8 (Join-Path $InputRoot 'host.json') | ConvertFrom-Json

function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}
function Copy-FilteredPose([string]$Original, [string]$Destination, [string]$Label) {
    $Pose = Get-Content -Raw -Encoding UTF8 (Join-Path $Original 'pose_complete.json') | ConvertFrom-Json
    $Pose.results = @($Pose.results | Where-Object { $_.tag -like "${Label}_seed*" })
    if ($Pose.results.Count -ne 2) { throw "Missing two OpenPose trajectories for $Label in $Original" }
    [IO.File]::WriteAllText((Join-Path $Destination 'pose_complete.json'),
        ($Pose | ConvertTo-Json -Depth 100) + "`n", $Utf8)
}
function Copy-Observation([string]$Original, [string]$Destination, [string]$Tag) {
    $ObservationSrc = Join-Path $Original "observations\$Tag"
    $ObservationDest = Join-Path $Destination "observations\$Tag"
    $RunDest = Join-Path $Destination "runs\$Tag"
    New-Item -ItemType Directory -Force $ObservationDest,$RunDest | Out-Null
    foreach ($File in 'hybrik_steps.npz','hybrik_targets.npz') {
        Copy-Item -LiteralPath (Join-Path $ObservationSrc $File) $ObservationDest
    }
    foreach ($Pattern in 'step_*.json','fixed_target_hashes.json','final_hybrik.npz') {
        Get-ChildItem -LiteralPath $ObservationSrc -File -Filter $Pattern |
            Copy-Item -Destination $ObservationDest
    }
    foreach ($File in 'complete.json','final_composited.png') {
        Copy-Item -LiteralPath (Join-Path $Original "runs\$Tag\$File") $RunDest
    }
}

$EnvironmentArguments = foreach ($Setting in $HostConfig.environment.PSObject.Properties) {
    if ($Setting.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw 'Invalid host environment key' }
    Quote-Posix ($Setting.Name + '=' + [string]$Setting.Value)
}
$Python = 'env ' + ($EnvironmentArguments -join ' ') + ' ' + (Quote-Posix ($HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'))
if (-not $Batch) {
    if ($Stage -eq 'generate') { throw '-Stage generate requires -Batch from the prepare stage' }
    $Batch = 'robust_hybrik_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws1'
}
if ($Batch -notmatch '^robust_hybrik_[0-9]{8}_[0-9]{6}_ws1$') { throw 'Unexpected robust batch name' }
$RemoteRoot = "$RemoteBase/$Batch"
if ($Stage -eq 'prepare') {
    $T4Root = (Resolve-Path -LiteralPath $T4Root).Path
    $T4Targets = (Resolve-Path -LiteralPath $T4Targets).Path
    if ([IO.Path]::GetPathRoot($T4Root) -ne 'D:\' -or [IO.Path]::GetPathRoot($T4Targets) -ne 'D:\') {
        throw 'Reference files must be on D:'
    }
    $PriorManifest = Get-Content -Raw -Encoding UTF8 (Join-Path $T4Root 'cases.json') | ConvertFrom-Json
    if ($PriorManifest.baseline_provenance -ne $Manifest.baseline_provenance -or
        (Split-Path -Leaf $T4Root) -ne $Manifest.t4a_provenance -or
        (Split-Path -Leaf (Split-Path -Parent $T4Targets)) -ne $Manifest.t4_target_provenance) {
        throw 'Unexpected reference batch provenance'
    }
    $DeployDir = if ($PackageOnly) { $env:TEMP } else { Join-Path $ProjectRoot 'deploy' }
    $Staging = Join-Path $DeployDir $Batch
    if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
    New-Item -ItemType Directory $Staging | Out-Null
    Copy-Item -Recurse (Join-Path $ProjectRoot 'project') $Staging
    foreach ($File in 'batch.py','status_remote.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
        'analyze_t4.py','analyze_dose.py','analyze_robust_hybrik.py','evaluate_uncorrected.py','test_robust_hybrik_cpu.py') {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) $Staging
    }
    Copy-Item -LiteralPath (Join-Path $InputRoot 'host.json'),(Join-Path $InputRoot 'cases.json') $Staging
    Copy-Item -LiteralPath (Join-Path $T4Root 'text_conditions.npz') $Staging
    Copy-Item -Recurse -LiteralPath (Join-Path $T4Root 'source_pose') $Staging
    [IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), "{`"mode`":`"auto`"}`n", $Utf8)
    [IO.File]::WriteAllText((Join-Path $Staging 'preparation_host.json'), "{`"host_alias`":`"ws1auto`"}`n", $Utf8)
    $Launcher = @(
        'set -eu'
        'test ! -e launch.json'
        'if [ "${1:-prepare}" = prepare ]; then'
        "    $Python -u -B prepare_robust_hybrik.py ."
        'fi'
        'test -f prepare_complete.json'
        "exec $Python -u -B batch.py"
    )
    [IO.File]::WriteAllText((Join-Path $Staging 'launch_robust.sh'), ($Launcher -join "`n") + "`n", $Utf8)
    foreach ($Case in $Manifest.cases) {
        $CasePath = $Case.Replace('/','\')
        $Flat = $Case.Replace('/','_')
        $CaseDest = Join-Path $Staging "cases\$CasePath"
        $B0Source = Join-Path $T4Root "reference_b0\$Flat"
        $B0Dest = Join-Path $Staging "reference_b0\$Flat"
        $T4Source = Join-Path $T4Root "outputs\stage1\$Flat"
        $T4Dest = Join-Path $Staging "reference_t4a\$Flat"
        $OldTargets = Join-Path $T4Targets $CasePath
        New-Item -ItemType Directory -Force (Split-Path -Parent $CaseDest),$B0Dest,(Join-Path $T4Dest 'package\inputs') | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $T4Root "cases\$CasePath") $CaseDest
        Copy-Item -LiteralPath (Join-Path $B0Source 'protocol.json'),(Join-Path $B0Source 'frozen_conditioning.npz') $B0Dest
        foreach ($Folder in 'frames','package') {
            Copy-Item -Recurse -LiteralPath (Join-Path $B0Source $Folder) $B0Dest
        }
        Copy-Item -LiteralPath (Join-Path $T4Source 'protocol.json') $T4Dest
        Copy-Item -LiteralPath (Join-Path $T4Source 'package\inputs\mask.png') (Join-Path $T4Dest 'package\inputs')
        Copy-Item -LiteralPath (Join-Path $T4Source 'observations\T1h_front_seed100\hybrik_targets.npz') (Join-Path $T4Dest 'dose_reference.npz')
        foreach ($File in 'visible_pose_hybrik.json','teacher_compare.json','prepare_complete.json') {
            Copy-Item -LiteralPath (Join-Path $OldTargets $File) $T4Dest
        }
        Copy-FilteredPose $B0Source $B0Dest 'B0_sdxl_baseline'
        Copy-FilteredPose $T4Source $T4Dest 'T4a_fixed_every5'
        foreach ($Seed in 100,101) {
            $SeedDest = Join-Path $T4Dest "seed$Seed"
            New-Item -ItemType Directory $SeedDest | Out-Null
            foreach ($File in 'target_input.png','target_input.json','teacher_input.npz') {
                $SourceFile = Join-Path $OldTargets "seed$Seed\$File"
                $T4aFile = Join-Path $T4Root "targets\$CasePath\seed$Seed\$File"
                if ((Get-FileHash -LiteralPath $SourceFile).Hash -ne (Get-FileHash -LiteralPath $T4aFile).Hash) {
                    throw "Original teacher differs from T4a for $Case seed $Seed $File"
                }
                Copy-Item -LiteralPath $SourceFile $SeedDest
            }
            Copy-Observation $B0Source $B0Dest "B0_sdxl_baseline_seed$Seed"
            Copy-Observation $T4Source $T4Dest "T4a_fixed_every5_seed$Seed"
        }
    }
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
} elseif ($PackageOnly) {
    throw '-PackageOnly applies to -Stage prepare'
}

if ($Launch) {
    if ($Stage -eq 'prepare') {
        $Command = "cd '$RemoteRoot' && (nohup flock -n preparation.lock bash launch_robust.sh >> prepare.log 2>&1 < /dev/null &)"
    } else {
        $Command = "cd '$RemoteRoot' && flock -n preparation.lock bash launch_robust.sh generate"
    }
    & ssh $HostAlias $Command
    if ($LASTEXITCODE -ne 0) { throw "$Stage launch failed" }
}
$Analyze = $HostConfig.paths.conda_envs + '/readout/bin/python -B analyze_robust_hybrik.py . --source-pose-dir source_pose'
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;stage=$Stage;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent\experiments\20261120_robust_hybrik\deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
