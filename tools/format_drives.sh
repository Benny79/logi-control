#!/usr/bin/env bash
# Wipe the old Windows drives, create one GPT partition each, format btrfs, add to fstab, mount.
# Safety: each drive is matched by MODEL and SIZE; script aborts if they differ or if anything on it is mounted.
# Usage: sudo tools/format_drives.sh   (log: logs/format-drives-<timestamp>.log)
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
OWNER="${SUDO_USER:-ben}"
LOG="logs/format-drives-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

# device|expected model (substring)|expected size in bytes (approx, GB)|label
DRIVES=(
  "nvme1n1|Samsung SSD 990 EVO Plus 2TB|2000|Games-NVME"
  "sda|SanDisk SSD PLUS 1000GB|1000|E"
  "sdb|PNY CS900 120GB SSD|120|F"
)
OPTS="compress=zstd:1,noatime,nofail"
TOTAL=$(( ${#DRIVES[@]} * 6 )); STEP=0
step() { STEP=$((STEP+1)); printf '\n[%d/%d] (%d%%) %s\n' "$STEP" "$TOTAL" $((STEP*100/TOTAL)) "$*"; }

# Pass 1: verify everything before touching anything
for d in "${DRIVES[@]}"; do
  IFS='|' read -r dev model gb label <<<"$d"
  m=$(lsblk -dno MODEL "/dev/$dev" | sed 's/ *$//')
  s=$(lsblk -dbno SIZE "/dev/$dev"); sgb=$((s/1000/1000/1000))
  [[ "$m" == *"$model"* ]] || { echo "ABORT: /dev/$dev model is '$m', expected '$model'"; exit 1; }
  (( sgb > gb*95/100 && sgb < gb*105/100 )) || { echo "ABORT: /dev/$dev is ${sgb}GB, expected ~${gb}GB"; exit 1; }
  if lsblk -no MOUNTPOINTS "/dev/$dev" | grep -q .; then echo "ABORT: /dev/$dev has mounted partitions"; exit 1; fi
  echo "OK: /dev/$dev = $m, ${sgb}GB -> label $label"
done

for d in "${DRIVES[@]}"; do
  IFS='|' read -r dev model gb label <<<"$d"
  part="/dev/$dev"; [[ "$dev" == nvme* ]] && part="${part}p1" || part="${part}1"
  step "$dev: wipe old signatures"
  for p in $(lsblk -lno PATH "/dev/$dev" | tail -n +2); do wipefs -a "$p" >/dev/null; done
  wipefs -a "/dev/$dev" >/dev/null
  step "$dev: create fresh GPT + one partition '$label'"
  parted -s "/dev/$dev" mklabel gpt mkpart "$label" btrfs 1MiB 100%
  step "$dev: reread partition table"
  partprobe "/dev/$dev"; udevadm settle; sleep 1
  step "$dev: mkfs.btrfs -L $label"
  mkfs.btrfs -f -L "$label" "$part" >/dev/null
  uuid=$(blkid -s UUID -o value "$part")
  step "$dev: add to /etc/fstab (UUID=$uuid -> /mnt/$label)"
  cp -n /etc/fstab /etc/fstab.bak-before-format
  mkdir -p "/mnt/$label"
  grep -q "$uuid" /etc/fstab || echo "UUID=$uuid  /mnt/$label  btrfs  $OPTS  0 0" >> /etc/fstab
  step "$dev: mount and give $OWNER ownership"
  systemctl daemon-reload
  mount "/mnt/$label"
  chown "$OWNER:$OWNER" "/mnt/$label"
done
echo; echo "Done."; lsblk -o NAME,MODEL,SIZE,FSTYPE,LABEL,MOUNTPOINT
