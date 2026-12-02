param(
    [ValidateSet('ws2auto')][string]$HostAlias = 'ws2auto',
    [string]$Batch = '',
    [ValidateSet('prepare','run')][string]$Stage,
    [switch]$Launch,
    [switch]$Resume,
    [switch]$PackageOnly
)

$ErrorActionPreference = 'Stop'
if (($Resume -and $Launch) -or (($Resume -or $Launch) -and $Stage -eq 'prepare')) {
    throw 'Use -Stage prepare for a new batch and -Stage run or -Resume after reviewing its overview.'
}
if ($Resume -or $Launch) { $Stage = 'run' }
if (-not $Stage) { $Stage = 'prepare' }
if ($Stage -eq 'run' -and (-not $Batch -or $PackageOnly)) {
    throw 'Stage run requires an existing prepared -Batch.'
}
if (-not $Batch) { $Batch = 'teacher_benchmark_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '_ws2' }
if ($Batch -notmatch '^teacher_benchmark_[0-9]{8}_[0-9]{6}_ws2$') { throw "Invalid batch name: $Batch" }
$Project = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
if ([IO.Path]::GetPathRoot($Project) -ne 'D:\') { throw 'Run deployment from the D: project.' }
$env:TEMP = Join-Path $Project 'agent\tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$RemoteRoot = "$RemoteBase/$Batch"
$Utf8 = [Text.UTF8Encoding]::new($false)
$Ssh = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32\OpenSSH\scp.exe'
$SshOptions = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','ConnectTimeout=15')
$Overview = $null

function Copy-TextConditions([string]$Source, [string]$Destination) {
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $Original = [IO.Compression.ZipFile]::OpenRead($Source)
    try {
        $Filtered = [IO.Compression.ZipFile]::Open($Destination, [IO.Compression.ZipArchiveMode]::Create)
        try {
            foreach ($Name in 'context.npy','text_embeds.npy','time_ids.npy') {
                $From = $Original.GetEntry($Name)
                if ($null -eq $From) { throw "Archived text tensor missing: $Name" }
                $InputStream = $From.Open()
                try {
                    $OutputStream = $Filtered.CreateEntry($Name).Open()
                    try { $InputStream.CopyTo($OutputStream) } finally { $OutputStream.Dispose() }
                } finally { $InputStream.Dispose() }
            }
        } finally { $Filtered.Dispose() }
    } finally { $Original.Dispose() }
}

if ($Stage -eq 'prepare') {
    $Deploy = if ($PackageOnly) { $env:TEMP } else { Join-Path $Project 'deploy' }
    $Staging = Join-Path $Deploy $Batch
    $Archive = Join-Path $Deploy ($Batch + '.tgz')
    if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Archive)) {
        throw "Local staging already exists: $Batch"
    }
    $Runtime = Join-Path $Staging 'project\runtime'
    New-Item -ItemType Directory -Path $Runtime | Out-Null
    Get-ChildItem -File -LiteralPath (Join-Path $Project 'project\runtime') | Copy-Item -Destination $Runtime
    Copy-Item -LiteralPath (Join-Path $Project 'project\model_manifest.json') -Destination (Join-Path $Staging 'project')
    foreach ($File in 'teacher_benchmark_common.py','run_teacher_benchmark.py','analyze_teacher_benchmark.py','run_pose_hypotheses.py',
        'test_teacher_benchmark_cpu.py') {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Staging
    }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'teacher_benchmark_status.py') -Destination (Join-Path $Staging 'status_remote.py')
    foreach ($LauncherName in 'launch_teacher_benchmark.sh','setup_pose_hypotheses.sh') {
        $Launcher = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $LauncherName)).Replace("`r`n", "`n")
        [IO.File]::WriteAllText((Join-Path $Staging $LauncherName), $Launcher, $Utf8)
    }
    Copy-Item -LiteralPath (Join-Path $Project 'inputs\t4-projection\host_ws2.json') -Destination (Join-Path $Staging 'host.json')
    Copy-Item -LiteralPath (Join-Path $Project 'inputs\teacher-benchmark\gpu_mode.json') -Destination $Staging
    $Reference = Join-Path $Project 'inputs\fixed-shape'
    $B0 = Join-Path $Reference 'cases\ann_422536\arm'
    $Teacher = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $B0 'reference.json') | ConvertFrom-Json
    $Assets = @{nrdf_sha256=$Teacher.nrdf_sha256; hybrik_asset_sha256=$Teacher.hybrik_asset_sha256}
    [IO.File]::WriteAllText((Join-Path $Staging 'teacher_assets.json'), ($Assets | ConvertTo-Json -Depth 4), $Utf8)
    Copy-Item -LiteralPath (Join-Path $B0 'inputs\noise_fields.npz') -Destination $Staging
    Copy-TextConditions (Join-Path $Reference 'text_conditions.npz') (Join-Path $Staging 'text_conditions.npz')
    if ($PackageOnly) { Write-Host "Packaged $Staging"; return }

    & (Join-Path $env:SystemRoot 'System32\tar.exe') -czf $Archive -C $Deploy $Batch
    if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
    & $Ssh @SshOptions $HostAlias "mkdir -p '$RemoteBase' && test ! -e '$RemoteRoot' && test ! -e '$RemoteRoot.tgz'"
    if ($LASTEXITCODE -ne 0) { throw 'Remote batch exists or SSH preflight failed' }
    & $Scp @SshOptions $Archive ($HostAlias + ':' + $RemoteBase + '/')
    if ($LASTEXITCODE -ne 0) { throw 'scp failed' }
    & $Ssh @SshOptions $HostAlias "cd '$RemoteBase' && test ! -e '$Batch' && tar xzf '$Batch.tgz'"
    if ($LASTEXITCODE -ne 0) { throw 'Remote unpack failed' }
}

if ($Stage -eq 'prepare') {
    Write-Host "Preparing remote batch: $RemoteRoot"
    & $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && bash launch_teacher_benchmark.sh prepare"
    if ($LASTEXITCODE -ne 0) { throw "Preparation failed. Check $RemoteRoot/inputs/teacher-benchmark/selection_skips.json" }
    $PreviewDir = Join-Path $env:TEMP $Batch
    New-Item -ItemType Directory -Path $PreviewDir -Force | Out-Null
    $Overview = Join-Path $PreviewDir 'overview.png'
    $PreviewRemote = $HostAlias + ':' + "$RemoteRoot/inputs/teacher-benchmark/overview.png"
    & $Scp @SshOptions $PreviewRemote $Overview
    if ($LASTEXITCODE -ne 0) { throw "Overview download failed. Preview is at $PreviewRemote" }
    Write-Host "Mask overview: $Overview"
} else {
    & $Ssh @SshOptions $HostAlias "cd '$RemoteRoot' && test -f prepare_complete.json && bash launch_teacher_benchmark.sh run"
    if ($LASTEXITCODE -ne 0) { throw 'Benchmark launch or resume failed' }
}
$Receipt = @{remote_base=$RemoteBase; batch=$Batch; host_alias=$HostAlias; analyze='';
             stage=$Stage; case_manifest='inputs/teacher-benchmark/cases.json'; deployed_at=(Get-Date).ToString('o')}
if ($Overview) { $Receipt.overview = $Overview }
$ReceiptPath = Join-Path $Project 'agent\experiments\20261125_teacher_benchmark\deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", $Utf8)
Write-Host "Remote batch: $RemoteRoot"
