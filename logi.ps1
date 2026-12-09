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
  $steps = 4
  function Step($n, $msg) { Write-Progress -Activity 'Updating logi-control' -Status "[$n/$steps] $msg" -PercentComplete (($n - 1) / $steps * 100); Write-Host "[$n/$steps] $msg" -ForegroundColor Cyan }
  Step 1 'Pulling latest code'
  git pull --ff-only 2>&1 | ForEach-Object { Write-Host "      $_" }
  Step 2 'Checking Python environment'
  if (-not (Test-Path $py)) { Write-Host '      creating .venv (first time only)'; & py -3 -m venv .venv 2>&1 | Out-Null } else { Write-Host '      .venv present' }
  Step 3 'Installing dependencies'
  & $py -m pip install -q --upgrade -r requirements.txt 2>&1 | Out-Null
  Write-Host '      done'
  Step 4 'Listing tools'
  $n = @(Get-Tools).Count
  Write-Host "      $n tool(s) available"
  Write-Progress -Activity 'Updating logi-control' -Completed
  Write-Host ('Update complete, at commit ' + (git rev-parse --short HEAD)) -ForegroundColor Green
  $ErrorActionPreference = $old
}

function Get-Tools {
  Get-ChildItem tools -Filter *.py -ErrorAction SilentlyContinue | ForEach-Object {
    $first = (Get-Content $_.FullName -TotalCount 1) -replace '^\s*(r?"""|#)\s*', '' -replace '"""\s*$', ''
    $desc = ($first -replace '^[^ ]+ - ', '')
    $tag = 'tool'
    if ($desc -match '^\[(\w+)\]\s*') { $tag = $Matches[1]; $desc = $desc -replace '^\[\w+\]\s*', '' }
    [pscustomobject]@{ Name = $_.BaseName; Path = $_.FullName; Desc = $desc; Tag = $tag }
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
  @{ Key='gui'; Desc='Open the control window'; Args=@('gui') },
  @{ Key='status'; Desc='Battery, DPI, polling rate'; Args=@('status') },
  @{ Key='dpi';    Desc='Mouse DPI';                      Args=@('dpi') },
  @{ Key='rate';   Desc='Mouse polling rate';         Args=@('rate') },
  @{ Key='light';  Desc='Lighting (keyboard or mouse)';   Args=@('light') },
  @{ Key='headset'; Desc='Headset sidetone and EQ presets';   Args=@('headset') },
  @{ Key='scene';  Desc='Apply a lighting scene to everything';   Args=@('scene') }
)

$logDir = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$logFile = Join-Path $logDir ("session-{0:yyyyMMdd-HHmmss}.log" -f (Get-Date))
Start-Transcript -Path $logFile -Force | Out-Null
Write-Host "Logging this session to: $logFile" -ForegroundColor DarkGray
# keep only the 20 newest session logs
Get-ChildItem $logDir -Filter 'session-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -Skip 20 | Remove-Item -Force -ErrorAction SilentlyContinue
try {
if ($args.Count -gt 0) {
  switch ($args[0]) {
    'update' { Update-All; return }
    'tool'   { $t = Get-Tools | Where-Object Name -eq $args[1]; if ($t) { Run-Tool $t ($args | Select-Object -Skip 2) } else { Write-Host "No tool '$($args[1])'" }; return }
    default  { & $py -m logi_control @args; return }
  }
}

if (-not (Test-Path $py)) { Update-All }
$showDev = $false
$restart = $false
while ($true) {
  $tools = @(Get-Tools)
  Write-Host "`n=== logi-control ===" -ForegroundColor Cyan
  $i = 1; $map = @{}
  function Show-Item($label, $desc, $entry) { Write-Host ("  {0,2}) {1,-18} {2}" -f $script:i, $label, $desc); $script:map["$($script:i)"] = $entry; $script:i++ }
  Write-Host ' Controls' -ForegroundColor DarkCyan
  foreach ($b in $builtin) { Show-Item $b.Key $b.Desc @{ kind='b'; v=$b } }
  $cap = @($tools | Where-Object Tag -eq 'capture')
  if ($cap.Count) { Write-Host ' Learn a device (records G HUB)' -ForegroundColor DarkCyan; foreach ($t in $cap) { Show-Item ($t.Name -replace '^capture_','learn-') $t.Desc @{ kind='t'; v=$t } } }
  $other = @($tools | Where-Object { $_.Tag -notin 'capture','dev' })
  if ($other.Count) { Write-Host ' Tools' -ForegroundColor DarkCyan; foreach ($t in $other) { Show-Item $t.Name $t.Desc @{ kind='t'; v=$t } } }
  if ($showDev) { Write-Host ' Developer' -ForegroundColor DarkCyan; foreach ($t in @($tools | Where-Object Tag -eq 'dev')) { Show-Item $t.Name $t.Desc @{ kind='t'; v=$t } } }
  Write-Host '  u) update   d) developer tools   q) quit' -ForegroundColor DarkGray
  $c = (Read-Host 'Choose').Trim().ToLower()
  if ($c -eq 'q') { break }
  if ($c -eq 'u') {
    $before = (git rev-parse HEAD)
    Update-All
    if ((git rev-parse HEAD) -ne $before) { Write-Host 'New version installed, restarting the menu...' -ForegroundColor Green; $restart = $true; break }
    continue
  }
  if ($c -eq 'd') { $showDev = -not $showDev; continue }
  if (-not $map.ContainsKey($c)) { continue }
  $extra = @()
  $sel = $map[$c]
  if ($sel.kind -eq 'b' -and $sel.v.Key -in 'dpi','rate') {
    $val = Read-Host 'Value to set (Enter = just show)'
    if ($val) { $extra = @('--set', $val) }
  }
  if ($sel.kind -eq 'b' -and $sel.v.Key -eq 'light') {
    Write-Host '  examples:  demo | release | mouse solid 255 0 0 | keyboard off |   solid 255 0 0   |   off   |   cycle 5000   |   key A 255 255 255'
    $line = Read-Host 'Lighting command (Enter = back to menu)'
    if (-not $line) { continue }
    $extra = @($line -split '\s+' | Where-Object { $_ })
  }
  if ($sel.kind -eq 'b' -and $sel.v.Key -eq 'headset') {
    Write-Host '  examples:  70 (sidetone) | sweep | eq flat | eq bass | eq fps | eq moba | eq 3 0 0 0 4   (EQ numbers = dB for 80, 240, 750, 2200, 6600 Hz)   Enter alone = back'
    while ($true) {
      $lv = Read-Host 'Headset (Enter = back to menu)'
      if (-not $lv) { break }
      if ($lv -eq 'sweep') { $hx = @('sweep') }
      elseif ($lv -match '^eq\s+(.+)$') { $hx = @('eq', '--extra', $Matches[1]) }
      else { $hx = @('sidetone', $lv) }
      try { & $py -m logi_control headset @hx } catch { Write-Host $_ -ForegroundColor Red }
    }
    continue
  }
  if ($sel.kind -eq 'b' -and $sel.v.Key -eq 'scene') {
    & $py -m logi_control scene list | ForEach-Object { Write-Host "   $_" }
    $nm = Read-Host 'Scene name (Enter = back to menu)'
    if (-not $nm) { continue }
    $extra = @('apply', $nm)
  }
  try {
    if ($sel.kind -eq 'b') { & $py -m logi_control @($sel.v.Args) @extra } else { Run-Tool $sel.v $extra }
  } catch { Write-Host $_ -ForegroundColor Red }
}
} finally {
  try { Stop-Transcript | Out-Null } catch {}
  Copy-Item $logFile (Join-Path $logDir 'latest.log') -Force -ErrorAction SilentlyContinue
}
if ($restart) { & $PSCommandPath }
