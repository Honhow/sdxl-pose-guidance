param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('^kp25d_oracle_[0-9]{8}_[0-9]{6}_ws2$')]
    [string]$Batch = ('kp25d_oracle_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [string]$ResultsRoot = 'D:\Abschlussarbeit',
    [ValidateRange(24576,28610)][int]$MinFreeMiB = 24576
)

$ErrorActionPreference = 'Stop'
if ($PackageOnly -and $Launch) { throw '-PackageOnly and -Launch are mutually exclusive' }
$Root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$ResultsRoot = (Resolve-Path -LiteralPath $ResultsRoot).Path
if ([IO.Path]::GetPathRoot($Root) -ne 'D:\' -or [IO.Path]::GetPathRoot($ResultsRoot) -ne 'D:\') {
    throw 'Packaging and source archives require D:'
}
$Scratch = Join-Path $Root 'agent/tmp'
New-Item -ItemType Directory -Force -Path $Scratch | Out-Null
$env:TEMP = $Scratch
$env:TMP = $Scratch
$Staging = Join-Path $Scratch $Batch
$Archive = Join-Path $Scratch ($Batch + '.tgz')
$Utf8 = [Text.UTF8Encoding]::new($false)

function Write-Json([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 14) + "`n", $Utf8)
}

function Copy-IntoStage([string]$Source, [string]$Relative) {
    $Target = Join-Path $Staging $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Target) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Target
}

function Invoke-Bounded([string]$File, [string]$Arguments, [int]$Seconds, [string]$Operation) {
    $Process = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru -WindowStyle Hidden
    if (-not $Process.WaitForExit($Seconds * 1000)) {
        $Process.Kill()
        throw "$Operation timed out after $Seconds seconds"
    }
    if ($Process.ExitCode -ne 0) { throw "$Operation failed with exit code $($Process.ExitCode)" }
}

function Copy-Reference([string]$Source, [string]$Group, [string]$Label, [string]$Stem, [string]$GifSource) {
    $Dest = "references/$Group/$Stem"
    foreach ($File in 'protocol.json','pose_complete.json') { Copy-IntoStage "$Source/$File" "$Dest/$File" }
    foreach ($Seed in 100,101) {
        $Tag = "${Label}_seed$Seed"
        foreach ($File in 'complete.json','final_composited.png') {
            Copy-IntoStage "$Source/runs/$Tag/$File" "$Dest/runs/$Tag/$File"
        }
        $Record = Get-Content -LiteralPath "$Source/runs/$Tag/complete.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        $GifRoot = $Source
        if ($GifSource -and -not (Test-Path -LiteralPath "$Source/gifs/${Tag}_full.gif")) {
            $GifRecord = Get-Content -LiteralPath "$GifSource/runs/$Tag/complete.json" -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($Record.final_sha256 -ne $GifRecord.final_sha256) { throw "GIF trajectory differs for $Tag ($Stem)" }
            $GifRoot = $GifSource
        }
        foreach ($Suffix in 'full','steps040-060') {
            $Gif = "gifs/${Tag}_$Suffix.gif"
            if (Test-Path -LiteralPath "$GifRoot/$Gif") { Copy-IntoStage "$GifRoot/$Gif" "$Dest/$Gif" }
        }
    }
}

if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) {
    throw "Local package already exists: $Batch"
}
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $Root 'project') -Destination $Staging
foreach ($File in 'kp25d_oracle_batch.py','prepare_kp25d_oracle.py','test_kp25d_oracle_cpu.py',
    'evaluate_d0_pose2d.py','evaluate_uncorrected.py','analyze_dose.py','evaluate_kp25d.py',
    'evaluate_bone3d.py','prepare_bone3d_data.py','bone3d_eft.py','kp25d_data.py','kp25d_v2_gpu.py') {
    Copy-IntoStage (Join-Path $PSScriptRoot $File) $File
}
Copy-IntoStage (Join-Path $PSScriptRoot 'status_kp25d_oracle.py') 'status_remote.py'
$Launcher = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'launch_kp25d_oracle.sh')
[IO.File]::WriteAllText((Join-Path $Staging 'launch_kp25d_oracle.sh'), $Launcher.Replace([string][char]13, ''), $Utf8)

