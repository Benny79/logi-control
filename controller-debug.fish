#!/usr/bin/env fish
# Read-only Xbox controller diagnostic. Run with controller plugged in.
cd ~
set -g log ~/logi-control/logs/controller-debug.log
mkdir -p ~/logi-control/logs
set -g total 5
set -g n 0

function step
    set -g n (math $n + 1)
    set -l filled (math $n \* 10 / $total)
    # "$(...)" always yields one string, even when string repeat -n 0 prints nothing
    set -l bar "$(string repeat -n $filled '#')$(string repeat -n (math 10 - $filled) '-')"
    printf '\n[%s] step %d/%d: %s\n' $bar $n $total $argv[1]
    printf '\n===== step %d/%d: %s (%s) =====\n' $n $total $argv[1] (date '+%F %T') >> $log
end

echo "Controller debug started "(date) | tee $log

# USB vendor IDs: 045e Microsoft, 20d6 PowerA, 24c6 PowerA/BDA, 0e6f PDP, 0f0d Hori
set -g pad_ids "045e|20d6|24c6|0e6f|0f0d"

step "USB devices (lsusb: Microsoft and licensed Xbox pads)"
set -l usb (lsusb | grep -i -E "xbox|microsoft|$pad_ids")
if test (count $usb) -gt 0
    printf '%s\n' $usb | tee -a $log
else
    echo "NO Xbox-type device in lsusb (checked IDs $pad_ids)" | tee -a $log
end

step "Kernel log (xpad, xbox, pad vendor IDs, over-current, descriptor, enumeration)"
journalctl -k --no-pager 2>&1 | grep -i -E "xpad|xbox|$pad_ids|over-current|device descriptor|enumerat|unable to enumerate|usb .*error" | tail -40 | tee -a $log

step "Kernel modules and joystick nodes"
lsmod | grep -i -E "xpad|xone|xpadneo|joydev" | tee -a $log
# command ls: skip any ls alias (e.g. eza with colors/icons) so the log stays plain text
command ls /dev/input | grep js | tee -a $log
echo "(end of module / js list)" | tee -a $log

step "Installed driver packages (pacman)"
pacman -Qs xone 2>&1 | tee -a $log
pacman -Qs xpad 2>&1 | tee -a $log
pacman -Qs xpadneo 2>&1 | tee -a $log

step "Input devices, permissions, Steam"
grep -i -B1 -A8 -E "xbox|microsoft|x-box|Vendor=($pad_ids)" /proc/bus/input/devices 2>&1 | tee -a $log
command ls -l /dev/input/ 2>&1 | tee -a $log
echo "groups: "(id -nG) | tee -a $log
pgrep -a steam | head -3 | tee -a $log
for t in evtest jstest
    command -q $t; and echo "$t: installed" | tee -a $log; or echo "$t: not installed" | tee -a $log
end

echo
echo "[##########] done. Log: $log"
