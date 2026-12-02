# Poll a batch until it ends, then download it in full (fetch_batch.ps1).
# Reads batch name / remote base / analysis command from agent\experiments\<ExpId>\deploy.json,
# or takes -Batch directly. Writes remote_status.json and watch.log next to deploy.json.
# Exit codes: 0 complete + fetched, 2 failed/stopped (not fetched), 3 SSH kept failing.
#
#   powershell -ExecutionPolicy Bypass -File ...\workstation\watch_batch.ps1 -ExpId 20261118_xxx
param(
    [string]$ExpId = '',
    [string]$Batch = '',
    [string]$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1',
    [string]$Analyze = '',
    [int]$IntervalMinutes = 30,
    [string]$HostAlias = 'ws2auto'
)
$ErrorActionPreference = 'Stop'
$PG = Split-Path -Parent $PSScriptRoot
if ($ExpId) {
    $ExpDir = Join-Path $PG "agent\experiments\$ExpId"
    $d = Get-Content (Join-Path $ExpDir 'deploy.json') -Raw | ConvertFrom-Json
    if (-not $Batch) { $Batch = $d.batch }
    if ($d.remote_base) { $RemoteBase = $d.remote_base }
    if (-not $Analyze -and $d.analyze) { $Analyze = $d.analyze }
    if (-not $PSBoundParameters.ContainsKey('HostAlias') -and $d.host_alias) { $HostAlias = $d.host_alias }
} else {
    $ExpDir = Join-Path $PG "agent\tmp\watch_$Batch"
    New-Item -ItemType Directory -Force $ExpDir | Out-Null
}
if (-not $Batch) { throw 'no batch name' }
# Launched from Git Bash, MSYS rewrites '/home/...' into 'F:/Git/home/...'; fail fast instead of looping on "ssh failed".
if ($RemoteBase -notmatch '^/' -or $Analyze -match '[A-Za-z]:/') {
    throw "remote path was rewritten to a Windows path ($RemoteBase). Start this from PowerShell, or set MSYS_NO_PATHCONV=1."
}
$Log = Join-Path $ExpDir 'watch.log'
$StatusJson = Join-Path $ExpDir 'remote_status.json'
function Note($text) {
    $line = (Get-Date -Format 'yyyy-MM-dd HH:mm') + ' ' + $text
    Write-Host $line
    Add-Content -Path $Log -Value $line -Encoding UTF8
}

Note "watch $Batch every $IntervalMinutes min"
$errors = 0
while ($true) {
    $summary = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'remote_status.ps1') `
        -Batch $Batch -RemoteBase $RemoteBase -HostAlias $HostAlias -OutJson $StatusJson
    $code = $LASTEXITCODE
    $head = ($summary | Select-Object -First 1)
    if ($code -ne 0) {
        $errors++
        Note "status error ($errors): $head"
        if ($errors -ge 6) { Note 'giving up: SSH keeps failing'; exit 3 }
    } else {
        $errors = 0
        Note $head
        $state = (Get-Content $StatusJson -Raw | ConvertFrom-Json).state
        if ($state -eq 'complete') {
            Note 'complete - downloading'
            $fetchArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'fetch_batch.ps1'),
                           '-Batch', $Batch, '-RemoteBase', $RemoteBase, '-HostAlias', $HostAlias)
            if ($Analyze) { $fetchArgs += @('-Analyze', $Analyze) }   # an empty argument would be dropped by PowerShell 5.1
            & powershell @fetchArgs
            if ($LASTEXITCODE -ne 0) { Note 'download failed'; exit 3 }
            Note 'downloaded'
            exit 0
        }
        if ($state -eq 'failed' -or $state -eq 'stopped') { Note "batch $state - not downloading"; exit 2 }
    }
    Start-Sleep -Seconds (60 * $IntervalMinutes)
}
