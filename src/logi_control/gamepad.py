"""Game controllers (Xbox-style pads): find them and read live input. No Qt here, so the CLI and GUI can share it.

Linux reads /proc/bus/input/devices and /dev/input/eventN directly (no extra packages).
Other systems return no pads: supported() says so and the GUI shows a note.
"""
import os, struct, subprocess, sys

# USB vendor IDs of Microsoft and the main licensed Xbox pad makers
VENDORS = {"045e": "Microsoft", "20d6": "PowerA", "24c6": "PowerA/BDA", "0e6f": "PDP", "0f0d": "Hori",
           "0738": "Mad Catz", "1532": "Razer", "2dc8": "8BitDo", "054c": "Sony", "057e": "Nintendo", "28de": "Valve"}

# evdev codes -> labels (Xbox layout, as the xpad driver reports them)
BUTTONS = {0x130: "A", 0x131: "B", 0x133: "X", 0x134: "Y", 0x136: "LB", 0x137: "RB",
           0x13a: "View", 0x13b: "Menu", 0x13c: "Xbox", 0x13d: "LS", 0x13e: "RS", 167: "Share"}
ABS_NAMES = {0: "LX", 1: "LY", 2: "LT", 3: "RX", 4: "RY", 5: "RT", 16: "HatX", 17: "HatY"}
EV_KEY, EV_ABS = 1, 3
_EVENT = struct.Struct("llHHi")           # struct input_event: timeval (2 longs), type, code, value
_ABSINFO = struct.Struct("6i")            # struct input_absinfo: value, min, max, fuzz, flat, resolution

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIAG_SCRIPT = os.path.join(REPO, "controller-debug.fish")
DIAG_LOG = os.path.join(REPO, "logs", "controller-debug.log")


def supported():
    return sys.platform.startswith("linux")


def _driver(sysfs):
    """Kernel driver bound to the USB interface behind an input device (e.g. xpad), or '' if unknown."""
    try:
        return os.path.basename(os.readlink(os.path.join("/sys" + sysfs, "device", "driver")))
    except OSError:
        return ""


def _usb_name(sysfs):
    """'Manufacturer Product' from the USB device (the input name is often just 'Generic X-Box pad')."""
    base = os.path.join("/sys" + sysfs, "device", "..")
    parts = []
    for f in ("manufacturer", "product"):
        try:
            with open(os.path.join(base, f), encoding="utf-8", errors="replace") as fh:
                parts.append(fh.read().strip())
        except OSError:
            pass
    return " ".join(p for p in parts if p)


def find_pads():
    """Every joystick-type input device: dicts with name, usb_id, maker, driver, event/js paths and readable flag."""
    if not supported():
        return []
    try:
        with open("/proc/bus/input/devices", encoding="utf-8", errors="replace") as f:
            blocks = f.read().strip().split("\n\n")
    except OSError:
        return []
    pads = []
    for b in blocks:
        info = {}
        for line in b.splitlines():
            if line[:2] == "I:":
                for kv in line[3:].split():
                    k, _, v = kv.partition("="); info[k] = v.lower()
            elif line[:2] == "N:":
                info["name"] = line.split("=", 1)[1].strip().strip('"')
            elif line[:2] == "S:":
                info["sysfs"] = line.split("=", 1)[1].strip()
            elif line[:2] == "H:":
                info["handlers"] = line.split("=", 1)[1].split()
        hs = info.get("handlers", [])
        js = next((h for h in hs if h.startswith("js")), None)
        ev = next((h for h in hs if h.startswith("event")), None)
        if not (js and ev):
            continue
        vid, pid = info.get("Vendor", "0000"), info.get("Product", "0000")
        event = "/dev/input/" + ev
        sysfs = info.get("sysfs", "")
        pads.append({"name": _usb_name(sysfs) or info.get("name", "?"), "usb_id": f"{vid}:{pid}", "maker": VENDORS.get(vid, "unknown maker"),
                     "driver": _driver(sysfs), "event": event, "js": "/dev/input/" + js,
                     "readable": os.access(event, os.R_OK)})
    return pads


def hints(pads):
    """Plain-language next steps for what find_pads() returned."""
    if not supported():
        return ["Live controller view is Linux-only for now. On Windows open 'Set up USB game controllers' (joy.cpl)."]
    if not pads:
        return ["No controller found. Plug it into a rear motherboard USB port (no hub), then wait a few seconds.",
                "Still nothing? Click 'Run diagnostic' and check the log."]
    out = []
    for p in pads:
        if not p["readable"]:
            out.append(f"{p['name']}: no read access to {p['event']}. Install steam-devices (udev rules), then replug the pad.")
    return out


class Reader:
    """Non-blocking reader for one pad's event node. Call read() when fileno() is readable; it returns True if state changed."""

    def __init__(self, event_path):
        self.fd = os.open(event_path, os.O_RDONLY | os.O_NONBLOCK)
        self.buttons = {name: False for name in BUTTONS.values()}
        self.axes = {name: 0 for name in ABS_NAMES.values()}
        self.ranges = {}
        for code, name in ABS_NAMES.items():
            self.ranges[name] = self._absinfo(code) or ((-1, 1) if name.startswith("Hat") else
                                                        (0, 1023) if name in ("LT", "RT") else (-32768, 32767))

    def _absinfo(self, code):
        try:
            import fcntl
            req = (2 << 30) | (_ABSINFO.size << 16) | (ord("E") << 8) | (0x40 + code)    # EVIOCGABS(code)
            val, lo, hi, *_ = _ABSINFO.unpack(fcntl.ioctl(self.fd, req, bytes(_ABSINFO.size)))
            self.axes[ABS_NAMES[code]] = val
            return (lo, hi) if hi > lo else None
        except (OSError, ImportError):
            return None

    def fileno(self):
        return self.fd

    def read(self):
        changed = False
        while True:
            try:
                data = os.read(self.fd, _EVENT.size * 64)
            except BlockingIOError:
                break
            if not data:
                break
            for i in range(0, len(data) - _EVENT.size + 1, _EVENT.size):
                _s, _us, typ, code, value = _EVENT.unpack_from(data, i)
                if typ == EV_KEY and code in BUTTONS:
                    self.buttons[BUTTONS[code]] = bool(value); changed = True
                elif typ == EV_ABS and code in ABS_NAMES:
                    self.axes[ABS_NAMES[code]] = value; changed = True
        return changed

    def norm(self, name):
        """Axis value scaled to -1..1 (sticks, d-pad) or 0..1 (triggers)."""
        lo, hi = self.ranges[name]; v = self.axes[name]
        if name in ("LT", "RT"):
            return max(0.0, min(1.0, (v - lo) / (hi - lo)))
        return max(-1.0, min(1.0, (2 * (v - lo) / (hi - lo)) - 1))

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


def run_diagnostic(say=print):
    """Run controller-debug.fish (read-only), passing each output line to say(). Returns the log path."""
    if not supported():
        raise RuntimeError("The controller diagnostic is Linux-only")
    if not os.path.exists(DIAG_SCRIPT):
        raise RuntimeError("controller-debug.fish is missing from the repo")
    import shutil
    if not shutil.which("fish"):
        raise RuntimeError("fish shell not found (the diagnostic script is written for fish)")
    p = subprocess.Popen(["fish", DIAG_SCRIPT], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=REPO)
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith("[") or line.startswith("NO "):     # progress lines and warnings; the full detail goes to the log
            say("  " + line)
    if p.wait() != 0:
        raise RuntimeError(f"diagnostic exited with code {p.returncode}")
    return DIAG_LOG
