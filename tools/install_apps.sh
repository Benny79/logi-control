#!/usr/bin/env bash
# Install the apps from docs/migration-inventory.md. Repo packages via pacman, the rest via paru/yay (AUR).
# Usage: tools/install_apps.sh        (asks for sudo itself; log: logs/install-apps-<timestamp>.log)
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
LOG="logs/install-apps-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

PKGS=(steam lutris obs-studio mangohud okular piper solaar rclone gwenview kolourpaint spectacle
      cups cups-pdf sane sane-airscan ipp-usb system-config-printer btop openrgb)
AUR=(vesktop bambu-studio-bin onedrive-abraunegg)   # DaVinci Resolve is a manual install (Blackmagic installer)

AURH=$(command -v paru || command -v yay || true)
TOTAL=$(( ${#PKGS[@]} + ${#AUR[@]} + 1 )); N=0
bar() { N=$((N+1)); local pct=$((N*100/TOTAL)) f=$((N*30/TOTAL))
        printf '\n[%-30s] %3d%%  (%d/%d) %s\n' "$(printf '#%.0s' $(seq 1 $f))" "$pct" "$N" "$TOTAL" "$1"; }

bar "Refreshing package databases"
sudo pacman -Sy --noconfirm >/dev/null || echo "WARN: db refresh failed"

FAILED=()
for p in "${PKGS[@]}"; do
  bar "pacman: $p"
  if pacman -Qi "$p" >/dev/null 2>&1; then echo "already installed"; continue; fi
  sudo pacman -S --needed --noconfirm "$p" || FAILED+=("$p")
done
for p in "${AUR[@]}"; do
  bar "AUR: $p"
  if pacman -Qi "$p" >/dev/null 2>&1; then echo "already installed"; continue; fi
  if [ -z "$AURH" ]; then echo "no paru/yay found"; FAILED+=("$p"); continue; fi
  "$AURH" -S --needed --noconfirm "$p" || FAILED+=("$p")
done

echo; echo "Done. Failed: ${FAILED[*]:-none}"
echo "Next: sudo systemctl enable --now cups.service ipp-usb.service ; DaVinci Resolve: manual install from Blackmagic."
