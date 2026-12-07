param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [switch]$Relay,
    [ValidatePattern('^readout_nocontext_[0-9]{8}_[0-9]{6}_ws2$')]
    [string]$Batch = ('readout_nocontext_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [string]$ResultsRoot = 'D:\Abschlussarbeit',
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$Ws1 = 'ws1auto',
    [Alias('HostAlias')][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$Ws2 = 'ws2auto',
    [ValidatePattern('^/[A-Za-z0-9_./-]+$')][string]$BaseSnapshot,
    [ValidateRange(16384,22528)][int]$TrainMinFreeMiB = 20480,
    [ValidateRange(22528,28610)][int]$EvalMinFreeMiB = 22528,
    [ValidateRange(24576,28610)][int]$GuidanceMinFreeMiB = 24576
)

$ErrorActionPreference = 'Stop'
if (([int]$Launch.IsPresent + [int]$PackageOnly.IsPresent + [int]$Relay.IsPresent) -gt 1) {
    throw 'Choose one of -Launch, -PackageOnly or -Relay'
}
$Root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$ResultsRoot = (Resolve-Path -LiteralPath $ResultsRoot).Path
if ([IO.Path]::GetPathRoot($Root) -ne 'D:\' -or [IO.Path]::GetPathRoot($ResultsRoot) -ne 'D:\') {
    throw 'Packaging, archives and relay files require D:'
}
$Scratch = Join-Path $Root 'agent/tmp'
New-Item -ItemType Directory -Force -Path $Scratch | Out-Null
$env:TEMP = $Scratch
$env:TMP = $Scratch
$Staging = Join-Path $Scratch $Batch
$Archive = Join-Path $Scratch ($Batch + '.tgz')
$Utf8 = [Text.UTF8Encoding]::new($false)
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$Options = '-o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ConnectTimeout=20 -o ServerAliveInterval=20 -o ServerAliveCountMax=3'
$Ws1Root = "/home/haohong/pg_experiments/sdxl_hybrik_action6_s1_black_wider_v1/$Batch"
$Ws2Root = "/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1/$Batch"
$EnvRoot = '/home/haohong/miniconda3/envs'
$Python = "$EnvRoot/readout_sdxl/bin/python"

function Read-Json([string]$Path) {
    Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
}
function Write-Json([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 20) + "`n", $Utf8)
}
function Sha256([string]$Path) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}
function Copy-IntoStage([string]$Source, [string]$Relative) {
    $Target = Join-Path $Staging $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Target) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Target
}
function Invoke-Bounded([string]$File, [string]$Arguments, [int]$Seconds, [string]$Operation, [switch]$ReturnExitCode) {
    $Process = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru -WindowStyle Hidden
    if (-not $Process.WaitForExit($Seconds * 1000)) {
        $Process.Kill()
        $Process.WaitForExit()
        throw "$Operation timed out after $Seconds seconds"
    }
    if ($ReturnExitCode) { return $Process.ExitCode }
    if ($Process.ExitCode -ne 0) { throw "$Operation failed with exit code $($Process.ExitCode)" }
}
function Invoke-Remote([string]$Alias, [string]$Command, [int]$Seconds, [switch]$ReturnExitCode) {
    Invoke-Bounded $Ssh "$Options $Alias `"$Command`"" $Seconds "SSH on $Alias" -ReturnExitCode:$ReturnExitCode
}
function Start-RemoteBatch([string]$Alias, [string]$RemoteRoot, [string]$Mode) {
    $Snapshot = if ($Mode -eq 'ws1' -and $BaseSnapshot) { "env POSEGUIDANCE_BASE_SNAPSHOT='$BaseSnapshot' " } else { '' }
    $Command = "cd '$RemoteRoot' && (nohup ${Snapshot}flock -n launch.lock bash '$RemoteRoot/launch_readout_nocontext.sh' " +
        "$Mode '$Python' '$EnvRoot/readout/bin/python' '$EnvRoot/hybrik/bin/python' " +
        "$TrainMinFreeMiB $EvalMinFreeMiB $GuidanceMinFreeMiB >> launcher.log 2>&1 < /dev/null &)"
    Invoke-Remote $Alias $Command 90
}
function Wait-RemoteBundle([string]$Alias, [string]$RemoteRoot, [string]$Name) {
    $Deadline = (Get-Date).AddDays(7)
    $Stopped = 0
    while ((Get-Date) -lt $Deadline) {
        $Code = Invoke-Remote $Alias ("cd '$RemoteRoot' && " +
            "if test -s '$Name.sha256'; then exit 0; fi; " +
            "if flock -n launch.lock true; then exit 2; else exit 1; fi") 90 -ReturnExitCode
        if ($Code -eq 0) { return }
        if ($Code -eq 2) {
            $Stopped++
            if ($Stopped -ge 3) { throw "$Alias launcher stopped before writing $Name.sha256. See $RemoteRoot/launcher.log" }
            Start-Sleep -Seconds 5
        } elseif ($Code -in 1,255) {
            $Stopped = 0
            Start-Sleep -Seconds 60
        } else {
            throw "Bundle status check failed on $Alias with exit code $Code"
        }
    }
    throw "Timed out waiting for $Name on $Alias"
}
function Send-VerifiedBundle([string]$SourceAlias, [string]$From, [string]$DestinationAlias,
    [string]$To, [string]$Name, [string]$Action, [string]$Marker) {
    $Code = Invoke-Remote $DestinationAlias "test -s '$To/$Marker'" 90 -ReturnExitCode
    if ($Code -eq 0) { return }
    if ($Code -ne 1) { throw "Could not check the transfer marker on $DestinationAlias" }
    Wait-RemoteBundle $SourceAlias $From $Name
    $Bundle = Join-Path $Staging "$Name.tar"
    $Receipt = Join-Path $Staging "$Name.sha256"
    Invoke-Bounded $Scp "$Options `"${SourceAlias}:$From/$Name.sha256`" `"$Receipt`"" 180 "Downloading $Name hash"
    $Expected = (Get-Content -LiteralPath $Receipt -Raw).Trim()
    if ($Expected -cnotmatch '^[0-9a-f]{64}$') { throw "Invalid $Name hash" }
    if (-not (Test-Path -LiteralPath $Bundle) -or (Sha256 $Bundle) -ne $Expected) {
        Invoke-Bounded $Scp "$Options `"${SourceAlias}:$From/$Name.tar`" `"$Bundle`"" 28800 "Downloading $Name"
        if ((Sha256 $Bundle) -ne $Expected) { throw "Local bundle hash mismatch for $Name" }
    }
    Invoke-Bounded $Scp "$Options `"$Bundle`" `"${DestinationAlias}:$To/$Name.tar`"" 28800 "Uploading $Name"
    $Command = "cd '$To' && echo '$Expected  $Name.tar' | sha256sum --check && tar -xf '$Name.tar' && " +
        "PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=project/runtime:project:. '$Python' -B nocontext_transfer.py . '$Action'"
    Invoke-Remote $DestinationAlias $Command 14400
}

