"""G915 lighting, reproduced from bytes observed on the wire from G HUB (own device, own capture).

RGBEffects 0x8071  fn1 : [cluster, effect, r, g, b, 2, 0,0,0,0,0,0, 1]   effect 0=off 1=fixed
                         cycle: [cluster, 2, 0,0,0,0,0, speed_hi, speed_lo, brightness, 0,0, 1]
PerKeyLightingV2 0x8081: fn5 = up to 3 range entries [first_key, last_key, r, g, b]
                         fn6 = [r, g, b, key, key, ...]  (one color, many keys)
                         fn7 = commit the frame
Key id for letters = HID usage - 3 (A=1 ... Z=26), digits 27-36.
"""

F_RGB_EFFECTS, F_PER_KEY = 0x8071, 0x8081
CLUSTERS = (0, 1)

def _rgb(r, g, b):
    for v in (r, g, b):
        if not 0 <= v <= 255:
            raise ValueError("colors must be 0-255")

def key_id(name):
    n = name.strip().upper()
    if len(n) == 1 and "A" <= n <= "Z":
        return ord(n) - ord("A") + 1
    if n.isdigit() and len(n) == 1:
        return 27 + (int(n) - 1) % 10
    if n.isdigit() and 1 <= int(n) <= 0xFF:
        return int(n)
    raise ValueError(f"unknown key {name!r} (use A-Z, 0-9, or a raw id number)")

def _forget():
    try:
        from . import state
        state.keyboard_forget()
    except Exception:  # noqa: BLE001
        pass

def _remember(**kw):
    try:
        from . import state
        state.keyboard_set(**kw)
    except Exception:  # noqa: BLE001
        pass

def solid_effect(dev, r, g, b):
    _rgb(r, g, b)
    for c in CLUSTERS:
        dev.call(F_RGB_EFFECTS, 1, bytes([c, 1, r, g, b, 2, 0, 0, 0, 0, 0, 0, 1]))

def off_effect(dev):
    for c in CLUSTERS:
        dev.call(F_RGB_EFFECTS, 1, bytes([c, 0] + [0] * 9 + [1]))

def cycle_effect(dev, speed_ms=5000, brightness=100):
    _forget()
    if not 1 <= brightness <= 100:
        raise ValueError("brightness is 1-100")
    p = speed_ms.to_bytes(2, "big")
    dev.call(F_RGB_EFFECTS, 1, bytes([0, 2, 0, 0, 0, 0, 0, p[0], p[1], brightness, 0, 0, 1]))
    dev.call(F_RGB_EFFECTS, 1, bytes([1, 3, 0, 0, 0, 0, 0, p[0], p[1], brightness, 0, 0, 1]))

def set_keys(dev, colors):
    """colors: {key_id: (r,g,b)}. Sent as range entries, then committed."""
    entries = []
    for k, (r, g, b) in colors.items():
        _rgb(r, g, b)
        entries.append(bytes([k, k, r, g, b]))
    for i in range(0, len(entries), 3):
        dev.call(F_PER_KEY, 5, b"".join(entries[i:i + 3]))
    dev.call(F_PER_KEY, 7, b"")
    _remember(keys=colors, merge=True)


F_ONBOARD = 0x8100   # OnboardProfiles: fn1 setOnboardMode(1=onboard memory, 2=host/software), fn2 getOnboardMode

def get_mode(dev):
    return dev.call(F_ONBOARD, 2)[0]

def host_mode(dev):
    """Switch to host (software) control, as G HUB does. Returns (previous, current)."""
    prev = get_mode(dev)
    if prev != 2:
        dev.call(F_ONBOARD, 1, bytes([2]))
    return prev, get_mode(dev)

def release(dev):
    """Hand control back to the keyboard's built-in memory."""
    dev.call(F_ONBOARD, 1, bytes([1]))
    _forget()
    return get_mode(dev)


# ---- Whole-keyboard frames over PerKeyLightingV2 (the method that works on the G915) ----
# Layout taken from G HUB's own solid-color frame: three key ranges plus one list of extra keys.
ALL_RANGES = ((0x01, 0x2E), (0x30, 0x60), (0x68, 0x6F))
ALL_LIST = (0x62, 0x99, 0x9B, 0x9C, 0x9D, 0x9E, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xD2)

def fill(dev, r, g, b, commit=True):
    _rgb(r, g, b)
    dev.call(F_PER_KEY, 5, b"".join(bytes([a, z, r, g, b]) for a, z in ALL_RANGES))
    dev.call(F_PER_KEY, 6, bytes([r, g, b]) + bytes(ALL_LIST))
    if commit:
        dev.call(F_PER_KEY, 7, b"")
        _remember(base=(r, g, b), keys={})

def set_frame(dev, colors, base=(0, 0, 0)):
    """Whole keyboard in one frame: every key gets `base`, then colors {key_id: (r,g,b)} on top (same colour grouped)."""
    fill(dev, *base, commit=False)
    groups = {}
    for k, rgb in colors.items():
        _rgb(*rgb)
        if tuple(rgb) != tuple(base):
            groups.setdefault(tuple(rgb), []).append(int(k))
    for rgb, ids in groups.items():
        for i in range(0, len(ids), 12):
            dev.call(F_PER_KEY, 6, bytes(rgb) + bytes(ids[i:i + 12]))
    dev.call(F_PER_KEY, 7, b"")
    _remember(base=base, keys=colors)

def solid(dev, r, g, b):
    fill(dev, r, g, b)

def off(dev):
    fill(dev, 0, 0, 0)

def hsv(h, s=1.0, v=1.0):
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)

def cycle(dev, speed_ms=5000, seconds=10, progress=None):
    """Software color cycle: whole keyboard hue rotates once per speed_ms for the given seconds."""
    import time
    _forget()
    t0 = time.time()
    while True:
        el = time.time() - t0
        if el >= seconds:
            break
        fill(dev, *hsv(el * 1000 / speed_ms))
        if progress: progress(el / seconds)
        time.sleep(0.05)
    fill(dev, 0, 0, 0)


# ---- G502 (ColorLEDEffects 0x8070), from G HUB capture: fn3 = [zone, effect, r, g, b, 2] ----
F_COLOR_LED = 0x8070

def mouse_zone(dev, zone, r, g, b):
    _rgb(r, g, b)
    dev.call(F_COLOR_LED, 3, bytes([zone, 1, r, g, b, 2]))

def mouse_zone_off(dev, zone):
    dev.call(F_COLOR_LED, 3, bytes([zone, 0, 0, 0, 0, 2]))

def mouse_solid(dev, r, g, b, zones=(0, 1)):
    """Returns the zones that accepted the command (zone 0 = front LEDs; zone 1 is probably the logo)."""
    ok = []
    for z in zones:
        try:
            mouse_zone(dev, z, r, g, b); ok.append(z)
        except Exception:
            pass
    if not ok:
        raise RuntimeError("mouse refused lighting on every zone")
    return ok

def mouse_off(dev, zones=(0, 1)):
    ok = []
    for z in zones:
        try:
            mouse_zone_off(dev, z); ok.append(z)
        except Exception:
            pass
    return ok
