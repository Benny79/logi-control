# logi-control launcher. Usage:
#   .\logi.ps1              interactive menu
#   .\logi.ps1 update       pull latest code + dependencies
#   .\logi.ps1 status       any built-in command, e.g.  .\logi.ps1 dpi --set 1600
#   .\logi.ps1 tool probe   run tools\probe.py
# New tools: any tools\*.py with a docstring on its first line appears in the menu after an update.
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$env:PYTHONPATH = Join-Path $PSScriptRoot 'src'

function Update-All {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  Write-Host '== updating' -ForegroundColor Cyan
  git pull --ff-only 2>&1 | Out-Host
  if (-not (Test-Path $py)) { & py -3 -m venv .venv 2>&1 | Out-Null }
  & $py -m pip install -q --upgrade -r requirements.txt 2>&1 | Out-Null
  $ErrorActionPreference = $old
  Write-Host ('== at ' + (git rev-parse --short HEAD)) -ForegroundColor Cyan
}

function Get-Tools {
  Get-ChildItem tools -Filter *.py -ErrorAction SilentlyContinue | ForEach-Object {
    $first = (Get-Content $_.FullName -TotalCount 1) -replace '^\s*(r?"""|#)\s*', ''
    [pscustomobject]@{ Name = $_.BaseName; Path = $_.FullName; Desc = $first }
  }
}

function Run-Tool($t, $extra) {
  if ($t.Name -eq 'probe') {
    $lg = Get-Process -Name 'lghub*' -ErrorAction SilentlyContinue
    if ($lg) { Write-Host 'G HUB is running; results are best with it closed.' -ForegroundColor Yellow }
    & $py -m pip install -q hidapi 2>&1 | Out-Null
    & $py -I $t.Path --out probe-output @extra
  } else { & $py $t.Path @extra }
}

$builtin = @(
  @{ Key='status'; Desc='Battery, DPI, polling rate of all devices'; Args=@('status') },
  @{ Key='dpi';    Desc='Show / set mouse DPI';                      Args=@('dpi') },
  @{ Key='rate';   Desc='Show / set mouse polling interval';         Args=@('rate') }
)

if ($args.Count -gt 0) {
  switch ($args[0]) {
    'update' { Update-All; return }
    'tool'   { $t = Get-Tools | Where-Object Name -eq $args[1]; if ($t) { Run-Tool $t ($args | Select-Object -Skip 2) } else { Write-Host "No tool '$($args[1])'" }; return }
    default  { & $py -m logi_control @args; return }
  }
}

if (-not (Test-Path $py)) { Update-All }
while ($true) {
  $tools = @(Get-Tools)
  Write-Host "`n=== logi-control ===" -ForegroundColor Cyan
  $i = 1; $map = @{}
  foreach ($b in $builtin) { Write-Host ("  {0}) {1,-8} {2}" -f $i, $b.Key, $b.Desc); $map["$i"] = @{ kind='b'; v=$b }; $i++ }
  foreach ($t in $tools)   { Write-Host ("  {0}) {1,-8} {2}" -f $i, $t.Name, $t.Desc); $map["$i"] = @{ kind='t'; v=$t }; $i++ }
  Write-Host '  u) update     q) quit'
  $c = (Read-Host 'Choose').Trim().ToLower()
  if ($c -eq 'q') { break }
  if ($c -eq 'u') { Update-All; continue }
  if (-not $map.ContainsKey($c)) { continue }
  $extra = @()
  $sel = $map[$c]
  if ($sel.kind -eq 'b' -and $sel.v.Key -in 'dpi','rate') {
    $val = Read-Host 'Value to set (blank = just show)'
    if ($val) { $extra = @('--set', $val) }
  }
  try {
    if ($sel.kind -eq 'b') { & $py -m logi_control @($sel.v.Args) @extra } else { Run-Tool $sel.v $extra }
  } catch { Write-Host $_ -ForegroundColor Red }
}
