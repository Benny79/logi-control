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

def solid(dev, r, g, b):
    _rgb(r, g, b)
    for c in CLUSTERS:
        dev.call(F_RGB_EFFECTS, 1, bytes([c, 1, r, g, b, 2, 0, 0, 0, 0, 0, 0, 1]))

def off(dev):
    for c in CLUSTERS:
        dev.call(F_RGB_EFFECTS, 1, bytes([c, 0] + [0] * 9 + [1]))

def cycle(dev, speed_ms=5000, brightness=100):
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
    return get_mode(dev)
