param(
    [Parameter(Mandatory = $true)][string]$LocalBatch,
    [ValidateSet('cpu','cuda','cuda:0','cuda:1')][string]$Device = 'cuda',
    [ValidateRange(1,1000)][int]$Iterations = 60,
    [string]$SshConfig,
    [switch]$StageOnly,
    [switch]$FetchOnly
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
$LocalBatch = (Resolve-Path -LiteralPath $LocalBatch).Path
foreach ($Path in $ProjectRoot,$LocalBatch) {
    if ([IO.Path]::GetPathRoot($Path) -ne 'D:\') { throw "Local paths must be on D: $Path" }
}
if ($StageOnly -and $FetchOnly) { throw 'Select one operation' }
$BatchName = Split-Path -Leaf $LocalBatch
if ($BatchName -notmatch '^depth_direct_kp_[0-9]{8}_[0-9]{6}_ws2$') {
    throw "Unexpected batch name: $BatchName"
}
$RemoteName = $BatchName + '_render_r1'
$HostAlias = 'ws2auto'
$RemoteRoot = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1/' + $RemoteName
$LocalAnalysis = Join-Path $LocalBatch 'analysis'
$LocalOutput = Join-Path $LocalAnalysis 'readout_render'
$OriginalViewer = Join-Path $LocalAnalysis 'readout3d\view.html'
if ((Test-Path -LiteralPath $LocalOutput) -and -not $StageOnly) {
    throw "Output already exists: $LocalOutput"
}

$env:TEMP = (Resolve-Path (Join-Path $ProjectRoot 'agent\tmp')).Path
$env:TMP = $env:TEMP
$Scratch = Join-Path $env:TEMP ($RemoteName + '_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Scratch | Out-Null
$Tar = Join-Path $env:SystemRoot 'System32\tar.exe'
$Ssh = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32\OpenSSH\scp.exe'
if (-not (Test-Path $Ssh)) { $Ssh = 'ssh'; $Scp = 'scp' }
$Connection = @('-o','BatchMode=yes','-o','ConnectTimeout=20','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no')
if ($SshConfig) { $Connection += @('-F', (Resolve-Path -LiteralPath $SshConfig).Path) }

function Copy-BatchFile([string]$Relative) {
    $Destination = Join-Path $Stage $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
    Copy-Item -LiteralPath (Join-Path $LocalBatch $Relative) -Destination $Destination
}

function Copy-PoseDepth([string]$Relative) {
    $Destination = Join-Path $Stage $Relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
    $InputZip = [IO.Compression.ZipFile]::OpenRead((Join-Path $LocalBatch $Relative))
    try {
        $OutputZip = [IO.Compression.ZipFile]::Open($Destination, [IO.Compression.ZipArchiveMode]::Create)
        try {
            foreach ($Name in 'pose.npy','depth.npy') {
                $Source = $InputZip.GetEntry($Name)
                if ($null -eq $Source) { throw "Missing $Name in $Relative" }
                $Reader = $Source.Open()
                try {
                    $Writer = $OutputZip.CreateEntry($Name, [IO.Compression.CompressionLevel]::Fastest).Open()
                    try { $Reader.CopyTo($Writer) } finally { $Writer.Dispose() }
                } finally { $Reader.Dispose() }
            }
        } finally { $OutputZip.Dispose() }
    } finally { $InputZip.Dispose() }
}

if (-not $FetchOnly) {
    $Stage = Join-Path $Scratch 'inputs'
    New-Item -ItemType Directory -Path $Stage | Out-Null
    Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
    foreach ($File in 'cases.json','host.json','analysis\readout3d\view.html') { Copy-BatchFile $File }
    $Runtime = Join-Path $Stage 'project\runtime'
    New-Item -ItemType Directory -Path $Runtime | Out-Null
    foreach ($File in 'common.py','depth_readout.py','geometry.py','t4_geometry.py','torch_geometry.py') {
        Copy-Item -LiteralPath (Join-Path $ProjectRoot "project\runtime\$File") -Destination $Runtime
    }
    foreach ($File in 'fit_readout_render.py','test_fit_readout_render_cpu.py','probe_readout_skeleton.py') {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Stage
    }
    $Manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Stage 'cases.json') | ConvertFrom-Json
    if (@($Manifest.depth_direct_groups).Count -ne 1 -or $Manifest.depth_direct_groups[0] -ne 'B0_keypoint') {
        throw 'Expected the B0_keypoint batch'
    }
    foreach ($Case in $Manifest.cases) {
        if ($Case -notmatch '^ann_[0-9]+/[a-z0-9_]+$') { throw "Unexpected case: $Case" }
        $Flat = $Case.Replace('/','_')
        $CaseOutput = "outputs\stage1\$Flat"
        foreach ($Seed in 100,101) {
            $Reference = "reference_t4a\$Flat\seed$Seed"
            $Tag = "B0_keypoint_seed$Seed"
            $Run = "$CaseOutput\runs\$Tag\complete.json"
            $Observation = "$CaseOutput\observations\$Tag"
            foreach ($File in "$Reference\teacher_input.npz","$Reference\target_input.json",
                    "$CaseOutput\package\inputs\t4_target_seed$Seed.png",
                    "$CaseOutput\depth_checks\probe_geometry_seed$Seed.npz",
                    "$Observation\final_hybrik.npz",$Run) { Copy-BatchFile $File }
            $Steps = (Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Stage $Run) | ConvertFrom-Json).readout_steps
            if (($Steps -join ',') -ne ((1..20 | ForEach-Object { $_ * 5 }) -join ',')) {
                throw "Unexpected step schedule: $Run"
            }
            foreach ($Step in $Steps) {
                Copy-PoseDepth ("$Observation\readout_npz\step_{0:D3}.npz" -f [int]$Step)
            }
        }
    }
    $HostConfig = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Stage 'host.json') | ConvertFrom-Json
    $Python = [string]$HostConfig.paths.conda_envs + '/readout/bin/python'
    if ($HostConfig.environment.POSEGUIDANCE_HOST_ALIAS -ne $HostAlias -or $Python -notmatch '^/[a-zA-Z0-9_./-]+$') {
        throw 'Invalid ws2 host configuration'
    }
    $Runner = @'
#!/usr/bin/env bash
set -Eeuo pipefail
trap 'printf "%s\n" "$?" > render.failed' ERR
export PYTHONUNBUFFERED=1
"{0}" -B test_fit_readout_render_cpu.py --batch . --checks raster_checks | tee cpu_tests.txt
"{0}" -B fit_readout_render.py . --device "{1}" --iterations {2}
mv raster_checks cpu_tests.txt analysis/readout_render/
tar -czf render_outputs.tgz -C analysis readout_render
sha256sum render_outputs.tgz > render.complete
'@
    $Runner = $Runner -f $Python,$Device,$Iterations
    [IO.File]::WriteAllText((Join-Path $Stage 'run_render.sh'), ($Runner -replace "`r`n", "`n"),
                          (New-Object Text.UTF8Encoding($false)))
    $InputArchive = Join-Path $Scratch 'render_inputs.tgz'
    & $Tar -czf $InputArchive -C $Stage .
    if ($LASTEXITCODE -ne 0) { throw 'Input archive creation failed' }
    Write-Host "Staged $InputArchive"
    if ($StageOnly) { return }

    & $Ssh @Connection $HostAlias "mkdir -- '$RemoteRoot'"
    if ($LASTEXITCODE -ne 0) { throw "Could not create a new remote directory: $RemoteRoot" }
    Push-Location -LiteralPath $Scratch
    try {
        & $Scp @Connection 'render_inputs.tgz' ("${HostAlias}:$RemoteRoot/render_inputs.tgz")
        if ($LASTEXITCODE -ne 0) { throw "Upload failed. Staged inputs are at $Scratch" }
    } finally { Pop-Location }
    & $Ssh @Connection $HostAlias "cd '$RemoteRoot' && tar -xzf render_inputs.tgz && touch render.log && (nohup bash run_render.sh > render.log 2>&1 </dev/null &)"
    if ($LASTEXITCODE -ne 0) { throw "Could not launch: $RemoteRoot" }
    Write-Host "Running on ${HostAlias}:$RemoteRoot"
}