if ($Relay) {
    $Lock = [IO.File]::Open((Join-Path $Staging 'relay.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    try {
        Send-VerifiedBundle $Ws2 $Ws2Root $Ws1 $Ws1Root 'training_inputs' 'verify_training' 'training_inputs_verified.json'
        if ((Invoke-Remote $Ws1 "test -s '$Ws1Root/base_heads.sha256'" 90 -ReturnExitCode) -ne 0) {
            Start-RemoteBatch $Ws1 $Ws1Root 'ws1'
        }
        Send-VerifiedBundle $Ws1 $Ws1Root $Ws2 $Ws2Root 'base_heads' 'import_base' 'base_transfer_complete.json'
        Write-Host "Verified base heads on $Ws2 at $Ws2Root"
    } finally {
        $Lock.Dispose()
    }
    return
}

if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) {
    throw "Local package already exists: $Batch"
}
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $Root 'project') -Destination $Staging
foreach ($File in 'nocontext_batch.py','nocontext_transfer.py','evaluate_readout_nocontext.py','test_readout_nocontext_cpu.py',
    'test_readout_skel25d_cpu.py','skel25d_data.py','skel25d_batch.py','evaluate_skel25d.py',
    'prepare_kp25d_oracle.py','kp25d_oracle_batch.py','pose2d_data.py','evaluate_pose2d.py','evaluate_bone3d.py',
    'evaluate_kp25d.py','evaluate_kp25d_v2.py','kp25d_data.py','kp25d_v2_data.py','kp25d_v2_gpu.py',
    'pose2d_gpu.py','bone3d_eft.py','prepare_bone3d_data.py','probe_readout_skeleton.py',
    'evaluate_d0_pose2d.py','evaluate_uncorrected.py','analyze_dose.py') {
    Copy-IntoStage (Join-Path $PSScriptRoot $File) $File
}
Copy-IntoStage (Join-Path $PSScriptRoot 'status_readout_nocontext.py') 'status_remote.py'
$Launcher = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'launch_readout_nocontext.sh')
[IO.File]::WriteAllText((Join-Path $Staging 'launch_readout_nocontext.sh'), $Launcher.Replace([string][char]13, ''), $Utf8)

