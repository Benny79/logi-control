"""HID++ 2.0 transport and device discovery (long reports over a Logitech receiver)."""
import time
from ._hid import hid

LOGITECH = 0x046D
LONG_REPORT = 0x11
SWID = 0x0E
RECEIVER_PIDS = {0xC53A, 0xC541, 0xC539, 0xC52B, 0xC547, 0xC54D}

# Feature ids used by this project (public HID++ 2.0 documentation).
F_ROOT, F_FEATURESET, F_NAME = 0x0000, 0x0001, 0x0005
F_BATTERY_VOLTAGE, F_DPI, F_REPORT_RATE = 0x1001, 0x2201, 0x8060


class HidppError(RuntimeError):
    pass


class Channel:
    """One open long-report HID++ collection of a receiver."""

    def __init__(self, path):
        self.dev = hid.device()
        self.dev.open_path(path if isinstance(path, bytes) else path.encode())
        self.dev.set_nonblocking(0)

    def close(self):
        self.dev.close()

    def drain(self):
        while self.dev.read(20, 10):
            pass

    def request(self, index, feat_idx, function, params=b"", timeout_ms=800):
        msg = bytearray(20)
        msg[0], msg[1], msg[2] = LONG_REPORT, index, feat_idx
        msg[3] = (function << 4) | SWID
        msg[4:4 + len(params)] = params
        self.dev.write(bytes(msg))
        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            r = self.dev.read(20, 50)
            if not r or len(r) < 4:
                continue
            r = bytes(r)
            if r[1] != index:
                continue
            if r[2] == 0xFF and r[3] == feat_idx:
                raise HidppError(f"device reported error {r[5]:#04x} for feature index {feat_idx} fn {function}")
            if r[2] == feat_idx and r[3] == ((function << 4) | SWID):
                return r[4:]
        return None


class Device:
    def __init__(self, channel, index):
        self.ch, self.index = channel, index
        self.name = "?"
        self._features = {}

    def call(self, feature_id, function, params=b"", timeout_ms=800):
        idx = self.feature_index(feature_id)
        if idx is None:
            raise HidppError(f"{self.name} does not support feature {feature_id:#06x}")
        r = self.ch.request(self.index, idx, function, params, timeout_ms)
        if r is None:
            raise HidppError(f"no reply from {self.name} (feature {feature_id:#06x} fn {function})")
        return r

    def feature_index(self, feature_id):
        if feature_id not in self._features:
            r = self.ch.request(self.index, 0x00, 0, feature_id.to_bytes(2, "big"))
            self._features[feature_id] = r[0] if r and r[0] else None
        return self._features[feature_id]

    def supports(self, feature_id):
        return self.feature_index(feature_id) is not None

    def read_name(self):
        if not self.supports(F_NAME):
            return
        n = self.call(F_NAME, 0)[0]
        name = bytearray()
        while len(name) < n:
            chunk = self.call(F_NAME, 1, bytes([len(name)]))[:16]
            if not chunk.strip(b"\x00"):
                break
            name += chunk
        self.name = name[:n].decode(errors="replace")


def open_devices(progress=None):
    """Open every Logitech receiver and return (devices, channels). Close channels when done."""
    say = progress or (lambda m: None)
    seen = {}
    for d in hid.enumerate(LOGITECH, 0):
        if d["product_id"] in RECEIVER_PIDS and d.get("usage_page") == 0xFF00 and d.get("usage") == 2:
            seen.setdefault(d["product_id"], d["path"])
    devices, channels = [], []
    for pid, path in seen.items():
        try:
            ch = Channel(path)
        except OSError:
            continue
        channels.append(ch)
        ch.drain()
        say(f"Scanning receiver {pid:04x}...")
        for idx in range(1, 7):
            say(f"  slot {idx}/6")
            for _ in range(2):
                ping = ch.request(idx, 0x00, 1, timeout_ms=800)
                if ping is not None:
                    break
                time.sleep(0.3)
            if ping is not None:
                dev = Device(ch, idx)
                dev.read_name()
                say(f"    found: {dev.name}")
                devices.append(dev)
    # Devices connected by USB cable (e.g. a keyboard that is charging) talk directly, not through a receiver.
    wired = {}
    for d in hid.enumerate(LOGITECH, 0):
        if d["product_id"] in RECEIVER_PIDS:
            continue
        if (d.get("usage_page"), d.get("usage")) in ((0xFF43, 0x0602), (0xFF00, 2)):
            wired.setdefault(d["path"], d)
    for path, d in wired.items():
        try:
            ch = Channel(path)
        except OSError:
            continue
        ch.drain()
        say(f"Checking USB device {d['product_id']:04x} ({d.get('product_string') or '?'})...")
        ping = None
        for _ in range(2):
            ping = ch.request(0xFF, 0x00, 1, timeout_ms=800)
            if ping is not None:
                break
        if ping is None:
            ch.close(); continue
        dev = Device(ch, 0xFF)
        dev.read_name()
        say(f"    found (USB cable): {dev.name}")
        devices.append(dev); channels.append(ch)
    return devices, channels
