<#
  migrate_backup.ps1 - copy your personal files to a USB drive before moving to Linux.

  Safe by design: it only READS from your PC and only WRITES to the target folder.
  It never deletes or moves anything.

  Steps (each shows a progress bar):
    1. Find   - look for the usual places your data lives and measure them
    2. Choose - you pick what to include (Enter = everything recommended)
    3. Copy   - robocopy each folder to the target, resumable (run it again to continue)
    4. Verify - a second robocopy pass in list-only mode; anything still different is reported
    5. Report - manifest + log saved in logs\ so Claude can read them

  Run:
    cd C:\Users\bboul\logi-control
    powershell -ExecutionPolicy Bypass -File tools\migrate_backup.ps1 -Target "X:\Win-Backup"
  Use -ScanOnly to just measure sizes without copying.
#>
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [switch]$ScanOnly,
    [switch]$Cloud,   # target is a cloud-synced folder (OneDrive/Dropbox/Drive) on a drive you keep
    [switch]$IncludeOneDrive
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logFile = Join-Path $logDir "migrate-$stamp.log"
$manifestFile = Join-Path $logDir "migrate-manifest-$stamp.json"

function Log($m) {
    $line = "{0} {1}" -f (Get-Date -Format 'HH:mm:ss'), $m
    Add-Content -Path $logFile -Value $line
    Write-Host $m
}
function Bar($i, $n, $w = 24) {
    $f = [int][math]::Floor($w * $i / [math]::Max($n, 1))
    return '[' + ('#' * $f) + ('.' * ($w - $f)) + ']'
}
function Fmt($b) {
    if ($b -ge 1GB) { return '{0:N1} GB' -f ($b / 1GB) }
    if ($b -ge 1MB) { return '{0:N0} MB' -f ($b / 1MB) }
    return '{0:N0} KB' -f ($b / 1KB)
}

