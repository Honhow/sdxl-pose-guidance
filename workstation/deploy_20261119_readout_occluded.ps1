# Generate occluded readout after the designated same-host predecessor.
param(
    [switch]$Launch,
    [ValidateSet('ws1auto','ws2auto')][string]$HostAlias = 'ws2auto',
    [string]$Batch,
    [string]$TargetsDir,
    [string]$BaselineRoot = 'D:\Abschlussarbeit\1118\ws1_frozen_rerun_20261118_152243',
    [switch]$PackageOnly
)
$ErrorActionPreference = 'Stop'
$Stage = 'generate'
$PG = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
if ([IO.Path]::GetPathRoot($PG) -ne 'D:\') { throw 'All local staging must stay on D:' }
$env:TEMP = Join-Path $PG 'agent\tmp'
$env:TMP = $env:TEMP
$HostId = if ($HostAlias -eq 'ws1auto') { 'ws1' } else { 'ws2' }
$RemoteBase = if ($HostId -eq 'ws1') {
    '/home/haohong/pg_experiments/sdxl_hybrik_action6_s1_black_wider_v1'
} else {
    '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
}
$HostConfigPath = Join-Path $PG $(if ($HostId -eq 'ws1') { 'inputs\readout-occluded\host.json' } else { 'inputs\readout-occluded\host_ws2.json' })
$HostConfig = Get-Content -Raw -Encoding UTF8 $HostConfigPath | ConvertFrom-Json
$ManifestPath = Join-Path $PG 'inputs\readout-occluded\cases.json'
$Manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$Manifest.run_after = $Manifest.run_after_by_host.PSObject.Properties[$HostAlias].Value
if (-not $Manifest.run_after) { throw 'Missing same-host predecessor' }
$ReceiptPath = Join-Path $PG 'agent\experiments\20261119_readout_occluded\deploy.json'
$HostReceiptPath = Join-Path $PG "agent\experiments\20261119_readout_occluded\deploy_$HostId.json"
$Utf8 = [Text.UTF8Encoding]::new($false)
function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}
$EnvironmentArguments = @()
foreach ($Setting in $HostConfig.environment.PSObject.Properties) {
    if ($Setting.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw 'Invalid host environment variable name' }
    $EnvironmentArguments += Quote-Posix ($Setting.Name + '=' + [string]$Setting.Value)
}
$PythonCommand = 'env ' + ($EnvironmentArguments -join ' ') + ' ' + (Quote-Posix ($HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'))

function Get-TeacherArchives([string]$CaseRoot) {
    foreach ($Seed in 100,101) {
        foreach ($Source in 'input','b0_final','b0_step20') {
            $Relative = "seed$Seed/teacher_$Source.npz"
            if ($Source -ne 'b0_step20' -or (Test-Path -LiteralPath (Join-Path $CaseRoot $Relative) -PathType Leaf)) {
                $Relative
            }
        }
    }
}

function Assert-TargetHashes([string]$TargetRoot) {
    $Inventory = [System.Collections.Generic.List[string]]::new()
    foreach ($Case in $Manifest.cases) {
        $CaseRoot = [IO.Path]::GetFullPath((Join-Path $TargetRoot $Case.Replace('/','\')))
        $MarkerPath = Join-Path $CaseRoot 'prepare_complete.json'
        $Marker = Get-Content -Raw -Encoding UTF8 $MarkerPath | ConvertFrom-Json
        if ($Marker.case -ne $Case) { throw "Prepared case mismatch: $Case" }
        if ($Marker.source_host -notin @('ws1auto','ws2auto')) { throw "Preparation source host missing or invalid: $Case" }
        if ($Marker.source_host -ne $HostAlias) { throw "Targets for $Case came from $($Marker.source_host), but deployment is $HostAlias" }
        $Required = @('visible_pose_hybrik.json','teacher_compare.json','check_overlay.png')
        foreach ($Seed in 100,101) {
            foreach ($Source in 'input','b0_final','b0_step20') {
                foreach ($Extension in 'json','png') { $Required += "seed$Seed/target_$Source.$Extension" }
            }
        }
        foreach ($Teacher in (Get-TeacherArchives $CaseRoot)) {
            if ($null -eq $Marker.sha256.PSObject.Properties[$Teacher]) {
                # T4's original receipt predates NPZ checksums.
                $TeacherHash = (Get-FileHash -LiteralPath (Join-Path $CaseRoot $Teacher) -Algorithm SHA256).Hash.ToLowerInvariant()
                $Inventory.Add("$Case/$Teacher $TeacherHash")
            }
        }
        foreach ($Relative in $Required) {
            if ($null -eq $Marker.sha256.PSObject.Properties[$Relative]) { throw "Target manifest omits $Case/$Relative" }
        }
        foreach ($Entry in $Marker.sha256.PSObject.Properties) {
            $Path = [IO.Path]::GetFullPath((Join-Path $CaseRoot $Entry.Name.Replace('/','\')))
            if (-not $Path.StartsWith($CaseRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Target hash path escapes case directory' }
            $Actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($Actual -ne $Entry.Value) { throw "Prepared target changed: $Case/$($Entry.Name)" }
            $Inventory.Add("$Case/$($Entry.Name) $Actual")
        }
        $Inventory.Add("$Case/prepare_complete.json " + (Get-FileHash -LiteralPath $MarkerPath -Algorithm SHA256).Hash.ToLowerInvariant())
        $Inventory.Add("$Case/selected " + $Manifest.t4_teacher_source.PSObject.Properties[$Case].Value)
    }
    $Hasher = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($Hasher.ComputeHash($Utf8.GetBytes((($Inventory | Sort-Object) -join "`n"))))).Replace('-','').ToLowerInvariant() }
    finally { $Hasher.Dispose() }
}
$TargetsHash = $null
$TargetSourceHost = $null
foreach ($Case in $Manifest.cases) {
    $Selected = $Manifest.t4_teacher_source.PSObject.Properties[$Case].Value
    if ($Selected -notin @('input','b0_final','b0_step20')) { throw "Missing or invalid default teacher source for $Case" }
}
if (-not $TargetsDir) { throw '-TargetsDir must point to this host downloaded targets/ directory' }
$TargetsDir = (Resolve-Path -LiteralPath $TargetsDir).Path
if ([IO.Path]::GetPathRoot($TargetsDir) -ne 'D:\') { throw 'Downloaded targets must be on D:' }
$TargetsHash = Assert-TargetHashes $TargetsDir
$FirstMarker = Join-Path $TargetsDir ($Manifest.cases[0].Replace('/','\') + '\prepare_complete.json')
$TargetSourceHost = (Get-Content -Raw -Encoding UTF8 $FirstMarker | ConvertFrom-Json).source_host
if (-not $Batch) { $Batch = 'readout_occluded_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_' + $HostId }
if ($Batch -notmatch "^readout_occluded_[0-9_]+_${HostId}$") { throw 'Unexpected Occluded Readout batch name' }
$BaselineRoot = (Resolve-Path -LiteralPath $BaselineRoot).Path
if ([IO.Path]::GetPathRoot($BaselineRoot) -ne 'D:\') { throw 'Baseline must be on D:' }
$DeployDir = Join-Path $PG 'deploy'
$Staging = Join-Path $DeployDir $Batch
if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
New-Item -ItemType Directory $Staging | Out-Null
Copy-Item -Recurse (Join-Path $PG 'project') (Join-Path $Staging 'project')
foreach ($File in 'batch.py','prepare_t4_targets.py','analyze_t4.py','analyze_readout_occluded.py','analyze_dose.py','evaluate_uncorrected.py','status_remote.py','test_readout_occluded_cpu.py','test_split_spatial_cpu.py','test_t4_cpu.py','test_frozen_cpu.py') {
    Copy-Item (Join-Path $PG "workstation\$File") $Staging
}
[IO.File]::WriteAllText((Join-Path $Staging 'cases.json'), ($Manifest | ConvertTo-Json -Depth 100) + "`n", $Utf8)
$HostConfig.environment | Add-Member -NotePropertyName POSEGUIDANCE_HOST_ALIAS -NotePropertyValue $HostAlias -Force
[IO.File]::WriteAllText((Join-Path $Staging 'host.json'), ($HostConfig | ConvertTo-Json -Depth 100) + "`n", $Utf8)
Copy-Item -Recurse -LiteralPath $TargetsDir -Destination (Join-Path $Staging 'targets')
if ((Assert-TargetHashes (Join-Path $Staging 'targets')) -ne $TargetsHash) { throw 'Target hashes differ after packaging' }
foreach ($Case in $Manifest.cases) {
    $CaseRoot = Join-Path $Staging ('targets\' + $Case.Replace('/','\'))
    $MarkerPath = Join-Path $CaseRoot 'prepare_complete.json'
    $Marker = Get-Content -Raw -Encoding UTF8 $MarkerPath | ConvertFrom-Json
    foreach ($Relative in (Get-TeacherArchives $CaseRoot)) {
        $Hash = (Get-FileHash -LiteralPath (Join-Path $CaseRoot $Relative) -Algorithm SHA256).Hash.ToLowerInvariant()
        $Marker.sha256 | Add-Member -NotePropertyName $Relative -NotePropertyValue $Hash -Force
    }
    [IO.File]::WriteAllText($MarkerPath, ($Marker | ConvertTo-Json -Depth 100) + "`n", $Utf8)
}
[IO.File]::WriteAllText((Join-Path $Staging 'shared_targets.json'), (@{source_host=$TargetSourceHost;source_directory=$TargetsDir;sha256=$TargetsHash} | ConvertTo-Json) + "`n", $Utf8)
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), "{`"mode`":`"auto`"}`n", $Utf8)
Copy-Item (Join-Path $PG 'inputs\fixed-shape\text_conditions.npz') $Staging
Copy-Item -Recurse (Join-Path $PG 'inputs\dose-study\source_pose') (Join-Path $Staging 'source_pose')
foreach ($Case in $Manifest.cases) {
    $Parts = $Case.Split('/')
    $CaseParent = Join-Path $Staging ('cases\' + $Parts[0])
    New-Item -ItemType Directory -Force $CaseParent | Out-Null
    Copy-Item -Recurse (Join-Path $PG ('inputs\fixed-shape\cases\' + $Case.Replace('/','\'))) (Join-Path $CaseParent $Parts[1])
    $Flat = $Case.Replace('/','_')
    $Original = Join-Path $BaselineRoot ('outputs\stage1\' + $Flat)
    $Reference = Join-Path $Staging ('reference_b0\' + $Flat)
    New-Item -ItemType Directory -Force $Reference | Out-Null
    foreach ($File in 'protocol.json','frozen_conditioning.npz') { Copy-Item (Join-Path $Original $File) $Reference }
    New-Item -ItemType Directory (Join-Path $Reference 'package') | Out-Null
    Copy-Item -Recurse (Join-Path $Original 'package\inputs') (Join-Path $Reference 'package\inputs')
    $Pose = Get-Content -Raw -Encoding UTF8 (Join-Path $Original 'pose_complete.json') | ConvertFrom-Json
    $Pose.results = @($Pose.results | Where-Object { $_.tag -like 'B0_sdxl_baseline_seed*' })
    if ($Pose.results.Count -ne 2) { throw "Missing B0 evaluation: $Case" }
    [IO.File]::WriteAllText((Join-Path $Reference 'pose_complete.json'), ($Pose | ConvertTo-Json -Depth 100) + "`n", $Utf8)
    foreach ($Seed in 100,101) {
        $Tag = "B0_sdxl_baseline_seed$Seed"
        foreach ($Folder in 'runs','observations') {
            $Parent = Join-Path $Reference $Folder
            New-Item -ItemType Directory -Force $Parent | Out-Null
            Copy-Item -Recurse (Join-Path $Original "$Folder\$Tag") (Join-Path $Parent $Tag)
        }
        $Frames = Join-Path $Reference "frames\$Tag"
        New-Item -ItemType Directory -Force $Frames | Out-Null
        foreach ($File in 'manifest.json','raw_000.png','raw_001.png','raw_002.png','raw_003.png','composite_019.png') {
            Copy-Item (Join-Path $Original "frames\$Tag\$File") $Frames
        }
    }
}
if ($PackageOnly) { Write-Host "Packaged $Stage for ${HostAlias}: $Staging; targets SHA256: $TargetsHash"; return }
$Archive = Join-Path $DeployDir ($Batch + '.tgz')
$WinTar = Join-Path $env:SystemRoot 'System32\tar.exe'
& $WinTar --exclude='__pycache__' -czf $Archive -C $DeployDir $Batch
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
& ssh $HostAlias "mkdir -p '$RemoteBase' && test ! -e '$RemoteBase/$Batch' && test ! -e '$RemoteBase/$Batch.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote batch already exists or base preparation failed' }
& scp $Archive ($HostAlias + ':' + $RemoteBase + '/')
if ($LASTEXITCODE -ne 0) { throw 'scp failed' }
& ssh $HostAlias "cd '$RemoteBase' && test ! -e '$Batch' && tar xzf '$Batch.tgz'"
if ($LASTEXITCODE -ne 0) { throw 'Remote unpack failed' }
& ssh $HostAlias "cd '$RemoteBase/$Batch' && $PythonCommand -B prepare_t4_targets.py . --validate-readout-occluded"
if ($LASTEXITCODE -ne 0) { throw 'Imported T4 target/B0 validation failed' }
if ($Launch) {
    & ssh $HostAlias "cd '$RemoteBase/$Batch' && $PythonCommand -u -B batch.py"
    if ($LASTEXITCODE -ne 0) { throw 'READOUT_OCCLUDED launch failed' }
}
$Analyze = $HostConfig.paths.conda_envs + '/readout/bin/python -B analyze_readout_occluded.py . --source-pose-dir source_pose'
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;stage=$Stage;run_after=$Manifest.run_after;analyze=$Analyze;targets_sha256=$TargetsHash;targets_source_host=$TargetSourceHost;deployed_at=(Get-Date).ToString('o')}
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
[IO.File]::WriteAllText($HostReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteBase/$Batch"
