# Context for Claude Code (read this first)

Owner: Ben. This machine is his desktop PC, just moved from Windows 11 to CachyOS (Arch, KDE Plasma, Wayland).
This repo, `logi-control`, is his own replacement for Logitech G HUB (G915 keyboard, G502 mouse, PRO X 2 headset) plus an
audio headset/speaker switcher. Run it with `./run.sh` (menu), `./run.sh gui`, `./run.sh audio gui`. Docs: README.md.

## How Ben wants things done
- Always show the working directory in shell commands (start with a `cd`).
- Every script/tool/launcher you write must show a progress bar or step-by-step progress while it runs.
- Write logs somewhere Claude can read (logs/ in the project) instead of asking him to copy and paste.
- Keep code OS agnostic where reasonable (the repo also runs on Windows).
- Give exact names (menu label vs file name) when giving instructions.
- Ask before `sudo`, formatting, partitioning, or deleting anything.

## Migration state
Details: `docs/migration-inventory.md` (hardware, app-by-app Linux replacements, games, repos) and `docs/MIGRATION.md` (checklist).
- Done: CachyOS installed on an NVMe drive (confirm with `lsblk`); NVIDIA driver; GitHub auth (`gh`); repos cloned;
  logi-control working (lighting, headset sidetone/EQ, audio switching, tray app, autostart, app-menu entries);
  Claude Code installed.
- Not done / ask Ben before assuming: restoring files from cloud (OneDrive, a `Win-Backup` folder was planned, never verified);
  installing apps (Steam, browser, Vesktop, Bambu Studio, DaVinci Resolve, OBS, MangoHud, KDE Connect, Okular, Canon printers);
  deciding what to do with the old drives.
- Old drives (all were BitLocker-encrypted NTFS from Windows; recovery keys are with Ben, never write them anywhere):
  Samsung 990 EVO Plus 2 TB NVMe (old Windows C: and H: Steam library), Samsung 970 EVO 1 TB NVMe (old G: games),
  SanDisk SSD PLUS 1 TB SATA (old E:), PNY CS900 120 GB SATA (old F:, he cleared it). Steam/Proton games need ext4 or btrfs, not NTFS.
  Identify drives by model/size with `lsblk -o NAME,MODEL,SIZE,FSTYPE,MOUNTPOINT`. Never format a drive until Ben has said which one and confirmed what is on it.
- Hardware: Ryzen 7 5800X, ASUS TUF B550-PLUS, RTX 3060 Ti, 2x16 GB RAM (check XMP/DOCP is on), LG ultrawide monitor, wired Ethernet only.
- Will not run on Linux: League of Legends/Vanguard, WARDOGS (anti-cheat), Overwolf apps, Armoury Crate, Logitech G HUB (replaced by this repo).

## His repos (GitHub user Benny79)
project-codex, Firetv-toolkit, warhhammersniper, media-sorter, system-inventory, redclicker, audio-toggle (old Windows app), logi-control (this repo).