$StatusCommand = "cd '$RemoteRoot' && if test -s render.complete; then cat render.complete; " +
    "elif test -f render.failed; then echo FAILED; tail -n 30 render.log; " +
    "elif test -f render.log; then echo RUNNING; tail -n 2 render.log; else echo NOT_STARTED; fi"
while ($true) {
    $Status = @(& $Ssh @Connection $HostAlias $StatusCommand)
    if ($LASTEXITCODE -ne 0) { throw "Could not check $RemoteRoot. Retry with -FetchOnly." }
    if ($Status[0] -match '^([0-9a-f]{64})\s+render_outputs\.tgz$') {
        $ExpectedHash = $Matches[1]
        break
    }
    if ($Status[0] -ne 'RUNNING') { throw ($Status -join "`n") }
    Write-Host ($Status -join "`n")
    Start-Sleep -Seconds 30
}

Push-Location -LiteralPath $Scratch
try {
    & $Scp @Connection ("${HostAlias}:$RemoteRoot/render_outputs.tgz") 'render_outputs.tgz'
    if ($LASTEXITCODE -ne 0) { throw "Download failed. Results remain on ${HostAlias}:$RemoteRoot" }
} finally { Pop-Location }
$Archive = Join-Path $Scratch 'render_outputs.tgz'
if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $ExpectedHash) {
    throw "Output archive hash mismatch: $Archive"
}
& $Tar -xzf $Archive -C $Scratch
if ($LASTEXITCODE -ne 0) { throw "Extraction failed: $Archive" }
$Extracted = Join-Path $Scratch 'readout_render'
foreach ($File in 'protocol.json','fit_steps.csv','render_joints.json','render_data.js','view.html','cpu_tests.txt') {
    if (-not (Test-Path -LiteralPath (Join-Path $Extracted $File) -PathType Leaf)) {
        throw "Downloaded output is missing $File"
    }
}
$Rows = @(Import-Csv -LiteralPath (Join-Path $Extracted 'fit_steps.csv'))
$Ids = @($Rows | ForEach-Object { "$($_.case)/$($_.seed)/$($_.step)/$($_.variant)" } | Sort-Object -Unique)
if ($Rows.Count -ne 960 -or $Ids.Count -ne 960) { throw 'Expected 960 distinct fit rows' }
if (-not (Select-String -LiteralPath (Join-Path $Extracted 'cpu_tests.txt') -SimpleMatch 'ALL PASSED')) {
    throw 'CPU acceptance did not pass'
}
$ViewerUpdate = Join-Path $Scratch 'viewer_update.html'
Copy-Item -LiteralPath (Join-Path $Extracted 'view.html') -Destination $ViewerUpdate
[IO.Directory]::Move($Extracted, $LocalOutput)
[IO.File]::Replace($ViewerUpdate, $OriginalViewer, (Join-Path $Scratch 'view_before_render.html'))
Write-Host "Fetched $LocalOutput and added the render source to $OriginalViewer"
