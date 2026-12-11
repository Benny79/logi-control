# logi-control

A from-scratch controller for Logitech G devices (mouse, keyboard, headset), built to run on
Linux and Windows. Target hardware: G502 LIGHTSPEED + POWERPLAY, G915, PRO X 2 LIGHTSPEED.

## Approach

- Protocol knowledge comes from (a) public documentation and open-source projects (HID++ 2.0,
  the USB HID LampArray standard), (b) asking the devices themselves what they support, and
  (c) observing USB/HID traffic of the owner's own devices.
- No code or assets are copied from Logitech G HUB.

## Phases

1. `tools/probe.py`: read-only inventory of HID interfaces and HID++ features.
   Findings so far: the G915 speaks HID++ 4.2 (37 features incl. RGBEffects, PerKeyLightingV2,
   GKey, OnboardProfiles); the PRO X 2 uses two vendor channels with report IDs 0x06/0x07 and 0x51,
   not standard HID++ report IDs, so its protocol needs capture work.
2. Mouse and keyboard core: DPI, buttons, polling rate, battery, per-key lighting.
3. Headset: capture-based work on the PRO X 2 (EQ, sidetone, mic).
4. Synced lighting scenes and a Qt UI.

## Run the probe (Windows)

Quit Logitech G HUB first (tray icon, Quit), so it does not compete for the same HID channels.

```powershell
cd C:\Users\bboul\logi-control
.\run.ps1
```

Results are written to `probe-output\<HOST>-<timestamp>\` (git-ignored).

The probe only reads: it lists HID interfaces and report descriptors, and asks Logitech
receivers which HID++ 2.0 features each paired device reports. It sends nothing to the headset.

## Linux (CachyOS / Arch)

```bash
git clone https://github.com/Benny79/logi-control.git && cd logi-control
sudo pacman -S --needed git python base-devel libusb hidapi   # only if pip cannot build hidapi
./run.sh install-udev      # once: lets your user open Logitech devices without sudo
./run.sh update            # creates .venv and installs dependencies
./run.sh                   # same menu as logi.ps1 (gui, status, dpi, rate, light, headset, scene)
```

After installing the udev rule, unplug and replug the receivers (or the USB cable), or log out and in.
Devices are found through hidraw: wireless ones via their receiver, and a keyboard on its charging
cable directly over USB. Use `./run.sh gui` for the control window (installs PySide6 the first time).
The `capture_*` tools need Logitech G HUB and only work on Windows.

## Audio output switching (AudioToggle for Linux)

Replaces the Windows AudioToggle app. Switches the default audio output between the headset and the speakers,
and follows the headset's power state.

```
cd ~/logi-control
./run.sh audio gui         # standalone window + tray icon (close = hide to tray); does the auto-switching itself
./run.sh install-shortcuts # put logi-control and Audio Switcher in the application menu (./run.sh update does this too)
./run.sh audio install-autostart   # start the main logi-control app in the tray at every login (it has an Audio tab)
./run.sh audio status      # what it sees
./run.sh audio toggle      # switch now
./run.sh audio watch       # auto-switch when the headset powers on/off (Ctrl+C stops)
./run.sh audio install-service   # run the watcher in the background at every login (remove-service undoes it)
./run.sh audio config      # writes audio.json with the settings to edit (device names, sounds, delays)
```

Needs `pactl` (PipeWire-Pulse, default on CachyOS). Headset power detection uses the optional `headsetcontrol`
package, the same tool the Windows app used; without it, `toggle` still works but `watch` cannot see power.
Same hidraw udev rule as the rest (`./run.sh install-udev`).


After the first full scan the app remembers each device's slot and feature indices (`devices.json`), so later starts only ping those slots (about a second). If a device doesn't answer, or its firmware changed, it falls back to the full scan; **Rescan devices** always does the full scan.
While open, the window re-reads battery, DPI and polling rate from the devices every 20 s (and right after each Set), so the numbers stay correct.
The main window (`./run.sh gui`) has the tabs **Keyboard | Mouse | Headset | Scenes | Controller | Audio | Settings**. Keyboard and Mouse each hold their own lighting (and the mouse's DPI/polling); **Scenes** holds saved scenes plus the keyboard + mouse combos; **Settings** has the device list, Rescan devices and the refresh interval. It also has an **Update** button, and a tray icon (`./run.sh gui --tray` starts it hidden).
The Keyboard tab's key preview shows the last colours sent from logi-control and follows changes made by the command line or scenes. When the keyboard is handed back to its own memory or an effect is running, the colours are unknown and the preview goes dark.

The **Controller** tab lists Xbox-style game controllers (maker, USB ID, kernel driver, `/dev/input` nodes), shows a live picture of the
sticks, triggers, d-pad and buttons, and has **Run diagnostic** (runs the read-only `controller-debug.fish`, log in
`logs/controller-debug.log`) and **Open diagnostic log**. The live view is Linux-only; it reads the pad only while the tab is open.
On Arch/CachyOS, `./run.sh native-qt` swaps the pip PySide6 for the system one, so the **System** theme uses your real KDE widget style (Breeze, Kvantum, ...) and colours. It asks before running sudo.
**Settings > Appearance > Theme** switches the window between System (follows KDE), CachyOS Nord (default), Emerald, Breeze Dark, Breeze Twilight and Midnight; the choice is saved in `ui.json`. The **Window opacity** slider makes the window background see-through (0% = the most see-through, 100% = solid); text stays solid.
The tray icon is a "G" in the keyboard's majority colour, based on the last lighting set through logi-control (saved in `state.json`; the keyboard cannot be asked for its colours).
Only one window/tray app/service does the auto-switching at a time; the others just show status.
