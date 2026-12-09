#!/usr/bin/env bash
# logi-control launcher for Linux/macOS (same menu as logi.ps1). Usage:
#   ./run.sh              interactive menu
#   ./run.sh update       pull latest code + dependencies
#   ./run.sh status       any built-in command, e.g.  ./run.sh dpi --set 1600
#   ./run.sh tool probe   run tools/probe.py
#   ./run.sh install-udev one-time: let your user open Logitech devices without sudo
#   ./run.sh install-shortcuts   add logi-control + Audio Switcher to the application menu
#   ./run.sh native-qt    Arch/CachyOS: use the system PySide6 so the window follows your KDE theme (asks before sudo)
cd "$(dirname "$(readlink -f "$0")")" || exit 1
PY=".venv/bin/python"
export PYTHONPATH="$PWD/src"
LOGDIR="logs"; mkdir -p "$LOGDIR"
LOGFILE="$LOGDIR/session-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOGFILE") 2>&1
echo "Logging this session to: $LOGFILE"
ls -1t "$LOGDIR"/session-*.log 2>/dev/null | tail -n +21 | xargs -r rm -f

C_CYAN=$'\e[36m'; C_DIM=$'\e[90m'; C_GRN=$'\e[32m'; C_OFF=$'\e[0m'

tool_list() {   # prints: name|tag|description|path
  local f first desc tag
  for f in tools/*.py; do
    [ -e "$f" ] || continue
    first=$(head -n 1 "$f" | sed -E 's/^[[:space:]]*(r?"""|#)[[:space:]]*//; s/"""[[:space:]]*$//')
    desc=$(echo "$first" | sed -E 's/^[^ ]+ - //')
    tag=tool
    if [[ "$desc" =~ ^\[([a-z]+)\][[:space:]]* ]]; then tag="${BASH_REMATCH[1]}"; desc=$(echo "$desc" | sed -E 's/^\[[a-z]+\][[:space:]]*//'); fi
    echo "$(basename "$f" .py)|$tag|$desc|$f"
  done
}

update_all() {
  local n=5
  echo "${C_CYAN}[1/$n] Pulling latest code${C_OFF}"
  git pull --ff-only 2>&1 | sed 's/^/      /'
  echo "${C_CYAN}[2/$n] Checking Python environment${C_OFF}"
  if [ ! -x "$PY" ]; then echo "      creating .venv (first time only)"; python3 -m venv .venv || { echo "      python3 -m venv failed (install python and python-venv)"; return 1; }; else echo "      .venv present"; fi
  echo "${C_CYAN}[3/$n] Installing dependencies${C_OFF}"
  if "$PY" -m pip install -q --upgrade -r requirements.txt; then echo "      done"
  else echo "      pip failed. On Arch/CachyOS try: sudo pacman -S --needed base-devel libusb hidapi   then ./run.sh update"; fi
  echo "${C_CYAN}[4/$n] Listing tools${C_OFF}"
  echo "      $(tool_list | wc -l) tool(s) available"
  echo "${C_CYAN}[5/$n] Application menu entries${C_OFF}"
  PYTHONPATH="$PWD/src" "$PY" -m logi_control audio install-shortcuts 2>&1 | sed 's/^/      /'
  echo "${C_GRN}Update complete, at commit $(git rev-parse --short HEAD)${C_OFF}"
}

install_udev() {
  echo "Installing udev rule (asks for your password once)..."
  sudo rm -f /etc/udev/rules.d/99-logi-control.rules && sudo cp udev/70-logi-control.rules /etc/udev/rules.d/ && sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw \
    && echo "Done. Unplug and replug the receivers / USB cable (or log out and in), then try status."
}

run_tool() {   # path [args]
  local path="$1"; shift
  if [ "$(basename "$path" .py)" = probe ]; then "$PY" -I "$path" --out probe-output "$@"; else "$PY" "$path" "$@"; fi
}

native_qt() {   # make the venv use the distro's PySide6 (KDE-aware Qt) instead of the pip wheel's bundled Qt
  local n=4 cfg=".venv/pyvenv.cfg"
  [ -x "$PY" ] || update_all
  echo "${C_CYAN}[1/$n] System PySide6 package${C_OFF}"
  if pacman -Qi pyside6 >/dev/null 2>&1; then echo "      pyside6 already installed"
  else
    read -r -p "      Needs: sudo pacman -S --needed pyside6   Run it now? [y/N] " a
    [[ "$a" =~ ^[Yy]$ ]] || { echo "      skipped - nothing changed"; return 1; }
    sudo pacman -S --needed pyside6 || { echo "      pacman failed"; return 1; }
  fi
  echo "${C_CYAN}[2/$n] Letting the venv see system packages${C_OFF}"
  sed -i 's/^include-system-site-packages *=.*/include-system-site-packages = true/' "$cfg" && echo "      $cfg updated"
  echo "${C_CYAN}[3/$n] Removing the pip PySide6 copy from the venv (the 200 MB wheel with its own Qt)${C_OFF}"
  "$PY" -m pip uninstall -y -q PySide6 PySide6_Essentials PySide6_Addons shiboken6 2>&1 | sed 's/^/      /'
  echo "${C_CYAN}[4/$n] Checking${C_OFF}"
  QT_QPA_PLATFORM=offscreen "$PY" - <<'PYEOF'
import PySide6
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("      PySide6 from:", PySide6.__file__)
print("      Qt style:", app.style().objectName(), "(breeze = KDE's own look)")
PYEOF
  echo "      Restart the app: pkill -f logi_control; ./run.sh gui --tray"
}

if [ $# -gt 0 ]; then
  case "$1" in
    native-qt) native_qt; exit ;;
    update) update_all; exit ;;
    install-udev) install_udev; exit ;;
    install-shortcuts) "$PY" -m logi_control audio install-shortcuts; exit ;;
    tool) p=$(tool_list | awk -F'|' -v n="$2" '$1==n{print $4}'); [ -n "$p" ] && run_tool "$p" "${@:3}" || echo "No tool '$2'"; exit ;;
    *) [ -x "$PY" ] || update_all; "$PY" -m logi_control "$@"; exit ;;
  esac
fi

[ -x "$PY" ] || update_all
B_KEYS=(gui status dpi rate light headset audio scene)
B_DESC=("Open the control window" "Battery, DPI, polling rate" "Mouse DPI" "Mouse polling rate" "Lighting (keyboard or mouse)" "Headset sidetone and EQ presets" "Audio output: switch headset/speakers" "Apply a lighting scene to everything")
show_dev=0
while true; do
  declare -A KIND=() TARGET=()
  i=1
  echo; echo "${C_CYAN}=== logi-control ===${C_OFF}"
  echo " Controls"
  for k in "${!B_KEYS[@]}"; do printf "  %2d) %-18s %s\n" "$i" "${B_KEYS[$k]}" "${B_DESC[$k]}"; KIND[$i]=b; TARGET[$i]="${B_KEYS[$k]}"; i=$((i+1)); done
  others=$(tool_list | awk -F'|' '$2!="capture" && $2!="dev"')
  if [ -n "$others" ]; then
    echo " Tools"
    while IFS='|' read -r name tag desc path; do printf "  %2d) %-18s %s\n" "$i" "$name" "$desc"; KIND[$i]=t; TARGET[$i]="$path"; i=$((i+1)); done <<< "$others"
  fi
  if [ "$show_dev" = 1 ]; then
    echo " Developer (capture tools need G HUB on Windows)"
    while IFS='|' read -r name tag desc path; do [ "$tag" = tool ] && continue; printf "  %2d) %-18s %s\n" "$i" "$name" "$desc"; KIND[$i]=t; TARGET[$i]="$path"; i=$((i+1)); done <<< "$(tool_list | awk -F'|' '$2=="capture" || $2=="dev"')"
  fi
  echo "${C_DIM}  u) update   d) developer tools   i) install udev rule   q) quit${C_OFF}"
  read -r -p "Choose: " c || break
  c=$(echo "$c" | tr 'A-Z' 'a-z' | xargs)
  case "$c" in
    q) break ;;
    d) show_dev=$((1-show_dev)); continue ;;
    i) install_udev; continue ;;
    u) before=$(git rev-parse HEAD); update_all
       if [ "$(git rev-parse HEAD)" != "$before" ]; then echo "${C_GRN}New version installed, restarting the menu...${C_OFF}"; exec "$0"; fi
       continue ;;
  esac
  [ -n "${KIND[$c]:-}" ] || continue
  extra=()
  if [ "${KIND[$c]}" = b ]; then
    case "${TARGET[$c]}" in
      dpi|rate) read -r -p "Value to set (Enter = just show): " v; [ -n "$v" ] && extra=(--set "$v") ;;
      light)
        echo "  examples:  demo | release | mouse solid 255 0 0 | keyboard off |   solid 255 0 0   |   off   |   cycle 5000   |   key A 255 255 255"
        read -r -p "Lighting command (Enter = back to menu): " line; [ -z "$line" ] && continue; read -r -a extra <<< "$line" ;;
      headset)
        echo "  examples:  70 (sidetone) | sweep | eq flat | eq bass | eq fps | eq moba | eq 3 0 0 0 4   (EQ numbers = dB for 80, 240, 750, 2200, 6600 Hz)   Enter alone = back"
        while true; do
          read -r -p "Headset (Enter = back to menu): " lv; [ -z "$lv" ] && break
          if [ "$lv" = sweep ]; then "$PY" -m logi_control headset sweep
          elif [[ "$lv" =~ ^eq[[:space:]]+(.+)$ ]]; then "$PY" -m logi_control headset eq --extra "${BASH_REMATCH[1]}"
          else "$PY" -m logi_control headset sidetone "$lv"; fi
        done
        continue ;;
      audio)
        echo "  gui (window + tray) | status | toggle | watch (Ctrl+C stops) | config | install-autostart   Enter alone = back"
        read -r -p "Audio (Enter = back to menu): " line; [ -z "$line" ] && continue; extra=($line) ;;
      scene)
        "$PY" -m logi_control scene list | sed 's/^/   /'
        read -r -p "Scene name (Enter = back to menu): " nm; [ -z "$nm" ] && continue; extra=(apply "$nm") ;;
    esac
    "$PY" -m logi_control "${TARGET[$c]}" "${extra[@]}"
  else
    run_tool "${TARGET[$c]}"
  fi
done
