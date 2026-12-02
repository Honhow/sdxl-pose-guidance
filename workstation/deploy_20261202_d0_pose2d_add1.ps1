param(
    [switch]$Launch,
    [switch]$PackageOnly,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('^sx_pose2d_[0-9]{8}_[0-9]{6}_ws2$')]
    [string]$Batch = ('sx_pose2d_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2'),
    [string]$HiddenReference = 'D:\Abschlussarbeit\1127\hidden_nrdf_20261126_183648_ws2',
    [ValidateRange(24576,28610)][int]$MinFreeMiB = 24576
)

$ErrorActionPreference = 'Stop'
if ($PackageOnly -and $Launch) { throw '-PackageOnly and -Launch are mutually exclusive' }
$Root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
if ([IO.Path]::GetPathRoot($Root) -ne 'D:\') { throw 'Local packaging requires the workspace on D:' }
$HiddenReference = (Resolve-Path -LiteralPath $HiddenReference).Path
if ([IO.Path]::GetPathRoot($HiddenReference) -ne 'D:\') { throw 'Hidden NRDF reference must be on D:' }
$Scratch = Join-Path $Root 'agent/tmp'
New-Item -ItemType Directory -Force -Path $Scratch | Out-Null
$env:TEMP = $Scratch
$env:TMP = $Scratch
$Staging = Join-Path $Scratch $Batch
$Archive = Join-Path $Scratch ($Batch + '.tgz')
$Utf8 = [Text.UTF8Encoding]::new($false)

function Write-Json([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 12) + "`n", $Utf8)
}

function Copy-HiddenReference([string]$Relative) {
    $Target = Join-Path (Join-Path $Staging 'reference_hidden_nrdf') $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Target) | Out-Null
    Copy-Item -LiteralPath (Join-Path $HiddenReference $Relative) -Destination $Target
}

if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) {
    throw "Local package already exists: $Batch"
}
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item -Recurse -LiteralPath (Join-Path $Root 'project') -Destination $Staging
Copy-Item -LiteralPath (Join-Path $Root 'inputs/d0-pose2d/historical_d0.json') -Destination $Staging
# The remote hidden_nrdf archive was cleaned. Include only the selected local references.
Copy-HiddenReference 'analysis/hidden_nrdf_summary.json'
foreach ($Case in 'ann_430225_lower_right_region','ann_477320_arm') {
    $CaseBase = "outputs/stage1/$Case"
    foreach ($File in 'protocol.json','pose_complete.json') { Copy-HiddenReference "$CaseBase/$File" }
    foreach ($Group in 'P2','S2') {
        foreach ($Seed in 100,101) {
            $Tag = "${Group}_seed$Seed"
            foreach ($File in 'final_composited.png','complete.json') { Copy-HiddenReference "$CaseBase/runs/$Tag/$File" }
            foreach ($Step in 5,10,15,20,25,30,35,40,45,50) {
                $Name = 'step_{0:000}.json' -f ($Step - 1)
                Copy-HiddenReference "$CaseBase/observations/$Tag/$Name"
            }
        }
    }
}
foreach ($File in 'sx_pose2d.py','analyze_sx_pose2d.py','evaluate_sx_pose2d.py','test_sx_pose2d_cpu.py',
    'd0_pose2d.py','evaluate_d0_pose2d.py','guidance_pose2d.py','analyze_dose.py','analyze_t4.py',
    'analyze_hidden_nrdf.py','prepare_t4_targets.py','prepare_robust_hybrik.py',
    'evaluate_uncorrected.py','kp25d_v2_gpu.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'status_sx_pose2d.py') -Destination (Join-Path $Staging 'status_remote.py')
$Launcher = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'launch_sx_pose2d.sh')
[IO.File]::WriteAllText((Join-Path $Staging 'launch_sx_pose2d.sh'), $Launcher.Replace([string][char]13, ''), $Utf8)

$HostConfig = Get-Content -LiteralPath (Join-Path $Root 'inputs/t4/host_ws2.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$HostConfig.environment | Add-Member -NotePropertyName POSEGUIDANCE_HOST_ALIAS -NotePropertyValue 'ws2auto'
Write-Json (Join-Path $Staging 'host.json') $HostConfig
$Tar = Join-Path $env:SystemRoot 'System32/tar.exe'
& $Tar --exclude='__pycache__' -czf $Archive -C $Staging .
if ($LASTEXITCODE -ne 0) { throw 'Could not archive SX Pose2D code' }
if ($PackageOnly) { Write-Host "Packaged $Archive"; return }

$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$Source = "$RemoteBase/readout_pose2d_20261129_063949_ws2"
$D0Source = "$RemoteBase/d0_pose2d_20261202_041724_ws2"
$SdxlPython = $HostConfig.paths.conda_envs + '/readout_sdxl/bin/python'
$PosePython = $HostConfig.paths.conda_envs + '/readout/bin/python'
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
$StorageCheck = 'volume=$(stat -Lc %d /mnt/seagate10tb) && system=$(stat -Lc %d /) && test x$volume != x$system'
& $Ssh @SshOptions $HostAlias "$StorageCheck && test -s '$D0Source/complete.json' && test -s '$Source/P2b/best.pt' && test -s '$Source/P2f/best.pt' && mkdir '$RemoteRoot'"
if ($LASTEXITCODE -ne 0) { throw 'D0 must be complete, archived heads must exist and the new batch directory must be unused' }
& $Scp @SshOptions $Archive ($HostAlias + ':' + $RemoteRoot + '/code.tgz')
if ($LASTEXITCODE -ne 0) { throw 'SX Pose2D upload failed' }

$Prepare = "cd '$RemoteRoot' && tar xzf code.tgz && " +
    "cp -aL --reflink=auto -- '$Source/cases.json' '$Source/text_conditions.npz' '$Source/cases' " +
    "'$Source/reference_b0' '$Source/reference_t4a' '$Source/source_pose' . && " +
    "cp -aL --reflink=auto -- '$Source/outputs' reference_pose2d_outputs && mkdir P2b P2f && " +
    "cp -aL --reflink=auto -- '$Source/P2b/best.pt' P2b/best.pt && " +
    "cp -aL --reflink=auto -- '$Source/P2f/best.pt' P2f/best.pt && " +
    "'$SdxlPython' -B sx_pose2d.py . --copy-d0-reference '$D0Source'"
& $Ssh @SshOptions $HostAlias $Prepare
if ($LASTEXITCODE -ne 0) { throw 'SX Pose2D extraction or reference copy failed' }
$Receipt = @{remote_base=$RemoteBase; batch=$Batch; host_alias=$HostAlias; analyze=''; revision=2;
    deployed_at=(Get-Date).ToString('o')}
Write-Json (Join-Path $Root 'agent/experiments/20261202_d0_pose2d/deploy_add1_r2.json') $Receipt
if ($Launch) {
    $Command = "cd '$RemoteRoot' && (nohup flock -n launch.lock bash '$RemoteRoot/launch_sx_pose2d.sh' '$SdxlPython' '$PosePython' $MinFreeMiB >> launcher.log 2>&1 < /dev/null &)"
    & $Ssh @SshOptions $HostAlias $Command
    if ($LASTEXITCODE -ne 0) { throw "Could not start $RemoteRoot/launch_sx_pose2d.sh" }
}
Write-Host "Remote batch: $RemoteRoot"
