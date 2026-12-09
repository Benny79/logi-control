# Before you format: Windows to CachyOS checklist

Do these in order. Do not format anything until every box is ticked.

## 1. Recovery keys (all drives are BitLocker encrypted)
- [ ] Open account.microsoft.com/devices/recoverykey and save the keys for C:, E:, F:, G:, H: somewhere off this PC (phone photo + password manager).
- Only needed if you want to read an old drive from Linux. If you wipe the drives you will not need them afterwards.

## 2. Push your code
- [ ] `cd C:\Users\bboul\Documents\project-codex` then `git add -A`, `git commit -m "save"`, `git push`
- [ ] `cd C:\Users\bboul\logi-control` then `git status` - commit and push any files in `scenes\`
- [ ] RedClicker: the copy in Downloads has no remote; the backup script copies it, then compare with Benny79/redclicker.

## 3. Run the backup to a USB drive
```
cd C:\Users\bboul\logi-control
powershell -ExecutionPolicy Bypass -File tools\migrate_backup.ps1 -Target "X:\Win-Backup" -ScanOnly
powershell -ExecutionPolicy Bypass -File tools\migrate_backup.ps1 -Target "X:\Win-Backup"
```
Replace `X:` with the USB drive letter. The first command only measures sizes; the second copies and verifies.
Then send Claude the newest `logs\migrate-*.log` (quit the launcher first so it is written).

## 4. Things the script cannot copy
- [ ] DaVinci Resolve: File > Project Manager, right-click each project > Export Project (.drp). Save to the USB.
- [ ] Browser: sign in to Chrome sync (bookmarks, passwords, extensions). Export passwords only if you do not use sync.
- [ ] Steam: games are re-downloadable; Steam Cloud keeps most saves. Check Steam > Settings > Cloud is on.
- [ ] Battle.net, Discord, WhatsApp: cloud accounts, nothing to copy.
- [ ] Signed in on OneDrive/Google Drive: make sure nothing shows "pending upload" or a sync error. Anything only in OneDrive's cloud is safe.
- [ ] Licenses/keys: DaVinci Resolve Studio dongle/key, any software keys stored in files or email.
- [ ] Printer: note the models (Canon TS6400, LBP6230).

## 5. Verify
- [ ] Open the USB on another device or a few files in each folder and confirm they open.
- [ ] Check the log says `identical` for every folder.
- [ ] Optional: copy the USB contents to cloud storage as a second copy (one copy on one USB drive is not a backup).

## 6. Then format
- [ ] Install CachyOS (inventory suggests the empty E: drive first so Windows stays bootable until you are sure).
- [ ] Restore: copy folders from the USB into your Linux home, `git clone` your repos, run logi-control `./run.sh install-udev`.
