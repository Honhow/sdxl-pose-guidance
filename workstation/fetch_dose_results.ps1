# Fetch a snapshot of the dose study from workstation2 into D:\Abschlussarbeit\<MMdd>\<batch>.
# One SSH connection (usual password prompts): writes status + analysis on the remote side into
# <batch>/analysis/, then streams the whole batch folder as tar straight to D:. Nothing goes to C:.
#
#   powershell -ExecutionPolicy Bypass -File D:\Abschlussarbeit\Masterarbeit\PoseGuidance\workstation\fetch_dose_results.ps1
param(
    [string]$Batch = 'dose_study_20261116_1340',
    [string]$DateFolder = (Get-Date -Format 'MMdd')
)
$ErrorActionPreference = 'Stop'

$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$Py = '/home/haohong/miniconda3/envs/readout/bin/python'
$Dest = Join-Path 'D:\Abschlussarbeit' $DateFolder
New-Item -ItemType Directory -Force $Dest | Out-Null
if (Test-Path (Join-Path $Dest $Batch)) { throw "$Dest\$Batch already exists - not overwriting" }
$Archive = Join-Path $Dest ($Batch + '.tar')

# Remote: status + analysis (kept in analysis/), sizes to stderr, then tar of the batch folder to stdout.
$Remote = "cd '$RemoteBase/$Batch' && mkdir -p analysis && " +
          "python3 status_remote.py `$PWD > analysis/status_snapshot.txt 2>&1; " +
          "$Py analyze_dose.py . --source-pose-dir source_pose > analysis/analysis_stdout.txt 2>&1; " +
          "cat analysis/analysis_stdout.txt >&2; du -sh . outputs/* >&2; " +
          "tar cf - --exclude=__pycache__ -C '$RemoteBase' '$Batch'"

# Run ssh with stdout copied byte-for-byte to the archive (PowerShell pipes would corrupt binary data);
# the console stays attached so the password prompts work as usual.
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = 'ssh'
$psi.Arguments = 'workstation2 "' + $Remote + '"'
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$proc = [System.Diagnostics.Process]::Start($psi)
$out = [System.IO.File]::Create($Archive)
try { $proc.StandardOutput.BaseStream.CopyTo($out) } finally { $out.Close() }
$proc.WaitForExit()
Write-Host ("ssh exit code {0}, archive {1:N1} MB" -f $proc.ExitCode, ((Get-Item $Archive).Length / 1MB))
# tar exits 1 when files changed while reading (batch still running) - the archive is still usable.

& tar.exe -xf $Archive -C $Dest
if ($LASTEXITCODE -ne 0) { throw "extract failed - archive kept at $Archive" }
Remove-Item $Archive
Write-Host "Saved to $Dest\$Batch"
Get-Content (Join-Path $Dest "$Batch\analysis\analysis_stdout.txt")
