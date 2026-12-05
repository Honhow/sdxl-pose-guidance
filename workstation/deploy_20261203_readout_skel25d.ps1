param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('^readout_skel25d_[0-9]{8}_[0-9]{6}_ws2$')]
    [string]$Batch = ('readout_skel25d_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [string]$ResultsRoot = 'D:\Abschlussarbeit',
    [ValidateRange(20480,28610)][int]$TrainMinFreeMiB = 20480,
    [ValidateRange(22528,28610)][int]$EvalMinFreeMiB = 22528,
    [ValidateRange(24576,28610)][int]$GuidanceMinFreeMiB = 24576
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

function Read-Json([string]$Path) {
    Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
}
function Write-Json([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 20) + "`n", $Utf8)
}
function Copy-IntoStage([string]$Source, [string]$Relative) {
    $Target = Join-Path $Staging $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Target) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Target
}
function Sha256([string]$Path) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}
function Invoke-Bounded([string]$File, [string]$Arguments, [int]$Seconds, [string]$Operation) {
    $Process = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru -WindowStyle Hidden
    if (-not $Process.WaitForExit($Seconds * 1000)) {
        $Process.Kill()
        throw "$Operation timed out after $Seconds seconds"
    }
    if ($Process.ExitCode -ne 0) { throw "$Operation failed with exit code $($Process.ExitCode)" }
}

$Oracle = Join-Path $ResultsRoot '1203/kp25d_oracle_20261203_071654_ws2'
$Pose2d = Join-Path $ResultsRoot '1202/readout_pose2d_20261129_063949_ws2'
$Kp = Join-Path $ResultsRoot '1130/readout_kp25d_v2_20261129_060311_ws2'
$Z1n = Join-Path $ResultsRoot '1123/depth_readout_20261122_220054_ws1'
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) {
    throw "Local package already exists: $Batch"
}
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $Root 'project') -Destination $Staging
foreach ($File in 'skel25d_data.py','prepare_skel25d_oracle.py','evaluate_skel25d.py','skel25d_batch.py',
    'test_readout_skel25d_cpu.py','prepare_kp25d_oracle.py','kp25d_oracle_batch.py','pose2d_data.py',
    'evaluate_pose2d.py','evaluate_bone3d.py','evaluate_kp25d.py','evaluate_kp25d_v2.py','kp25d_data.py',
    'kp25d_v2_data.py','kp25d_v2_gpu.py','pose2d_gpu.py','bone3d_eft.py','prepare_bone3d_data.py',
    'probe_readout_skeleton.py','evaluate_d0_pose2d.py','evaluate_uncorrected.py','analyze_dose.py') {
    Copy-IntoStage (Join-Path $PSScriptRoot $File) $File
}
Copy-IntoStage (Join-Path $PSScriptRoot 'status_readout_skel25d.py') 'status_remote.py'
$LaunchSource = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'launch_readout_skel25d.sh')
[IO.File]::WriteAllText((Join-Path $Staging 'launch_readout_skel25d.sh'), $LaunchSource.Replace([string][char]13, ''), $Utf8)

