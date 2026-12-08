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
