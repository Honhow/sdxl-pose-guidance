# One status check of a batch on workstation2 (password-free alias ws2auto).
# Prints a short summary and the raw JSON line; with -OutJson also saves the JSON.
#
#   powershell -ExecutionPolicy Bypass -File ...\workstation\remote_status.ps1 -Batch dose_study_20261116_1340
param(
    [Parameter(Mandatory = $true)][string]$Batch,
    [string]$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1',
    [string]$HostAlias = 'ws2auto',
    [string]$OutJson = ''
)
$ErrorActionPreference = 'Stop'
$lines = & ssh $HostAlias "cd '$RemoteBase/$Batch' && python3 status_remote.py `$PWD"
if ($LASTEXITCODE -ne 0) { Write-Host 'STATUS_ERROR ssh failed'; exit 3 }
$line = $lines | Where-Object { $_ -like 'BATCH_STATUS *' } | Select-Object -Last 1
if (-not $line) { Write-Host 'STATUS_ERROR no BATCH_STATUS line'; $lines | Write-Host; exit 3 }
$json = $line.Substring(13)
if ($OutJson) { [System.IO.File]::WriteAllText($OutJson, $json, (New-Object System.Text.UTF8Encoding $false)) }
$s = $json | ConvertFrom-Json
$checked = [DateTimeOffset]::FromUnixTimeSeconds([long]$s.checked_epoch).ToLocalTime().ToString('yyyy-MM-dd HH:mm')
Write-Host ("STATE {0}  generated {1}/{2}  checked {3}" -f $s.state, $s.generated, $s.total, $checked)
foreach ($c in $s.cases) {
    $flag = if ($c.failure) { 'FAILED' } elseif ($c.evaluated) { 'evaluated' } else { '' }
    Write-Host ("  {0,-42} gen={1} {2}" -f $c.case, $c.generated, $flag)
}
if ($s.waiting) { Write-Host ('  waiting: ' + ($s.waiting | ConvertTo-Json -Compress)) }
if ($s.failure) { Write-Host ('  failure: ' + ($s.failure | ConvertTo-Json -Compress)) }
