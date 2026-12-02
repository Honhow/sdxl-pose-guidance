# Deploy the dose study (groups C0-C4) to workstation2 and optionally launch it.
# Everything local stays on D: (staging folder PoseGuidance\deploy\). Nothing is written to C:.
#
#   powershell -ExecutionPolicy Bypass -File D:\Abschlussarbeit\Masterarbeit\PoseGuidance\workstation\deploy_dose_study.ps1
#   ... add -Launch to start the batch right after upload.
#
# Uses scp/ssh with the existing "workstation2" alias (expect the usual password prompts).
param([switch]$Launch)
$ErrorActionPreference = 'Stop'

$PG = Split-Path -Parent $PSScriptRoot                       # ...\PoseGuidance
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$Name = 'dose_study_' + (Get-Date -Format 'yyyyMMdd_HHmm')
$DeployDir = Join-Path $PG 'deploy'
$Stage = Join-Path $DeployDir $Name
New-Item -ItemType Directory -Force $Stage | Out-Null

# Code
Copy-Item -Recurse (Join-Path $PG 'project') (Join-Path $Stage 'project')
Get-ChildItem -Recurse -Directory -Filter '__pycache__' (Join-Path $Stage 'project') | Remove-Item -Recurse -Force
foreach ($f in 'batch.py', 'evaluate_uncorrected.py', 'status_remote.py', 'analyze_dose.py') {
    Copy-Item (Join-Path $PG "workstation\$f") $Stage
}
# Inputs: manifest, frozen text, source poses for evaluation, and the four cases from the fixed-shape inputs
$Manifest = Join-Path $PG 'inputs\dose-study\cases.json'
Copy-Item $Manifest $Stage
Copy-Item (Join-Path $PG 'inputs\fixed-shape\text_conditions.npz') $Stage
Copy-Item -Recurse (Join-Path $PG 'inputs\dose-study\source_pose') (Join-Path $Stage 'source_pose')
$Cases = (Get-Content $Manifest -Raw | ConvertFrom-Json).cases
foreach ($c in $Cases) {
    $parts = $c.Split('/')
    $dest = Join-Path $Stage ("cases\" + $parts[0])
    New-Item -ItemType Directory -Force $dest | Out-Null
    Copy-Item -Recurse (Join-Path $PG ("inputs\fixed-shape\cases\" + $parts[0] + "\" + $parts[1])) (Join-Path $dest $parts[1])
}

# Pack on D: and upload (scp/tar keep bytes intact; no PowerShell redirection of binary data)
$Archive = Join-Path $DeployDir ($Name + '.tgz')
& tar.exe -czf $Archive -C $DeployDir $Name
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
Write-Host "Packed $Archive"
& scp $Archive ("workstation2:" + $RemoteBase + "/")
if ($LASTEXITCODE -ne 0) { throw 'scp failed' }

$Remote = "cd '$RemoteBase' && tar xzf '$Name.tgz' && rm '$Name.tgz' && cd '$Name' && ls"
if ($Launch) { $Remote += " && python3 -u batch.py" }
& ssh workstation2 $Remote
if ($LASTEXITCODE -ne 0) { throw 'remote unpack/launch failed' }

Write-Host ""
Write-Host "Remote batch folder: $RemoteBase/$Name"
Write-Host "Status:   ssh workstation2 `"cd '$RemoteBase/$Name' && python3 status_remote.py '$RemoteBase/$Name'`""
Write-Host "Analysis: ssh workstation2 `"cd '$RemoteBase/$Name' && /home/haohong/miniconda3/envs/readout/bin/python analyze_dose.py . --source-pose-dir source_pose`""
if (-not $Launch) { Write-Host "Launch:   ssh workstation2 `"cd '$RemoteBase/$Name' && python3 -u batch.py`"" }
