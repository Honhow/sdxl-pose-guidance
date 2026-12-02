param(
    [Parameter(Mandatory = $true)][string]$LocalBatch,
    [ValidateSet('ws2auto','ws1auto')][string]$HostAlias = 'ws2auto',
    [ValidatePattern('\A[A-Za-z0-9][A-Za-z0-9_-]*\z')][string]$Suffix = 'r3'
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$LocalBatch = (Resolve-Path -LiteralPath $LocalBatch).Path
foreach ($Path in $ProjectRoot,$LocalBatch) {
    if ([IO.Path]::GetPathRoot($Path) -ne 'D:\') { throw "Local paths must be on D: $Path" }
}
$HostAlias = $HostAlias.ToLowerInvariant()
$BatchName = Split-Path -Leaf $LocalBatch
if ($BatchName -notmatch '^depth_direct_[0-9]{8}_[0-9]{6}_ws[12]$') { throw "Unexpected batch name: $BatchName" }
$ProbeName = $BatchName + '_probe_' + $Suffix
$OutputName = 'readout_skeleton_' + $Suffix
$LocalAnalysis = Join-Path $LocalBatch 'analysis'
$LocalOutput = Join-Path $LocalAnalysis $OutputName
if (Test-Path -LiteralPath $LocalOutput) { throw "Output already exists: $LocalOutput" }

$env:TEMP = Join-Path $ProjectRoot 'agent\tmp'
$env:TMP = $env:TEMP
$Scratch = Join-Path $env:TEMP ($ProbeName + '_' + [guid]::NewGuid().ToString('N'))
$Stage = Join-Path $Scratch 'inputs'
New-Item -ItemType Directory -Path $Stage | Out-Null
$Tar = Join-Path $env:SystemRoot 'System32\tar.exe'

if ($HostAlias -eq 'ws2auto') {
    $RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
    $HostConfigName = 'host_ws2.json'
} else {
    $RemoteBase = '/home/haohong/pg_experiments/sdxl_hybrik_action6_s1_black_wider_v1'
    $HostConfigName = 'host.json'
}
$RemoteRoot = "$RemoteBase/$ProbeName"
$HostConfigPath = Join-Path (Join-Path $ProjectRoot 'inputs\depth-direct') $HostConfigName
$HostConfig = Get-Content -Raw -Encoding UTF8 -LiteralPath $HostConfigPath | ConvertFrom-Json
if ($HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias) { throw 'Host configuration mismatch' }

function Copy-ProbeInput([string]$Relative) {
    $Source = Join-Path $LocalBatch $Relative
    $Destination = Join-Path $Stage $Relative
    $Parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $Parent | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination
}

Copy-ProbeInput 'cases.json'
Copy-Item -LiteralPath $HostConfigPath -Destination (Join-Path $Stage 'host.json')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'probe_readout_skeleton.py') -Destination $Stage
foreach ($Module in 'common.py','depth_readout.py','geometry.py','t4_geometry.py','torch_geometry.py') {
    Copy-ProbeInput "project\runtime\$Module"
}
$Manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $LocalBatch 'cases.json') | ConvertFrom-Json
foreach ($Case in $Manifest.cases) {
    if ($Case -notmatch '^ann_[0-9]+/[a-z0-9_]+$') { throw "Unexpected case: $Case" }
    $Flat = $Case.Replace('/','_')
    $Reference = "reference_t4a\$Flat"
    $CaseOutput = "outputs\stage1\$Flat"
    Copy-ProbeInput "$Reference\visible_pose_hybrik.json"
    Copy-ProbeInput "$CaseOutput\package\inputs\mask.png"
    foreach ($Seed in 100,101) {
        Copy-ProbeInput "$Reference\seed$Seed\teacher_input.npz"
        Copy-ProbeInput "$Reference\seed$Seed\target_input.json"
        Copy-ProbeInput "$CaseOutput\depth_checks\probe_geometry_seed$Seed.npz"
        foreach ($Group in $Manifest.depth_direct_groups) {
            if ($Group -notmatch '^[A-Za-z0-9_]+$') { throw "Unexpected group: $Group" }
            $Tag = "${Group}_seed$Seed"
            $RunRecord = "$CaseOutput\runs\$Tag\complete.json"
            Copy-ProbeInput $RunRecord
            $Run = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $LocalBatch $RunRecord) | ConvertFrom-Json
            $Observation = "$CaseOutput\observations\$Tag"
            Copy-ProbeInput "$Observation\final_hybrik.npz"
            foreach ($Step in $Run.readout_steps) {
                Copy-ProbeInput ("$Observation\readout_npz\step_{0:D3}.npz" -f [int]$Step)
            }
        }
    }
}

function Quote-Posix([string]$Value) {
    return "'" + $Value.Replace("'", ("'" + [char]34 + "'" + [char]34 + "'")) + "'"
}
$EnvironmentArguments = foreach ($Setting in $HostConfig.environment.PSObject.Properties) {
    if ($Setting.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { throw 'Invalid host environment key' }
    Quote-Posix ($Setting.Name + '=' + [string]$Setting.Value)
}
$Python = 'env ' + ($EnvironmentArguments -join ' ') + ' ' + (Quote-Posix ($HostConfig.paths.conda_envs + '/readout/bin/python'))

$InputArchive = Join-Path $Scratch 'probe_inputs.tgz'
& $Tar -czf $InputArchive -C $Stage .
if ($LASTEXITCODE -ne 0) { throw 'Input archive creation failed' }
& ssh $HostAlias "mkdir -- '$RemoteRoot'"
if ($LASTEXITCODE -ne 0) { throw "Could not create new remote directory: $RemoteRoot" }
Push-Location -LiteralPath $Scratch
try {
    & scp 'probe_inputs.tgz' ("${HostAlias}:$RemoteRoot/probe_inputs.tgz")
    if ($LASTEXITCODE -ne 0) { throw "Upload failed. Staged inputs are at $Scratch" }
    $RemoteCommand = "cd '$RemoteRoot' && tar -xzf probe_inputs.tgz && " +
        "$Python -u -B probe_readout_skeleton.py . --output analysis/$OutputName && " +
        "tar -czf probe_outputs.tgz -C analysis '$OutputName'"
    & ssh $HostAlias $RemoteCommand
    if ($LASTEXITCODE -ne 0) { throw "Probe failed on ${HostAlias}:$RemoteRoot" }
    & scp ("${HostAlias}:$RemoteRoot/probe_outputs.tgz") 'probe_outputs.tgz'
    if ($LASTEXITCODE -ne 0) { throw "Download failed. Results remain on ${HostAlias}:$RemoteRoot" }
} finally {
    Pop-Location
}
$OutputArchive = Join-Path $Scratch 'probe_outputs.tgz'
& $Tar -xzf $OutputArchive -C $Scratch
if ($LASTEXITCODE -ne 0) { throw "Extraction failed: $OutputArchive" }
$Extracted = Join-Path $Scratch $OutputName
foreach ($File in 'protocol.json','probe_steps.csv','parse_check.csv','parsed_joints.json') {
    if (-not (Test-Path -LiteralPath (Join-Path $Extracted $File) -PathType Leaf)) {
        throw "Downloaded probe output is missing $File"
    }
}
New-Item -ItemType Directory -Force -Path $LocalAnalysis | Out-Null
[IO.Directory]::Move($Extracted, $LocalOutput)
Write-Host "Fetched $LocalOutput"