$Skel = Join-Path $ResultsRoot '1205/readout_skel25d_20261204_012304_ws2'
$Pose = Join-Path $ResultsRoot '1202/readout_pose2d_20261129_063949_ws2'
$SourceHashes = @{}
$PriorTrainFiles = @('source.json','eft_paths.json','P2b_config.json','depth_config.json',
    'labels/train.json','labels/train_depth.json','labels/validation.json','labels/validation_depth.json')
foreach ($File in $PriorTrainFiles) {
    Copy-IntoStage "$Skel/$File" $File
    $SourceHashes[$File] = Sha256 "$Skel/$File"
}
foreach ($File in 'labels/test.json','labels/test_depth.json','source_pose/ann_477320.json') {
    Copy-IntoStage "$Skel/$File" $File
}
foreach ($Label in 'S25a','S25b') { Copy-IntoStage "$Skel/$Label/config.json" "prior_skel25d/${Label}_config.json" }
foreach ($File in 'coco_protocol.json','coco_sparse_mse.csv','latent_swap_joint_pixels.csv','latent_swap_pairs.csv') {
    Copy-IntoStage "$Pose/analysis/$File" "prior_pose2d/$File"
}
foreach ($File in 'coco_protocol.json','coco_sparse_mse.csv','coco_depth.csv','latent_swap_depth.csv','latent_swap_rgb.csv','latent_swap_pairs.csv') {
    Copy-IntoStage "$Skel/analysis/$File" "prior_skel25d/$File"
}
Copy-IntoStage "$Pose/P2f/best.pt" 'checkpoints/P2f.pt'
$P2fHash = Sha256 "$Pose/P2f/best.pt"
Write-Json (Join-Path $Staging 'checkpoint_sources.json') @{P2f=@{batch=(Split-Path -Leaf $Pose); sha256=$P2fHash}}

