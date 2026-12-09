# CachyOS migration checklist

Updated Dec 2026. Replaces the old "before you format" Windows checklist (see git history). Inventory: `docs/migration-inventory.md`.

## Where things went
| Drive | Model | Now |
|---|---|---|
| `nvme0n1` | Samsung 970 EVO 1 TB | CachyOS (`/boot` vfat, btrfs root, Limine) |
| `nvme1n1` | Samsung 990 EVO Plus 2 TB | old Windows C: + Steam library, to be wiped -> btrfs `Games-NVME` at `/mnt/Games-NVME` |
| `sda` | SanDisk SSD PLUS 1 TB | old E:, to be wiped -> btrfs `E` at `/mnt/E` |
| `sdb` | PNY CS900 120 GB | old F:, to be wiped -> btrfs `F` at `/mnt/F` |

Wiping the 990 EVO removes Windows: League of Legends/Vanguard and WARDOGS will not be playable. No Windows backup (`Win-Backup`) was ever made.

## Steps
- [x] CachyOS installed, NVIDIA driver, `gh`, repos cloned, logi-control working
- [ ] Wipe and format old drives: `sudo tools/format_drives.sh` (log in `logs/format-drives-*.log`)
- [ ] Remove the stale BIOS entry: `sudo efibootmgr -b 0000 -B` (Windows Boot Manager) after the wipe
- [ ] Install apps: `tools/install_apps.sh` (log in `logs/install-apps-*.log`); then `sudo systemctl enable --now cups.service ipp-usb.service`
- [ ] DaVinci Resolve: manual install from Blackmagic (free edition lacks AAC/H.264 decode; transcode clips with ffmpeg)
- [ ] Cloud restore: `rclone config` for OneDrive (48 GB) and Google Drive, or the `onedrive` client
- [ ] Steam: add `/mnt/Games-NVME/SteamLibrary` as a library; enable Proton (Steam > Settings > Compatibility)
- [ ] Battle.net via Lutris
- [ ] BIOS: enable XMP/DOCP (RAM ran at 2133 MHz)
- [ ] Printers: Canon TS6400 via driverless IPP; LBP6230 needs the CAPT driver (AUR)
- [ ] Mouse/keyboard extras if wanted: Piper, Solaar, OpenRGB
