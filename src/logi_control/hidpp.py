"""HID++ 2.0 transport and device discovery (long reports over a Logitech receiver)."""
import json, os, time
from ._hid import hid

LOGITECH = 0x046D
LONG_REPORT = 0x11
SWID = 0x0E
RECEIVER_PIDS = {0xC53A, 0xC541, 0xC539, 0xC52B, 0xC547, 0xC54D}

# Feature ids used by this project (public HID++ 2.0 documentation).
F_ROOT, F_FEATURESET, F_NAME = 0x0000, 0x0001, 0x0005
F_BATTERY_VOLTAGE, F_DPI, F_REPORT_RATE = 0x1001, 0x2201, 0x8060
# Feature ids remembered in devices.json after a full scan (per-key lighting, colour effects, onboard profiles).
PREFETCH = (F_NAME, F_BATTERY_VOLTAGE, F_DPI, F_REPORT_RATE, 0x8081, 0x8070, 0x8100)
CACHE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "devices.json")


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
        self.rid = None            # receiver product id (hex) or the device's own id when wired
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


def _load_cache():
    try:
        with open(CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save_cache(devices):
    """Remember slot + name + feature indices so the next start can skip the slow scan."""
    out = []
    for d in devices:
        for fid in PREFETCH:
            try:
                d.feature_index(fid)
            except Exception:  # noqa: BLE001
                pass
        out.append({"rid": d.rid, "wired": d.index == 0xFF, "slot": d.index, "name": d.name,
                    "features": {f"{k:04x}": v for k, v in d._features.items()}})
    try:
        tmp = CACHE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
        os.replace(tmp, CACHE_PATH)
    except OSError:
        pass


def _receiver_paths():
    seen = {}
    for d in hid.enumerate(LOGITECH, 0):
        if d["product_id"] in RECEIVER_PIDS and d.get("usage_page") == 0xFF00 and d.get("usage") == 2:
            seen.setdefault(d["product_id"], d["path"])
    return seen


def _wired_paths():
    wired = {}
    for d in hid.enumerate(LOGITECH, 0):
        if d["product_id"] in RECEIVER_PIDS:
            continue
        if (d.get("usage_page"), d.get("usage")) in ((0xFF43, 0x0602), (0xFF00, 2)):
            wired.setdefault(d["path"], d)
    return wired


def _verify(dev, entry):
    """Cheap sanity check: the cached feature index for the Name feature must still be right (firmware unchanged)."""
    want = entry.get("features", {}).get(f"{F_NAME:04x}")
    if want is None:
        return False
    r = dev.ch.request(dev.index, 0x00, 0, F_NAME.to_bytes(2, "big"), timeout_ms=800)
    return bool(r) and r[0] == want


def _fast(say):
    """Ping only the remembered slots. Returns (devices, channels) if EVERY remembered device answered, else None."""
    cache = _load_cache()
    if not cache:
        return None
    recv = _receiver_paths(); wired = _wired_paths()
    devices, channels, chans = [], [], {}
    def give_up():
        for c in channels:
            try: c.close()
            except Exception: pass  # noqa: E701
        return None
    for n, e in enumerate(cache, 1):
        say(f"Quick check {n}/{len(cache)}: {e.get('name', '?')}")
        try:
            if e.get("wired"):
                pid = int(e["rid"], 16)
                path = next((p for p, d in wired.items() if d["product_id"] == pid), None)
                if path is None:
                    return give_up()
                ch = Channel(path); channels.append(ch); ch.drain()
                index = 0xFF
            else:
                pid = int(e["rid"], 16)
                if pid not in recv:
                    return give_up()
                if pid not in chans:
                    chans[pid] = Channel(recv[pid]); channels.append(chans[pid]); chans[pid].drain()
                ch, index = chans[pid], int(e["slot"])
            if ch.request(index, 0x00, 1, timeout_ms=800) is None:
                return give_up()
            dev = Device(ch, index); dev.name = e["name"]; dev.rid = e["rid"]
            dev._features = {int(k, 16): v for k, v in e.get("features", {}).items()}
            if not _verify(dev, e):
                return give_up()
            devices.append(dev)
        except (OSError, KeyError, ValueError, HidppError):
            return give_up()
    return (devices, channels) if devices else None


def open_devices(progress=None, fast=False):
    """Open every Logitech receiver and return (devices, channels). Close channels when done.
    fast=True tries the remembered slots first (devices.json) and only falls back to the full scan if one is missing."""
    say = progress or (lambda m: None)
    if fast:
        res = _fast(say)
        if res:
            say(f"Quick start: {len(res[0])} device(s) answered, full scan skipped.")
            return res
        say("Quick start not possible (first run, or a device did not answer) - doing the full scan.")
    seen = _receiver_paths()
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
                dev = Device(ch, idx); dev.rid = f"{pid:04x}"
                dev.read_name()
                say(f"    found: {dev.name}")
                devices.append(dev)
    # Devices connected by USB cable (e.g. a keyboard that is charging) talk directly, not through a receiver.
    wired = _wired_paths()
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
        dev = Device(ch, 0xFF); dev.rid = f"{d['product_id']:04x}"
        dev.read_name()
        say(f"    found (USB cable): {dev.name}")
        devices.append(dev); channels.append(ch)
    if devices:
        say("Remembering device slots for a faster start next time...")
        _save_cache(devices)
    return devices, channels
