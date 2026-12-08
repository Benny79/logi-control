# Read-only status: battery, DPI, polling rate. Usage: .\status.ps1   (or: .\status.ps1 dpi --set 1600)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$ErrorActionPreference = 'Continue'
git pull --ff-only 2>&1 | Out-Host
& py -3 -m venv .venv 2>&1 | Out-Null
& .\.venv\Scripts\python.exe -m pip install -q -r requirements.txt 2>&1 | Out-Null
$ErrorActionPreference = 'Stop'
$env:PYTHONPATH = "$PSScriptRoot\src"
if ($args.Count -eq 0) { $args = @('status') }
& .\.venv\Scripts\python.exe -m logi_control @args