$Official = $null
foreach ($Case in 'ann_430225/lower_right_region','ann_477320/arm') {
    $Flat = $Case.Replace('/','_')
    foreach ($File in 'reference.json','frozen_conditioning.npz','inputs/available_rgb.png','inputs/mask.png','inputs/noise_fields.npz') {
        Copy-IntoStage "$Skel/cases/$Case/$File" "cases/$Case/$File"
    }
    foreach ($File in 'teacher.json','joints.npz','oracle_pose.png','oracle_on_original.png','depth_targets.npz','depth_teacher.json','skeleton_depth.png') {
        Copy-IntoStage "$Skel/targets/$Case/$File" "targets/$Case/$File"
    }
    $T4o = (Read-Json "$Skel/references/T4o_off/$Flat/protocol.json").head_sha256.official
    if ($Official -and $Official -ne $T4o) { throw 'T4o_off official checkpoint differs across cases' }
    $Official = $T4o
    foreach ($Label in 'B0_sdxl_baseline','T4o_off','K25o','P2bo','S25a','S25a_d','S25b','S25b_rgb') {
        $InputGroup = if ($Label -in 'B0_sdxl_baseline','T4o_off','K25o') { "$Skel/references/$Label/$Flat" } else { "$Skel/outputs/stage1/$Flat" }
        $OutputGroup = "references/$Label/$Flat"
        foreach ($File in 'protocol.json','pose_complete.json') { Copy-IntoStage "$InputGroup/$File" "$OutputGroup/$File" }
        foreach ($Seed in 100,101) {
            $Tag = "${Label}_seed$Seed"
            foreach ($File in "runs/$Tag/complete.json","runs/$Tag/final_composited.png","final_hybrik/$Tag.json",
                "gifs/${Tag}_full.gif","gifs/${Tag}_steps040-060.gif") {
                Copy-IntoStage "$InputGroup/$File" "$OutputGroup/$File"
            }
            if ($Label -ne 'B0_sdxl_baseline') {
                foreach ($Step in (0..99)) {
                    $Relative = "observations/$Tag/step_" + $Step.ToString('000') + '.json'
                    Copy-IntoStage "$InputGroup/$Relative" "$OutputGroup/$Relative"
                }
            }
        }
    }
    Copy-IntoStage "$Skel/references/T4o_off/$Flat/visible_pose.json" "references/T4o_off/$Flat/visible_pose.json"
}
if ($Official -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing official checkpoint hash in T4o_off' }
Write-Json (Join-Path $Staging 'input_sources.json') @{skel25d_sha256=$SourceHashes; official_sha256=$Official}
Copy-IntoStage (Join-Path $Root 'inputs/t4/host_ws2.json') 'host.json'
$Ws1Config = Read-Json (Join-Path $Root 'inputs/ws1-frozen-rerun/host.json')
$Ws1Config.paths.spatial_head = "$Ws1Root/checkpoints/official_pose.pt"
Write-Json (Join-Path $Staging 'host_ws1.json') $Ws1Config

$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
Invoke-Bounded $Tar "--exclude=__pycache__ -czf `"$Archive`" -C `"$Staging`" ." 1200 'Archiving the no-context batch'
Write-Host "Packaged $Archive"
if ($PackageOnly) { return }

$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
Invoke-Remote $Ws2 "$StorageCheck && mkdir '$Ws2Root'" 90
Invoke-Remote $Ws1 "mkdir '$Ws1Root'" 90
foreach ($Target in @(@{Alias=$Ws2; Path=$Ws2Root}, @{Alias=$Ws1; Path=$Ws1Root})) {
    $Alias = $Target.Alias
    $RemoteRoot = $Target.Path
    Invoke-Bounded $Scp "$Options `"$Archive`" `"${Alias}:$RemoteRoot/code.tgz`"" 1800 "Uploading code to $Alias"
    Invoke-Remote $Alias "cd '$RemoteRoot' && tar xzf code.tgz" 1200
}
Invoke-Remote $Ws1 "cd '$Ws1Root' && cp host_ws1.json host.json" 90
if ($Launch) {
    Start-RemoteBatch $Ws2 $Ws2Root 'ws2'
    $Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Relay -Batch $Batch -Ws1 $Ws1 -Ws2 $Ws2 " +
        "-TrainMinFreeMiB $TrainMinFreeMiB -EvalMinFreeMiB $EvalMinFreeMiB -GuidanceMinFreeMiB $GuidanceMinFreeMiB"
    if ($BaseSnapshot) { $Arguments += " -BaseSnapshot $BaseSnapshot" }
    $PowerShell = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    Start-Process -FilePath $PowerShell -ArgumentList $Arguments -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $Staging 'relay.log') -RedirectStandardError (Join-Path $Staging 'relay.err.log')
}
Write-Host "ws2 result batch $Ws2Root"
Write-Host "ws1 base training $Ws1Root"
$Receipt = @{remote_base=(Split-Path -Parent $Ws2Root).Replace('\','/'); batch=$Batch; host_alias=$Ws2; analyze='';
    ws1_host_alias=$Ws1; ws1_batch_root=$Ws1Root; deployed_at=(Get-Date).ToString('o')}
Write-Json (Join-Path $Root 'agent/experiments/20261206_readout_nocontext/deploy.json') $Receipt
