"""G915 (full size, US layout) key positions for the GUI, with the PerKeyLightingV2 id of each key.
Ids: keyboard usage - 3 for the main keys (A=1 ... Z=26), modifiers usage - 0x78 (0x68-0x6F), G1-G5 = 0xB4-0xB8.
The ids of the media keys (0x9B-0x9E) and the G logo (0xD2) are best guesses from G HUB's frames."""

def _u(usage): return usage - 3

def _build():
    keys = []   # (name, id, x, y, w, h)
    def add(name, kid, x, y, w=1.0, h=1.0): keys.append((name, kid, x, y, w, h))
    # function row
    add("ESC", _u(0x29), 0, 0)
    for i in range(12):
        x = 2 + i + (0.5 if i >= 4 else 0) + (0.5 if i >= 8 else 0)
        add(f"F{i+1}", _u(0x3A + i), x, 0)
    for i, n in enumerate(("PRTSC", "SCRLK", "PAUSE")): add(n, _u(0x46 + i), 15.25 + i, 0)
    for i, (n, k) in enumerate((("PREV", 0x9B), ("PLAY", 0x9C), ("NEXT", 0x9D), ("MUTE", 0x9E))): add(n, k, 18.5 + i, 0)
    add("LOGO", 0xD2, -1.7, -1.1)
    # number row
    add("`", _u(0x35), 0, 1.5)
    for i, ch in enumerate("1234567890"): add(ch, _u(0x1E + i), 1 + i, 1.5)
    add("-", _u(0x2D), 11, 1.5); add("=", _u(0x2E), 12, 1.5); add("BKSP", _u(0x2A), 13, 1.5, 2)
    # QWERTY rows
    add("TAB", _u(0x2B), 0, 2.5, 1.5)
    for i, ch in enumerate("QWERTYUIOP"): add(ch, ord(ch) - 64, 1.5 + i, 2.5)
    add("[", _u(0x2F), 11.5, 2.5); add("]", _u(0x30), 12.5, 2.5); add("\\", _u(0x31), 13.5, 2.5, 1.5)
    add("CAPS", _u(0x39), 0, 3.5, 1.75)
    for i, ch in enumerate("ASDFGHJKL"): add(ch, ord(ch) - 64, 1.75 + i, 3.5)
    add(";", _u(0x33), 10.75, 3.5); add("'", _u(0x34), 11.75, 3.5); add("ENTER", _u(0x28), 12.75, 3.5, 2.25)
    add("LSHIFT", 0x69, 0, 4.5, 2.25)
    for i, ch in enumerate("ZXCVBNM"): add(ch, ord(ch) - 64, 2.25 + i, 4.5)
    add(",", _u(0x36), 9.25, 4.5); add(".", _u(0x37), 10.25, 4.5); add("/", _u(0x38), 11.25, 4.5); add("RSHIFT", 0x6D, 12.25, 4.5, 2.75)
    add("LCTRL", 0x68, 0, 5.5, 1.25); add("LWIN", 0x6B, 1.25, 5.5, 1.25); add("LALT", 0x6A, 2.5, 5.5, 1.25)
    add("SPACE", _u(0x2C), 3.75, 5.5, 6.25)
    add("RALT", 0x6E, 10, 5.5, 1.25); add("RWIN", 0x6F, 11.25, 5.5, 1.25); add("MENU", 0x62, 12.5, 5.5, 1.25); add("RCTRL", 0x6C, 13.75, 5.5, 1.25)
    # navigation + arrows
    for i, n in enumerate(("INS", "HOME", "PGUP")): add(n, _u(0x49 + i), 15.25 + i, 1.5)
    for i, n in enumerate(("DEL", "END", "PGDN")): add(n, _u(0x4C + i), 15.25 + i, 2.5)
    add("UP", _u(0x52), 16.25, 4.5); add("LEFT", _u(0x50), 15.25, 5.5); add("DOWN", _u(0x51), 16.25, 5.5); add("RIGHT", _u(0x4F), 17.25, 5.5)
    # numpad
    for i, n in enumerate(("NUM", "KP/", "KP*", "KP-")): add(n, _u(0x53 + i), 18.5 + i, 1.5)
    for i, d in enumerate((7, 8, 9)): add(f"KP{d}", _u(0x5F + i), 18.5 + i, 2.5)
    add("KP+", _u(0x57), 21.5, 2.5, 1, 2)
    for i, d in enumerate((4, 5, 6)): add(f"KP{d}", _u(0x5C + i), 18.5 + i, 3.5)
    for i, d in enumerate((1, 2, 3)): add(f"KP{d}", _u(0x59 + i), 18.5 + i, 4.5)
    add("KP ENT", _u(0x58), 21.5, 4.5, 1, 2)
    add("KP0", _u(0x62), 18.5, 5.5, 2); add("KP.", _u(0x63), 20.5, 5.5)
    # G keys
    for i in range(5): add(f"G{i+1}", 0xB4 + i, -1.7, 1.5 + i)
    return keys

KEYS = _build()
ID_OF = {k[0]: k[1] for k in KEYS}
NAME_OF = {k[1]: k[0] for k in KEYS}
