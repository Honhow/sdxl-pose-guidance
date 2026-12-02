# Stage on D:, upload a new washout batch, optionally launch. Existing results are never removed.
param([switch]$Launch, [string]$HostAlias = 'ws2auto')
$ErrorActionPreference = 'Stop'
$PG = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path
if ([IO.Path]::GetPathRoot($PG) -ne 'D:\') { throw 'All local staging must stay on D:' }
$RemoteBase = '/mnt/seagate10tb/haohong/readout_guidance/experiments_outpainting/sdxl_hybrik_action6_s1_black_wider_v1'
$Name = 'washout_' + (Get-Date -Format 'yyyyMMdd_HHmm')
$DeployDir = Join-Path $PG 'deploy'
$Stage = Join-Path $DeployDir $Name
if (Test-Path -LiteralPath $Stage) { throw "Staging already exists: $Stage" }
New-Item -ItemType Directory $Stage | Out-Null
Copy-Item -Recurse (Join-Path $PG 'project') (Join-Path $Stage 'project')
foreach ($f in 'batch.py','evaluate_uncorrected.py','status_remote.py','analyze_dose.py','analyze_washout.py','export_hybrik_3d.py') {
    Copy-Item (Join-Path $PG "workstation\$f") $Stage
}
$Manifest = Join-Path $PG 'inputs\washout\cases.json'
Copy-Item $Manifest $Stage
Copy-Item (Join-Path $PG 'inputs\fixed-shape\text_conditions.npz') $Stage
Copy-Item -Recurse (Join-Path $PG 'inputs\dose-study\source_pose') (Join-Path $Stage 'source_pose')
$Cases = (Get-Content -Raw -Encoding UTF8 $Manifest | ConvertFrom-Json).cases
foreach ($c in $Cases) {
    $parts = $c.Split('/')
    $dest = Join-Path $Stage ('cases\' + $parts[0])
    New-Item -ItemType Directory -Force $dest | Out-Null
    Copy-Item -Recurse (Join-Path $PG ('inputs\fixed-shape\cases\' + $c.Replace('/','\'))) (Join-Path $dest $parts[1])
}
$Archive = Join-Path $DeployDir ($Name + '.tgz')
$WinTar = Join-Path $env:SystemRoot 'System32\tar.exe'
& $WinTar --exclude='__pycache__' -czf $Archive -C $DeployDir $Name
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
& scp $Archive ($HostAlias + ':' + $RemoteBase + '/')
if ($LASTEXITCODE -ne 0) { throw 'scp failed' }
$Remote = "cd '$RemoteBase' && test ! -e '$Name' && tar xzf '$Name.tgz' && cd '$Name'"
if ($Launch) { $Remote += ' && python3 -u batch.py' }
& ssh $HostAlias $Remote
if ($LASTEXITCODE -ne 0) { throw 'Remote unpack/launch failed' }
$Analyze = "/home/haohong/miniconda3/envs/readout/bin/python analyze_washout.py . --source-pose-dir source_pose && /home/haohong/miniconda3/envs/readout/bin/python analyze_dose.py . --source-pose-dir source_pose"
$Receipt = @{remote_base=$RemoteBase; batch=$Name; analyze=$Analyze; deployed_at=(Get-Date).ToString('o')}
$ReceiptPath = Join-Path $PG 'agent\experiments\20261117_washout\deploy.json'
[IO.File]::WriteAllText($ReceiptPath, ($Receipt | ConvertTo-Json) + "`n", [Text.UTF8Encoding]::new($false))
Write-Host "Remote batch: $RemoteBase/$Name"
Write-Host "Status: ssh $HostAlias python3 '$RemoteBase/$Name/status_remote.py' '$RemoteBase/$Name'"
Write-Host "Analysis: ssh $HostAlias `"cd '$RemoteBase/$Name' && $Analyze`""
Write-Host "Receipt: $ReceiptPath"