Copy-IntoStage "$Pose2d/source.json" 'source.json'
Copy-IntoStage "$Pose2d/eft_paths.json" 'eft_paths.json'
Copy-IntoStage "$Pose2d/P2b/config.json" 'P2b_config.json'
foreach ($Split in 'train','validation','test') { Copy-IntoStage "$Pose2d/labels/$Split.json" "labels/$Split.json" }
foreach ($File in 'coco_protocol.json','coco_sparse_mse.csv') {
    Copy-IntoStage "$Pose2d/analysis/$File" "prior_pose2d/$File"
}
Copy-IntoStage "$Pose2d/P2b/best.pt" 'checkpoints/P2b.pt'
Copy-IntoStage "$Kp/kp25d_v2_best.pt" 'checkpoints/kp25d_v2.pt'
Write-Json (Join-Path $Staging 'checkpoint_sources.json') @{
    P2b = @{sha256=(Sha256 "$Pose2d/P2b/best.pt"); batch=(Split-Path -Leaf $Pose2d)}
    kp25d_v2 = @{sha256=(Sha256 "$Kp/kp25d_v2_best.pt"); batch=(Split-Path -Leaf $Kp)}
}
Copy-IntoStage "$Oracle/source_pose/ann_477320.json" 'source_pose/ann_477320.json'
$Scene = @{batch=(Split-Path -Leaf $Z1n); label='Z1n_pose_depth_norm'; masked_bones=@{}}
foreach ($Case in 'ann_430225/lower_right_region','ann_477320/arm') {
    $Flat = $Case.Replace('/','_')
    $ZCase = "$Z1n/outputs/stage1/$Flat"
    $ZProtocol = (Read-Json "$ZCase/protocol.json").depth_readout_study
    $ZRule = $ZProtocol.groups.Z1n_pose_depth_norm
    if (-not $ZRule.normalize_gradients -or $ZRule.depth_weight -ne 1 -or $ZRule.pose_weight -ne 1) {
        throw "Unexpected Z1n guidance settings for $Case"
    }
    if ($Scene.sha256 -and $Scene.sha256 -ne $ZProtocol.depth_head.checkpoint_sha256) {
        throw 'Z1n scene head differs across cases'
    }
    $Scene.sha256 = $ZProtocol.depth_head.checkpoint_sha256
    $Scene.control_range = $ZProtocol.depth_head.control_range
    $Bones = (Read-Json "$ZCase/package/inputs/t4_target_seed100.json").masked_bones
    $OtherBones = (Read-Json "$ZCase/package/inputs/t4_target_seed101.json").masked_bones
    if ((ConvertTo-Json -InputObject $Bones -Compress) -ne (ConvertTo-Json -InputObject $OtherBones -Compress)) {
        throw "Z1n scene limb differs across seeds for $Case"
    }
    $Scene.masked_bones[$Case] = $Bones
    foreach ($File in 'reference.json','frozen_conditioning.npz','inputs/available_rgb.png','inputs/mask.png','inputs/noise_fields.npz') {
        Copy-IntoStage "$Oracle/cases/$Case/$File" "cases/$Case/$File"
    }
    foreach ($File in 'teacher.json','joints.npz','oracle_pose.png','oracle_on_original.png') {
        Copy-IntoStage "$Oracle/targets/$Case/$File" "targets/$Case/$File"
    }
    foreach ($Label in 'B0_sdxl_baseline','T4o_off','K25o') {
        $Generated = "$Oracle/outputs/stage1/$Flat"
        $InputGroup = if ($Label -eq 'B0_sdxl_baseline') { "$Oracle/references/$Label/$Flat" } else { $Generated }
        $OutputGroup = "references/$Label/$Flat"
        foreach ($File in 'protocol.json','pose_complete.json') { Copy-IntoStage "$InputGroup/$File" "$OutputGroup/$File" }
        foreach ($Seed in 100,101) {
            $Tag = "${Label}_seed$Seed"
            foreach ($File in "runs/$Tag/complete.json","runs/$Tag/final_composited.png",
                "gifs/${Tag}_full.gif","gifs/${Tag}_steps040-060.gif") {
                Copy-IntoStage "$InputGroup/$File" "$OutputGroup/$File"
            }
            Copy-IntoStage "$Generated/final_hybrik/$Tag.json" "$OutputGroup/final_hybrik/$Tag.json"
            if ($Label -ne 'B0_sdxl_baseline') {
                foreach ($Step in (0..99)) {
                    $Relative = "observations/$Tag/step_" + $Step.ToString('000') + '.json'
                    Copy-IntoStage "$Generated/$Relative" "$OutputGroup/$Relative"
                }
            }
        }
    }
    Copy-IntoStage "$Oracle/references/T4a_off/$Flat/visible_pose.json" "references/T4o_off/$Flat/visible_pose.json"
}
Write-Json (Join-Path $Staging 'scene_reference.json') $Scene
$HostConfig = Read-Json (Join-Path $Root 'inputs/t4/host_ws2.json')
$HostConfig.paths | Add-Member -NotePropertyName scene_depth_head -NotePropertyValue '/home/haohong/readout_guidance/weights/readout_sdxl_spatial_depth.pt'
Write-Json (Join-Path $Staging 'host.json') $HostConfig
$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
Invoke-Bounded $Tar "--exclude=__pycache__ -czf `"$Archive`" -C `"$Staging`" ." 540 'Archiving the skeleton depth batch'
Write-Host "Packaged $Archive"
if ($PackageOnly) { return }

$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$SdxlSource = (Read-Json (Join-Path $Staging 'source.json')).source_batch
$EnvRoot = $HostConfig.paths.conda_envs
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$Options = '-o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ConnectTimeout=20 -o ServerAliveInterval=20 -o ServerAliveCountMax=3'
$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
$Prepare = "$StorageCheck && test -s '$SdxlSource/complete.json' && test -s '$($HostConfig.paths.scene_depth_head)' && mkdir '$RemoteRoot'"
Invoke-Bounded $Ssh "$Options $HostAlias `"$Prepare`"" 90 'Creating the ws2 batch directory'
Invoke-Bounded $Scp "$Options `"$Archive`" `"${HostAlias}:$RemoteRoot/code.tgz`"" 540 'Uploading the skeleton depth batch'
$Extract = "cd '$RemoteRoot' && timeout 480 tar xzf code.tgz"
Invoke-Bounded $Ssh "$Options $HostAlias `"$Extract`"" 540 'Extracting the skeleton depth batch'
if ($Launch) {
    $Command = "cd '$RemoteRoot' && (nohup flock -n launch.lock bash '$RemoteRoot/launch_readout_skel25d.sh' " +
        "'$EnvRoot/readout_sdxl/bin/python' '$EnvRoot/readout/bin/python' '$EnvRoot/hybrik/bin/python' " +
        "$TrainMinFreeMiB $EvalMinFreeMiB $GuidanceMinFreeMiB >> launcher.log 2>&1 < /dev/null &)"
    Invoke-Bounded $Ssh "$Options $HostAlias `"$Command`"" 90 'Launching the skeleton depth batch'
}
$Receipt = @{remote_base=$RemoteBase; batch=$Batch; host_alias=$HostAlias; analyze='';
    deployed_at=(Get-Date).ToString('o')}
Write-Json (Join-Path $Root 'agent/experiments/20261203_readout_skel25d/deploy.json') $Receipt
Write-Host "Remote batch: $RemoteRoot"