$u = $env:USERPROFILE
$targetRoot = [System.IO.Path]::GetPathRoot($Target)
if (-not (Test-Path $targetRoot)) { Write-Host "Target drive $targetRoot not found. Plug in the USB drive." -ForegroundColor Red; exit 1 }
# Refuse to back up onto a drive that is itself being formatted
$sysDrives = @('C:\', 'E:\', 'F:\', 'G:\', 'H:\')
if (-not $Cloud -and $sysDrives -contains $targetRoot.ToUpper()) {
    Write-Host "Target $targetRoot is one of the drives you plan to format. Pick the USB drive, or add -Cloud if it is a cloud-synced folder." -ForegroundColor Red; exit 1
}

# name, path, recommended, note
$candidates = @(
    @('Documents', "$u\Documents", $true, ''),
    @('Desktop', "$u\Desktop", $true, ''),
    @('Pictures', "$u\Pictures", $true, ''),
    @('Videos', "$u\Videos", $true, ''),
    @('Music', "$u\Music", $true, ''),
    @('Downloads', "$u\Downloads", $true, 'review - often junk'),
    @('Project Zomboid saves', "$u\Zomboid", $true, 'game saves'),
    @('logi-control', "$u\logi-control", $true, 'scenes + captures'),
    @('Git config', "$u\.gitconfig", $true, ''),
    @('SSH keys', "$u\.ssh", $true, 'KEEP PRIVATE - the USB must stay with you'),
    @('Claude Code config', "$u\.claude", $true, ''),
    @('DaVinci Resolve data', "$env:APPDATA\Blackmagic Design\DaVinci Resolve", $true, 'projects DB/presets; also export .drp'),
    @('Bambu Studio config', "$env:APPDATA\BambuStudio", $true, ''),
    @('Godot projects/config', "$env:APPDATA\Godot", $true, ''),
    @('CKAN', "$env:LOCALAPPDATA\CKAN", $false, 'KSP mod manager'),
    @('Steam userdata', 'H:\Steam\userdata', $true, 'Steam cloud usually has these too'),
    @('Steam config', 'H:\Steam\config', $true, ''),
    @('ModOrganizer', 'H:\ModOrganizer', $true, 'profiles + mods - may be large'),
    @('F: 3D Printing', 'F:\3D Printing', $true, ''),
    @('F: Backup', 'F:\Backup', $true, ''),
    @('F: MediaSorter Removed', 'F:\MediaSorter Removed', $true, ''),
    @('RedClicker (local only)', "$u\Downloads\RedClicker", $true, 'unpushed copy')
)
if ($IncludeOneDrive) { $candidates += , @('OneDrive (local copy)', "$u\OneDrive", $false, 'cloud-only placeholders are skipped') }

$excludeDirs = @('node_modules', '.venv', 'venv', '__pycache__', 'Cache', 'Code Cache', 'GPUCache', 'ShaderCache', '$RECYCLE.BIN', 'System Volume Information')

# ---- 1. Find -----------------------------------------------------------
Log "== 1/5 Find: measuring your folders =="
$found = @()
$i = 0
foreach ($c in $candidates) {
    $i++
    Write-Progress -Activity 'Measuring folders' -Status $c[0] -PercentComplete (100 * $i / $candidates.Count)
    $p = $c[1]
    if (-not (Test-Path -LiteralPath $p)) { Write-Host ("  {0} {1,-26} not found" -f (Bar $i $candidates.Count), $c[0]); continue }
    $item = Get-Item -LiteralPath $p -Force
    if ($item.PSIsContainer) {
        $m = Get-ChildItem -LiteralPath $p -Recurse -Force -File -ErrorAction SilentlyContinue |
            Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::Offline) -and -not ($_.Attributes -band 0x400000) -and -not ($_.Attributes -band 0x40000) } |
            Measure-Object -Property Length -Sum
        $size = [int64]($m.Sum); $count = $m.Count
    } else { $size = $item.Length; $count = 1 }
    Write-Host ("  {0} {1,-26} {2,10}  {3,7} files" -f (Bar $i $candidates.Count), $c[0], (Fmt $size), $count)
    $found += [pscustomobject]@{ Name = $c[0]; Path = $p; Size = $size; Files = $count; Rec = $c[2]; Note = $c[3]; IsDir = $item.PSIsContainer }
}
Write-Progress -Activity 'Measuring folders' -Completed
Log ("Found {0} locations, {1} total" -f $found.Count, (Fmt (($found | Measure-Object Size -Sum).Sum)))
$free = (Get-PSDrive -Name $targetRoot.Substring(0, 1)).Free
Log ("Target {0} has {1} free" -f $targetRoot, (Fmt $free))

if ($ScanOnly) {
    $found | Select-Object Name, Path, Size, Files | ConvertTo-Json | Set-Content $manifestFile
    Log "Scan only - nothing copied. Manifest: $manifestFile"
    exit 0
}

# ---- 2. Choose ---------------------------------------------------------
Log "`n== 2/5 Choose =="
for ($k = 0; $k -lt $found.Count; $k++) {
    $f = $found[$k]
    $mark = if ($f.Rec) { '*' } else { ' ' }
    Write-Host ("  {0,2}) {1} {2,-26} {3,10}  {4}" -f ($k + 1), $mark, $f.Name, (Fmt $f.Size), $f.Note)
}
$ans = Read-Host "Numbers to include, e.g. 1 2 5 (Enter = everything marked *, 'all' = everything)"
if ($ans -eq 'all') { $sel = $found }
elseif ([string]::IsNullOrWhiteSpace($ans)) { $sel = $found | Where-Object { $_.Rec } }
else { $idx = $ans -split '[ ,]+' | ForEach-Object { [int]$_ - 1 }; $sel = $idx | ForEach-Object { $found[$_] } }
$need = ($sel | Measure-Object Size -Sum).Sum
Log ("Selected {0} locations, {1}" -f @($sel).Count, (Fmt $need))
if ($need -gt $free) {
    Write-Host ("Not enough space on the target: need {0}, have {1}. Re-run and choose fewer items." -f (Fmt $need), (Fmt $free)) -ForegroundColor Red
    exit 1
}

