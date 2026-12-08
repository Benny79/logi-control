<#
  run.ps1 - launcher for logi-control tools (Windows).
  Pulls the latest code, makes a private Python environment, installs dependencies, runs the probe.
      .\run.ps1              # run the probe
      .\run.ps1 -NoUpdate    # skip git pull
#>
param([switch]$NoUpdate)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if(-not $NoUpdate -and (Get-Command git -ErrorAction SilentlyContinue)){
  Write-Host "Updating from GitHub..." -ForegroundColor Cyan
  # git prints progress to stderr; don't let PowerShell treat that as an error
  $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  git pull --ff-only 2>&1 | ForEach-Object { Write-Host "  $_" }
  $ErrorActionPreference = $prev
}

$running = Get-Process -Name 'lghub*' -ErrorAction SilentlyContinue
if($running){
  Write-Host "`nLogitech G HUB is running. Quit it from the tray icon first (right-click > Quit), then re-run." -ForegroundColor Yellow
  Write-Host "Processes: $($running.ProcessName -join ', ')"
  $a = Read-Host "Continue anyway? (y/N)"
  if($a -ne 'y'){ exit 1 }
}

if(-not (Test-Path .venv)){
  Write-Host "Creating Python environment..." -ForegroundColor Cyan
  if(Get-Command py -ErrorAction SilentlyContinue){ py -3 -m venv .venv } else { python -m venv .venv }
}
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
& $py -m pip install --quiet --disable-pip-version-check -r requirements.txt 2>&1 | Out-Null
$ErrorActionPreference = $prev
& $py -I (Join-Path $PSScriptRoot 'tools\probe.py') --out (Join-Path $PSScriptRoot 'probe-output')