$Pose2d = Join-Path $ResultsRoot '1202/readout_pose2d_20261129_063949_ws2'
$Sx = Join-Path $ResultsRoot '1202/sx_pose2d_20261202_053142_ws2'
$Bone3d = Join-Path $ResultsRoot '1128/readout_bone3d_20261127_015607_ws2'
$Baseline = Join-Path $ResultsRoot '1118/ws1_frozen_rerun_20261118_152243'
$T4a = Join-Path $ResultsRoot '1120/t4_teacher_oracle_20261119_141448_ws1'
$O1 = Join-Path $ResultsRoot '1123/official_rg_20261123_030107_ws2'
Copy-IntoStage "$Bone3d/case_labels.json" 'clean_case_labels.json'
Copy-IntoStage "$Bone3d/data.json" 'clean_case_data.json'
Copy-IntoStage "$Pose2d/source_pose/ann_477320.json" 'source_pose/ann_477320.json'
foreach ($Case in 'ann_430225/lower_right_region','ann_477320/arm') {
    $Stem = $Case.Replace('/','_')
    foreach ($File in 'reference.json','frozen_conditioning.npz','inputs/available_rgb.png','inputs/mask.png','inputs/noise_fields.npz') {
        Copy-IntoStage "$Sx/cases/$Case/$File" "cases/$Case/$File"
    }
    Copy-Reference "$Pose2d/reference_b0/$Stem" 'B0_sdxl_baseline' 'B0_sdxl_baseline' $Stem "$Baseline/outputs/stage1/$Stem"
    Copy-Reference "$Pose2d/reference_t4a/$Stem" 'T4a_off' 'T4a_fixed_every5' $Stem "$T4a/outputs/stage1/$Stem"
    Copy-IntoStage "$Pose2d/reference_t4a/$Stem/visible_pose_hybrik.json" "references/T4a_off/$Stem/visible_pose.json"
    Copy-Reference "$Pose2d/outputs/stage2/$Stem" 'T4a_P2f' 'T4a_P2f' $Stem ''
    $SxStage = if ($Case.StartsWith('ann_430225/')) { 'stage1' } else { 'stage23' }
    Copy-Reference "$Sx/outputs/$SxStage/$Stem" 'T4at1_off' 'T4at1_off' $Stem ''
    if (Test-Path -LiteralPath "$O1/outputs/stage1/$Stem/protocol.json") {
        Copy-Reference "$O1/outputs/stage1/$Stem" 'O1' 'O1_t4a_official' $Stem ''
    }
}

$HostConfig = Get-Content -LiteralPath (Join-Path $Root 'inputs/t4/host_ws2.json') -Raw -Encoding UTF8 | ConvertFrom-Json
Write-Json (Join-Path $Staging 'host.json') $HostConfig
$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
Invoke-Bounded $Tar "--exclude=__pycache__ -czf `"$Archive`" -C `"$Staging`" ." 540 'Archiving the oracle batch'
Write-Host "Packaged $Archive"
if ($PackageOnly) { return }

$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$Checkpoint = "$RemoteBase/readout_kp25d_v2_20261129_060311_ws2/kp25d_v2_best.pt"
$EnvRoot = $HostConfig.paths.conda_envs
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$Options = '-o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ConnectTimeout=20 -o ServerAliveInterval=20 -o ServerAliveCountMax=3'
$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
$Prepare = "$StorageCheck && test -s '$Checkpoint' && mkdir '$RemoteRoot'"
Invoke-Bounded $Ssh "$Options $HostAlias `"$Prepare`"" 90 'Creating the ws2 batch directory'
Invoke-Bounded $Scp "$Options `"$Archive`" `"${HostAlias}:$RemoteRoot/code.tgz`"" 540 'Uploading the oracle batch'
$Extract = "cd '$RemoteRoot' && timeout 480 tar xzf code.tgz && ln -s '$Checkpoint' kp25d_v2_best.pt"
Invoke-Bounded $Ssh "$Options $HostAlias `"$Extract`"" 540 'Extracting the oracle batch'

if ($Launch) {
    $Command = "cd '$RemoteRoot' && (nohup flock -n launch.lock bash '$RemoteRoot/launch_kp25d_oracle.sh' " +
        "'$EnvRoot/readout_sdxl/bin/python' '$EnvRoot/readout/bin/python' '$EnvRoot/hybrik/bin/python' " +
        "$MinFreeMiB >> launcher.log 2>&1 < /dev/null &)"
    Invoke-Bounded $Ssh "$Options $HostAlias `"$Command`"" 90 'Launching the oracle batch'
}
$Receipt = @{remote_base=$RemoteBase; batch=$Batch; host_alias=$HostAlias; analyze='';
    deployed_at=(Get-Date).ToString('o')}
Write-Json (Join-Path $Root 'agent/experiments/20261203_kp25d_oracle/deploy.json') $Receipt
Write-Host "Remote batch: $RemoteRoot"
