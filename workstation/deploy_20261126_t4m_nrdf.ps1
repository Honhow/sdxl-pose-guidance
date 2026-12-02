param(
    [ValidateSet('ws2auto')][string]$HostAlias = 'ws2auto',
    [string]$Batch = '',
    [string]$ReferenceRoot = 'D:\Abschlussarbeit\1124\depth_direct_20261124_043002_ws2',
    [string]$TeacherRoot = 'D:\Abschlussarbeit\1125\teacher_targets_20261125_201015_ws2',
    [string]$CocoCaseCrops = '',
    [switch]$Launch,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
if (-not $Batch) { $Batch = 't4m_nrdf_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2' }
if ($Batch -notmatch '^t4m_nrdf_[0-9]{8}_[0-9]{6}_ws2$') { throw 'Unexpected ws2 batch name' }
if ($PackageOnly -and $Launch) { throw 'Choose -PackageOnly or -Launch' }
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$ReferenceRoot = (Resolve-Path -LiteralPath $ReferenceRoot).Path
$TeacherRoot = (Resolve-Path -LiteralPath $TeacherRoot).Path
if ($CocoCaseCrops) { $CocoCaseCrops = (Resolve-Path -LiteralPath $CocoCaseCrops).Path }
foreach ($Path in (@($ProjectRoot,$ReferenceRoot,$TeacherRoot) + @($CocoCaseCrops | Where-Object {$_}))) {
    if ([IO.Path]::GetPathRoot($Path) -ne 'D:\') { throw "Local paths must be on D: $Path" }
}
$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$Utf8 = [Text.UTF8Encoding]::new($false)
$InputRoot = Join-Path $ProjectRoot 'inputs\t4m-nrdf'
$ManifestPath = Join-Path $InputRoot 'cases.json'
$HostConfigPath = Join-Path $InputRoot 'host.json'
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"

function Read-Json([string]$Path) {
    Get-Content -Raw -Encoding UTF8 -LiteralPath $Path | ConvertFrom-Json
}

function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}

function File-Hash([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

$Manifest = Read-Json $ManifestPath
$HostConfig = Read-Json $HostConfigPath
if ((Split-Path -Leaf $ReferenceRoot) -ne $Manifest.reference_batch -or
    (Split-Path -Leaf $TeacherRoot) -ne $Manifest.teacher_targets_batch -or
    $HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias) { throw 'Unexpected reference batches or host' }
foreach ($Root in $ReferenceRoot,$TeacherRoot) {
    $Prior = Read-Json (Join-Path $Root 'cases.json')
    if ($Prior.baseline_provenance -ne $Manifest.baseline_provenance -or
        $Prior.t4a_provenance -ne $Manifest.t4a_provenance -or
        $Prior.t4_target_provenance -ne $Manifest.t4_target_provenance) { throw "Unexpected provenance: $Root" }
}
$PriorTeacher = Read-Json (Join-Path $TeacherRoot 'cases.json')
if ($PriorTeacher.target_archive_batch -ne $Manifest.target_archive_batch -or
    $PriorTeacher.reference_batch -ne $Manifest.reference_batch) { throw 'Unexpected teacher preparation archive' }
if ((Read-Json (Join-Path $ReferenceRoot 'cases.json')).robust_reference_batch -ne $Manifest.h3_provenance) {
    throw 'Unexpected H3 archive provenance'
}

$DeployDir = if ($PackageOnly) { $env:TEMP } else { Join-Path $ProjectRoot 'deploy' }
$Staging = Join-Path $DeployDir $Batch
if (Test-Path -LiteralPath $Staging) { throw "Staging already exists: $Staging" }
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $ProjectRoot 'project') -Destination $Staging
foreach ($File in 'batch.py','status_remote.py','prepare_t4_targets.py','prepare_robust_hybrik.py','prepare_teacher_targets.py',
    'analyze_t4.py','analyze_dose.py','analyze_robust_hybrik.py','evaluate_uncorrected.py','test_t4_projection_cpu.py',
    'test_teacher_targets_cpu.py','run_pose_hypotheses.py','run_teacher_benchmark.py','teacher_benchmark_common.py',
    'analyze_teacher_benchmark.py','prepare_t4m_nrdf.py','analyze_t4m_nrdf_truth.py','test_t4m_nrdf_cpu.py',
    'test_h3m5_cpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath $ManifestPath,(Join-Path $ReferenceRoot 'text_conditions.npz') -Destination $Staging
Copy-Item -LiteralPath $HostConfigPath -Destination (Join-Path $Staging 'host.json')
Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot 'source_pose') -Destination $Staging
if ($CocoCaseCrops) {
    Copy-Item -LiteralPath $CocoCaseCrops -Destination (Join-Path $Staging 'coco_case_crops.json')
}
[IO.File]::WriteAllText((Join-Path $Staging 'gpu_mode.json'), '{"mode":"auto"}' + "`n", $Utf8)

foreach ($Case in $Manifest.cases) {
    $CasePath = $Case.Replace('/','\')
    $Flat = $Case.Replace('/','_')
    foreach ($Relative in "cases\$CasePath","reference_b0\$Flat","reference_t4a\$Flat") {
        $Parent = Split-Path -Parent (Join-Path $Staging $Relative)
        New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $ReferenceRoot $Relative) -Destination $Parent
    }
    $H3Source = Join-Path $ReferenceRoot "reference_d0_h3\$Flat"
    $H3Dest = Join-Path $Staging "reference_d0_h3\$Flat"
    $H3Inputs = Join-Path $H3Dest 'package\inputs'
    New-Item -ItemType Directory -Path $H3Inputs | Out-Null
    Copy-Item -LiteralPath (Join-Path $H3Source 'protocol.json'),(Join-Path $H3Source 'pose_complete.json') -Destination $H3Dest
    Copy-Item -LiteralPath (Join-Path $H3Source 'package\inputs\mask.png') -Destination $H3Inputs
    New-Item -ItemType Directory -Path (Join-Path $H3Dest 'runs'),(Join-Path $H3Dest 'observations') | Out-Null
    $TargetSource = Join-Path $TeacherRoot "targets\$CasePath"
    $TargetDest = Join-Path $Staging "targets\$CasePath"
    $Prepared = Read-Json (Join-Path $TargetSource 'prepare_complete.json')
    New-Item -ItemType Directory -Path $TargetDest | Out-Null
    Copy-Item -LiteralPath (Join-Path $TargetSource 'prepare_complete.json') -Destination $TargetDest
    foreach ($Entry in $Prepared.sha256.PSObject.Properties) {
        $Relative = $Entry.Name.Replace('/','\')
        $Source = Join-Path $TargetSource $Relative
        $Dest = Join-Path $TargetDest $Relative
        if ((File-Hash $Source) -ne $Entry.Value) { throw "Archived target hash mismatch: $Source" }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Dest
    }
    $RawSource = Join-Path $TeacherRoot "teacher_readings\$CasePath"
    $RawDest = Join-Path $Staging "teacher_readings\$CasePath"
    $RawInventory = Read-Json (Join-Path $RawSource 'inventory.json')
    $InputName = Join-Path $Staging "cases\$CasePath\inputs\available_rgb.png"
    $PriorCase = Join-Path $TeacherRoot "outputs\stage1\$Flat"
    $PriorDest = Join-Path $Staging "reference_teacher_targets\$CasePath"
    New-Item -ItemType Directory -Path $PriorDest | Out-Null
    Copy-Item -LiteralPath (Join-Path $PriorCase 'protocol.json'),(Join-Path $PriorCase 'pose_complete.json') -Destination $PriorDest
    $PriorInputs = Join-Path $PriorDest 'package\inputs'
    New-Item -ItemType Directory -Path $PriorInputs | Out-Null
    Copy-Item -LiteralPath (Join-Path $PriorCase 'package\inputs\mask.png') -Destination $PriorInputs
    $PriorTargets = Join-Path $TargetSource 'teacher_targets'
    $PriorTargetInventory = (Read-Json (Join-Path $PriorTargets 'complete.json')).sha256
    Copy-Item -Recurse -LiteralPath $PriorTargets -Destination (Join-Path $PriorDest 'targets')
    foreach ($Seed in 100,101) {
        $H3Tag = "H3_t4a_moving_nrdf_seed$Seed"
        $H3Run = Join-Path $H3Source "runs\$H3Tag"
        if ((Read-Json (Join-Path $H3Run 'complete.json')).final_sha256 -ne
            (File-Hash (Join-Path $H3Run 'final_composited.png'))) { throw "Archived H3 final differs: $Case/$H3Tag" }
        foreach ($Relative in "runs\$H3Tag","observations\$H3Tag") {
            Copy-Item -Recurse -LiteralPath (Join-Path $H3Source $Relative) -Destination (Join-Path $H3Dest $Relative)
        }
        $B0Tag = "B0_sdxl_baseline_seed$Seed"
        $B0 = Join-Path $Staging "reference_b0\$Flat\runs\$B0Tag\final_composited.png"
        $T4a = Join-Path $Staging "reference_t4a\$Flat\runs\T4a_fixed_every5_seed$Seed\final_composited.png"
        $T4aHash = File-Hash $T4a
        $B0Hash = File-Hash $B0
        $T4aConsensus = Read-Json (Join-Path $TargetDest "seed$Seed\t4a_final_consensus.json")
        $B0Consensus = Read-Json (Join-Path $TargetDest "seed$Seed\b0_final_consensus.json")
        if ($T4aHash -ne $T4aConsensus.image_sha256 -or $B0Hash -ne $B0Consensus.image_sha256) {
            throw "Reference image differs from frozen diagnostics: $Case seed $Seed"
        }
        foreach ($Label in 'T4m','T4r','T4h','T4d') {
            $Tag = "${Label}_seed$Seed"
            $PriorRun = Join-Path $PriorCase "runs\$Tag"
            $PriorRunDest = Join-Path $PriorDest "runs\$Tag"
            New-Item -ItemType Directory -Path $PriorRunDest | Out-Null
            $Complete = Read-Json (Join-Path $PriorRun 'complete.json')
            if ($Complete.final_sha256 -ne (File-Hash (Join-Path $PriorRun 'final_composited.png'))) {
                throw "Archived final image differs from run: $Case/$Tag"
            }
            Copy-Item -LiteralPath (Join-Path $PriorRun 'complete.json'),(Join-Path $PriorRun 'final_composited.png') -Destination $PriorRunDest
            $SourceName = @{T4m='b0_median';T4r='hybrik_raw';T4h='humr_mode';T4d='dposer_medoid'}[$Label]
            foreach ($Kind in 'png','json') {
                $Relative = "seed$Seed/target_$SourceName.$Kind"
                $Frozen = Join-Path $PriorTargets $Relative
                $Used = Join-Path $PriorCase "package\inputs\t4_target_${SourceName}_seed$Seed.$Kind"
                $Digest = $PriorTargetInventory.PSObject.Properties[$Relative].Value
                if ($Digest -ne (File-Hash $Frozen) -or $Digest -ne (File-Hash $Used)) {
                    throw "Archived fixed target differs from generation: $Case/$Tag/$Kind"
                }
            }
        }
        $PriorObservations = Join-Path $PriorDest 'observations'
        New-Item -ItemType Directory -Force -Path $PriorObservations | Out-Null
        Copy-Item -Recurse -LiteralPath (Join-Path $PriorCase "observations\T4m_seed$Seed") -Destination $PriorObservations
        $Pair = @{b0_final = $B0Hash}
        if ($Seed -eq 100) { $Pair.input = File-Hash $InputName }
        foreach ($SourceName in $Pair.Keys) {
            $TargetRecord = "seed$Seed/target_$SourceName.json"
            $Readings = "seed$Seed/teacher_$SourceName.npz"
            $RawRecord = Read-Json (Join-Path $RawSource $TargetRecord)
            if ($RawRecord.source_sha256 -ne $Pair[$SourceName] -or $RawRecord.teacher.source_skeleton_used) {
                throw "Raw HybrIK reading has unexpected provenance: $RawSource/$TargetRecord"
            }
            New-Item -ItemType Directory -Force -Path (Join-Path $RawDest "seed$Seed") | Out-Null
            foreach ($Relative in $TargetRecord,$Readings) {
                $Source = Join-Path $RawSource $Relative
                if ((File-Hash $Source) -ne $RawInventory.PSObject.Properties[$Relative].Value) {
                    throw "Archived HybrIK reading hash mismatch: $Source"
                }
                Copy-Item -LiteralPath $Source -Destination (Join-Path $RawDest $Relative)
            }
        }
    }
    if ($RawInventory.'seed100/teacher_input.npz' -ne $Prepared.sha256.'seed100/teacher_input.npz') {
        throw "Raw HybrIK input differs from T4a's source reading: $Case"
    }
    Copy-Item -LiteralPath (Join-Path $RawSource 'inventory.json') -Destination $RawDest
}

$Python = Quote-Posix ($HostConfig.paths.conda_envs + '/readout_sdxl/bin/python')
$EvalPython = Quote-Posix ($HostConfig.paths.conda_envs + '/readout/bin/python')
$Launcher = @(
    'set -eu'
    'test ! -e launch.json'
    'export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1'
    'mkdir -p agent/tmp'
    "CUDA_VISIBLE_DEVICES='' $Python -u -B test_t4m_nrdf_cpu.py --batch . > cpu_test.log 2>&1"
    "grep -Fxq 'ALL PASSED' cpu_test.log"
    "$Python -u -B prepare_t4m_nrdf.py . > teacher_preparation.log 2>&1"
    "exec $Python -u -B batch.py"
)
[IO.File]::WriteAllText((Join-Path $Staging 'launch_t4m_nrdf.sh'), ($Launcher -join "`n") + "`n", $Utf8)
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

$Analyze = "$EvalPython -B analyze_robust_hybrik.py . --source-pose-dir source_pose"
if ($CocoCaseCrops) { $Analyze += ' --coco-case-crops coco_case_crops.json' }
$Receipt = @{remote_base=$RemoteBase;batch=$Batch;host_alias=$HostAlias;analyze=$Analyze;deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $ProjectRoot 'agent\experiments\20261126_t4m_nrdf\deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
if ($Launch) {
    & $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && flock -n preparation.lock bash launch_t4m_nrdf.sh"
    if ($LASTEXITCODE -ne 0) { throw "Launch failed. Check $RemoteRoot/cpu_test.log, teacher_preparation.log and failure.json" }
}
