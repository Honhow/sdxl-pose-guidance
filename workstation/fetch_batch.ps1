# Download a whole batch folder from workstation2 to D:\Abschlussarbeit\<MMdd>\<batch>.
# One SSH connection: status snapshot (+ optional analysis) into <batch>/analysis/, then the folder as tar.
#
#   powershell -ExecutionPolicy Bypass -File ...\workstation\fetch_batch.ps1 -Batch dose_study_20261116_1340 `
#       -Analyze "/home/haohong/miniconda3/envs/readout/bin/python analyze_dose.py . --source-pose-dir source_pose"
param(
    [Parameter(Mandatory = $true)][string]$Batch,
    [string]$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1',
    [string]$Analyze = '',
    [string]$DateFolder = (Get-Date -Format 'MMdd'),
    [string]$HostAlias = 'ws2auto'
)
$ErrorActionPreference = 'Stop'
# Always Windows bsdtar: from Git Bash, "tar.exe" resolves to GNU tar, which treats "D:..." as a remote host.
$WinTar = Join-Path $env:SystemRoot 'System32\tar.exe'
if ($Analyze -match '"') { throw 'Analyze command must not contain double quotes' }

$Dest = Join-Path 'D:\Abschlussarbeit' $DateFolder
New-Item -ItemType Directory -Force $Dest | Out-Null
# Never overwrite an earlier snapshot: a second download of the same batch goes to <batch>_final (then _final_HHmm).
$Target = $Batch
if (Test-Path (Join-Path $Dest $Target)) { $Target = $Batch + '_final' }
if (Test-Path (Join-Path $Dest $Target)) { $Target = $Batch + '_final_' + (Get-Date -Format 'HHmm') }
if (Test-Path (Join-Path $Dest $Target)) { throw "$Dest\$Target already exists - not overwriting" }
$Archive = Join-Path $Dest ($Target + '.tar')

$Remote = "cd '$RemoteBase/$Batch' && mkdir -p analysis && " +
          "python3 status_remote.py `$PWD > analysis/status_snapshot.txt 2>&1; "
if ($Analyze) {
    $Remote += "( $Analyze ) > analysis/analysis_stdout.txt 2>&1; cat analysis/analysis_stdout.txt >&2; "
}
$Remote += "du -sh . >&2; tar cf - --exclude=__pycache__ -C '$RemoteBase' '$Batch'"

# stdout copied byte-for-byte (PowerShell pipes would corrupt binary data); console stays attached for prompts.
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = 'ssh'
$psi.Arguments = $HostAlias + ' "' + $Remote + '"'
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$proc = [System.Diagnostics.Process]::Start($psi)
$out = [System.IO.File]::Create($Archive)
try { $proc.StandardOutput.BaseStream.CopyTo($out) } finally { $out.Close() }
$proc.WaitForExit()
$size = (Get-Item $Archive).Length
Write-Host ("ssh exit code {0}, archive {1:N1} MB" -f $proc.ExitCode, ($size / 1MB))
# tar exits 1 when files changed while reading (batch still running); the archive is still usable.
if ($size -lt 10240) { Remove-Item $Archive; throw 'archive empty - connection or remote command failed' }

if ($Target -eq $Batch) {
    & $WinTar -xf $Archive -C $Dest
    if ($LASTEXITCODE -ne 0) { throw "extract failed - archive kept at $Archive" }
} else {
    # the archive's top folder is <batch>; extract next to it and rename
    $Tmp = Join-Path $Dest ('_extract_' + $Target)
    New-Item -ItemType Directory -Force $Tmp | Out-Null
    & $WinTar -xf $Archive -C $Tmp
    if ($LASTEXITCODE -ne 0) { throw "extract failed - archive kept at $Archive, partial files in $Tmp" }
    Move-Item (Join-Path $Tmp $Batch) (Join-Path $Dest $Target)
    Remove-Item $Tmp
}
Remove-Item $Archive
Write-Host "FETCHED $Dest\$Target"