# ---- 3. Copy -----------------------------------------------------------
Log "`n== 3/5 Copy =="
New-Item -ItemType Directory -Force -Path $Target | Out-Null
$results = @()
$n = @($sel).Count; $j = 0; $doneBytes = 0
foreach ($s in $sel) {
    $j++
    $dest = Join-Path $Target ($s.Name -replace '[:\\/ ]+', '_')
    Write-Progress -Activity 'Copying' -Status ("{0} ({1}/{2})" -f $s.Name, $j, $n) -PercentComplete (100 * ($j - 1) / $n)
    Log ("{0} [{1}/{2}] {3}  ->  {4}" -f (Bar ($j - 1) $n), $j, $n, $s.Path, $dest)
    $rlog = Join-Path $logDir ("robocopy-$stamp-$j.log")
    if ($s.IsDir) {
        # /XA:O skips cloud-only (offline) placeholders so OneDrive does not re-download
        robocopy $s.Path $dest /E /COPY:DAT /DCOPY:DAT /R:1 /W:1 /MT:8 /XA:O /XD @excludeDirs /NP /NDL /LOG:$rlog | Out-Null
    } else {
        robocopy (Split-Path $s.Path) $dest (Split-Path -Leaf $s.Path) /COPY:DAT /R:1 /W:1 /NP /LOG:$rlog | Out-Null
    }
    $rc = $LASTEXITCODE   # robocopy: 0-7 success, 8+ errors
    $doneBytes += $s.Size
    $status = if ($rc -ge 8) { 'ERRORS' } else { 'ok' }
    Log ("    robocopy exit {0} ({1})  {2} copied so far" -f $rc, $status, (Fmt $doneBytes))
    $results += [pscustomobject]@{ Name = $s.Name; Source = $s.Path; Dest = $dest; Files = $s.Files; Bytes = $s.Size; CopyExit = $rc; Status = $status; Verify = '' }
}
Write-Progress -Activity 'Copying' -Completed

# ---- 4. Verify ---------------------------------------------------------
Log "`n== 4/5 Verify (list-only pass; anything listed is missing or different) =="
$v = 0
foreach ($r in $results) {
    $v++
    Write-Progress -Activity 'Verifying' -Status $r.Name -PercentComplete (100 * $v / $results.Count)
    $src = ($sel | Where-Object { $_.Name -eq $r.Name }).Path
    if (Test-Path -LiteralPath $src -PathType Container) {
        $out = robocopy $src $r.Dest /E /L /XA:O /XD @excludeDirs /NJH /NJS /NP /NDL /R:0 /W:0
        $diff = @($out | Where-Object { $_ -match '\S' -and $_ -notmatch '^\s*$' }).Count
    } else { $diff = if (Test-Path -LiteralPath (Join-Path $r.Dest (Split-Path -Leaf $src))) { 0 } else { 1 } }
    $r.Verify = if ($diff -eq 0) { 'identical' } else { "$diff differ" }
    Log ("  {0} {1,-26} {2}" -f (Bar $v $results.Count), $r.Name, $r.Verify)
}
Write-Progress -Activity 'Verifying' -Completed

# ---- 5. Report ---------------------------------------------------------
$results | ConvertTo-Json | Set-Content $manifestFile
$bad = @($results | Where-Object { $_.Status -ne 'ok' -or $_.Verify -ne 'identical' })
Log "`n== 5/5 Report =="
Log ("Copied {0} locations, {1}. Problems: {2}" -f $results.Count, (Fmt $doneBytes), $bad.Count)
foreach ($b in $bad) { Log ("  CHECK: {0} (exit {1}, {2}) see robocopy logs in {3}" -f $b.Name, $b.CopyExit, $b.Verify, $logDir) }
Log "Manifest: $manifestFile"
Log "Log:      $logFile"
if ($bad.Count -eq 0) { Write-Host "`nAll copied and verified. Files are copied locally; WAIT for your cloud client to finish uploading (no pending/sync icons), then finish the checklist (docs\MIGRATION.md)." -ForegroundColor Green }
else { Write-Host "`nSome folders need attention. Run again to resume, or tell Claude." -ForegroundColor Yellow }
