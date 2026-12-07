param(
    [switch]$Launch,
    [switch]$Fetch,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$HostAlias = 'ws2auto',
    [ValidateRange(22528, 48508)][int]$EvalMinFreeMiB = 22528
)

$ErrorActionPreference = 'Stop'
if ($Launch -and $Fetch) { throw 'Choose either -Launch or -Fetch' }
$Root = Split-Path -Parent $PSScriptRoot
if ([IO.Path]::GetPathRoot($Root) -ne 'D:\') { throw 'Run this script from the D: workspace' }
$Scratch = Join-Path $Root 'agent/tmp'
$Base = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$Batch = 'readout_nocontext_20261206_040924_ws2'
$RemoteRoot = "$Base/$Batch"
$RemoteGallery = "$RemoteRoot/gallery"
$Python = '/home/haohong/miniconda3/envs/readout_sdxl/bin/python'
$Ssh = Join-Path $env:SystemRoot 'System32/OpenSSH/ssh.exe'
$Scp = Join-Path $env:SystemRoot 'System32/OpenSSH/scp.exe'
$Options = @('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'UpdateHostKeys=no',
             '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=20', '-o', 'ServerAliveCountMax=3')
$Name = 'gallery_readout_nocontext.py'

function Invoke-Remote([string]$Command) {
    & $Ssh @Options $HostAlias $Command
    if ($LASTEXITCODE -ne 0) { throw "SSH on $HostAlias failed with exit code $LASTEXITCODE" }
}
function Copy-Remote([string[]]$Paths) {
    & $Scp @Options @Paths
    if ($LASTEXITCODE -ne 0) { throw "SCP on $HostAlias failed with exit code $LASTEXITCODE" }
}
function Get-Sha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Read-Json([string]$Path) {
    Get-Content -Raw -Encoding UTF8 -LiteralPath $Path | ConvertFrom-Json
}

if ($Fetch) {
    $Destination = "D:\Abschlussarbeit\1207\$Batch\gallery"
    if (Test-Path -LiteralPath $Destination) { throw "Gallery already exists at $Destination" }
    $Stage = Join-Path $Scratch ('gallery_fetch_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $Stage | Out-Null
    Copy-Remote @("${HostAlias}:$RemoteGallery/index.json", "${HostAlias}:$RemoteGallery/people.json", $Stage)
    $Index = Read-Json (Join-Path $Stage 'index.json')
    $PeopleFile = Join-Path $Stage 'people.json'
    $Directory = $Index.image_directory
    if ($Index.batch -cne $Batch -or $Directory -cnotmatch '^rows_[a-f0-9]{32}$' -or
        (Get-Sha256 $PeopleFile) -cne $Index.people_sha256) { throw 'Invalid gallery manifest' }
    $People = @( (Read-Json $PeopleFile).people )
    $Paired = @($People | Where-Object { $null -ne $_.donor_test_index }).Count
    $Rows = @($Index.rows)
    $Verified = @($Index.sparse_mse_verification)
    if ($People.Count -ne 16 -or $Paired -lt 8 -or $Rows.Count -ne (96 + $Paired) -or
        $Verified.Count -ne 2 -or @($Verified | Where-Object { $_.checked_rgb_scores -ne 36 }).Count -ne 0) {
        throw 'Incomplete gallery manifest'
    }
    $Images = Join-Path $Stage $Directory
    New-Item -ItemType Directory -Path $Images | Out-Null
    Copy-Remote @("${HostAlias}:$RemoteGallery/$Directory/*.png", $Images)
    $Seen = @{}
    foreach ($Row in $Rows) {
        if ($Row.file -cnotmatch '^person_[0-9]{4}__(all_black|rectangular)__step_(005|025|045)__(original|swap)\.png$' -or
            $Seen.ContainsKey($Row.file) -or (Get-Sha256 (Join-Path $Images $Row.file)) -cne $Row.sha256) {
            throw "Invalid or damaged gallery image $($Row.file)"
        }
        $Seen[$Row.file] = $true
    }
    if (@(Get-ChildItem -LiteralPath $Images -File).Count -ne $Rows.Count) { throw 'Unexpected gallery images' }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
    [IO.Directory]::Move($Stage, $Destination)
    Write-Host "Verified $($Rows.Count) PNGs at $Destination"
    return
}

$LocalScript = Join-Path $PSScriptRoot $Name
$Hash = Get-Sha256 $LocalScript
$Installed = Invoke-Remote ("cd '$RemoteRoot' && test ! -L gallery && mkdir -p gallery && " +
    "test ! -L 'gallery/$Name' && " +
    "if test -f 'gallery/$Name'; then sha256sum 'gallery/$Name' | cut -d ' ' -f 1; else echo missing; fi")
if ($Installed -eq 'missing') {
    $Upload = ".$Name.$([guid]::NewGuid().ToString('N')).upload"
    Copy-Remote @($LocalScript, "${HostAlias}:$RemoteGallery/$Upload")
    Invoke-Remote ("cd '$RemoteGallery' && echo '$Hash  $Upload' | sha256sum --check && " +
        "mv -n -T '$Upload' '$Name' && echo '$Hash  $Name' | sha256sum --check")
} elseif ($Installed -cne $Hash) {
    throw "A different gallery script is installed at $RemoteGallery/$Name"
}

if ($Launch) {
    $Env = "PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 " +
        "TMPDIR='$RemoteGallery/tmp' TMP='$RemoteGallery/tmp' TEMP='$RemoteGallery/tmp' " +
        "XDG_CACHE_HOME='$RemoteGallery/tmp/xdg' CUDA_CACHE_PATH='$RemoteGallery/tmp/cuda' " +
        "MPLCONFIGDIR='$RemoteGallery/tmp/matplotlib' HF_HOME=~/.cache/huggingface"
    $Command = "cd '$RemoteRoot' && test ! -f gallery/index.json && " +
        "mkdir -p gallery/tmp/xdg gallery/tmp/cuda gallery/tmp/matplotlib && " +
        "(nohup flock -n gallery/run.lock env $Env '$Python' -u -B 'gallery/$Name' " +
        "'$RemoteRoot' --wait-for-gpu --min-free $EvalMinFreeMiB >> gallery/run.log 2>&1 < /dev/null &)"
    Invoke-Remote $Command
    Write-Host "Gallery launch requested. Progress log is $RemoteGallery/run.log"
} else {
    Write-Host "Gallery script verified at $RemoteGallery/$Name"
}
