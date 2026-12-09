"""probe.py - [dev] Scan all Logitech devices and their features

What it does:
  1. Lists every HID interface with vendor id 0x046D (Logitech): path, interface number,
     usage page/usage, product string. Dumps report descriptors when the hidapi build supports it.
  2. For Logitech receivers (LIGHTSPEED / Unifying style), opens the long-report HID++ channel,
     pings device slots 1-6, and for each device that answers, lists its HID++ 2.0 features
     and name using the standard IRoot / IFeatureSet / DeviceNameAndType requests.
  It never writes to the headset or to any interface it does not recognise as a HID++ receiver.
"""
import argparse, json, os, platform, sys, time
from datetime import datetime

try:
    try:
        import hidraw as hid
    except ImportError:
        import hid
except ImportError:
    sys.exit("The 'hidapi' package is missing. Run: pip install hidapi")

LOGITECH = 0x046D
LONG_REPORT = 0x11      # HID++ long report id, 20 bytes
SWID = 0x0A             # software id we tag our requests with (low nibble)
RECEIVER_PIDS = {0xC53A: "POWERPLAY receiver", 0xC541: "G915 LIGHTSPEED receiver",
                 0xC539: "LIGHTSPEED receiver", 0xC52B: "Unifying receiver",
                 0xC547: "LIGHTSPEED receiver", 0xC54D: "LIGHTSPEED receiver"}

# Feature names from public HID++ 2.0 documentation (subset).
FEATURES = {
    0x0000: "IRoot", 0x0001: "IFeatureSet", 0x0003: "DeviceFirmwareVersion",
    0x0005: "DeviceNameAndType", 0x0007: "DeviceFriendlyName", 0x0020: "ConfigChange",
    0x1000: "BatteryLevelStatus", 0x1001: "BatteryVoltage", 0x1814: "ChangeHost", 0x1815: "HostsInfo",
    0x8081: "PerKeyLightingV2", 0x1004: "UnifiedBattery", 0x1B04: "ReprogControlsV4",
    0x1D4B: "WirelessDeviceStatus", 0x1E00: "HiddenFeatures", 0x2201: "AdjustableDPI",
    0x4521: "DisableKeysByUsage", 0x8010: "GKey", 0x8020: "MKeys", 0x8030: "MRKey",
    0x8040: "BrightnessControl", 0x8060: "ReportRate", 0x8061: "ExtendedAdjustableReportRate",
    0x8070: "ColorLEDEffects", 0x8071: "RGBEffects", 0x8100: "OnboardProfiles",
}


def hx(b):
    return " ".join(f"{x:02x}" for x in b)


def enumerate_logitech():
    out = []
    for d in hid.enumerate(LOGITECH, 0):
        out.append({
            "vid": f"{d['vendor_id']:04x}", "pid": f"{d['product_id']:04x}",
            "path": d["path"].decode(errors="replace") if isinstance(d["path"], bytes) else d["path"],
            "interface": d.get("interface_number"),
            "usage_page": f"{d.get('usage_page', 0):04x}", "usage": f"{d.get('usage', 0):04x}",
            "product": d.get("product_string"), "manufacturer": d.get("manufacturer_string"),
            "release": d.get("release_number"),
        })
    return out


def report_descriptor(path):
    """Return the HID report descriptor as hex, or None if this hidapi build cannot provide it."""
    dev = hid.device()
    try:
        dev.open_path(path.encode() if isinstance(path, str) else path)
        if hasattr(dev, "get_report_descriptor"):
            return bytes(dev.get_report_descriptor()).hex()
    except Exception:
        return None
    finally:
        try: dev.close()
        except Exception: pass
    return None


class Hidpp:
    """Minimal HID++ 2.0 request/response over a long-report hidraw channel."""
    def __init__(self, dev, timeout_ms=400):
        self.dev, self.timeout_ms = dev, timeout_ms
        self.raw_seen = []          # every report read, kept for diagnostics (hex strings)

    def drain(self):
        while True:
            r = self.dev.read(20, 10)
            if not r:
                return
            self.raw_seen.append(bytes(r).hex())

    def request(self, index, feat_idx, function, params=b"", timeout_ms=None):
        msg = bytearray(20)
        msg[0], msg[1], msg[2] = LONG_REPORT, index, feat_idx
        msg[3] = (function << 4) | SWID
        msg[4:4 + len(params)] = params
        self.dev.write(bytes(msg))
        deadline = time.time() + (timeout_ms or self.timeout_ms) / 1000
        while time.time() < deadline:
            r = self.dev.read(20, 50)
            if not r or len(r) < 4:
                continue
            r = bytes(r)
            self.raw_seen.append(r.hex())
            if r[1] != index:
                continue
            if r[2] == 0xFF and r[3] == feat_idx:       # HID++ 2.0 error
                return None
            if r[2] == feat_idx and r[3] == ((function << 4) | SWID):
                return r[4:]
        return None

    def feature_index(self, index, feature_id):
        r = self.request(index, 0x00, 0, feature_id.to_bytes(2, "big"))
        return r[0] if r and r[0] else None


def probe_device(h, index, budget_end=None):
    info = {"slot": index}
    ping = None
    for _ in range(2):                       # a sleeping wireless device may drop the first ping
        ping = h.request(index, 0x00, 1, timeout_ms=800)
        if ping is not None:
            break
        time.sleep(0.5)
    if ping is None:
        return None
    info["protocol"] = f"{ping[0]}.{ping[1]}"
    fs = h.feature_index(index, 0x0001)
    features = []
    if fs:
        cnt = h.request(index, fs, 0)
        count = cnt[0] if cnt else 0
        for i in range(1, min(count, 80) + 1):
            if budget_end and time.time() > budget_end + 30:
                break
            r = h.request(index, fs, 1, bytes([i]))
            if r:
                fid = int.from_bytes(r[0:2], "big")
                features.append({"index": i, "id": f"{fid:04x}", "name": FEATURES.get(fid, "unknown"),
                                 "version": r[3] if len(r) > 3 else None})
    info["features"] = features
    dn = h.feature_index(index, 0x0005)
    if dn:
        cnt = h.request(index, dn, 0)
        n = cnt[0] if cnt else 0
        name = bytearray()
        while len(name) < n:
            r = h.request(index, dn, 1, bytes([len(name)]))
            if not r:
                break
            name += r[:16]
        info["name"] = name[:n].decode(errors="replace")
    return info


def probe_receiver(entry):
    """entry: hid.enumerate dict for the long-report (usage 0x0002, page 0xFF00) collection."""
    dev = hid.device()
    dev.open_path(entry["path"].encode() if isinstance(entry["path"], str) else entry["path"])
    dev.set_nonblocking(0)
    try:
        h = Hidpp(dev)
        h.drain()
        print("    (move or click the mouse / press a key now to wake wireless devices)")
        found = []
        budget_end = time.time() + 45          # hard stop per receiver
        for idx in list(range(1, 7)) + [0xFF]:
            if time.time() > budget_end:
                print("    time budget reached, stopping this receiver")
                break
            print(f"    slot {idx}...", flush=True)
            d = probe_device(h, idx, budget_end)
            if d:
                print(f"      answered: {d.get('name', '?')}", flush=True)
                found.append(d)
        return found, h.raw_seen
    finally:
        dev.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="probe-output")
    ap.add_argument("--no-hidpp", action="store_true", help="only list interfaces")
    args = ap.parse_args()

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = os.path.join(args.out, f"{platform.node()}-{stamp}")
    os.makedirs(out, exist_ok=True)

    interfaces = enumerate_logitech()
    print(f"Found {len(interfaces)} Logitech HID interfaces", flush=True)
    for n, e in enumerate(interfaces, 1):
        print(f"  reading descriptor {n}/{len(interfaces)}", flush=True)
        e["report_descriptor_hex"] = report_descriptor(e["path"])
    result = {"host": platform.node(), "os": platform.platform(), "interfaces": interfaces, "receivers": []}

    if not args.no_hidpp:
        for pid in sorted({int(e["pid"], 16) for e in interfaces}):
            if pid not in RECEIVER_PIDS:
                continue
            long_ifaces = [e for e in interfaces if int(e["pid"], 16) == pid
                           and e["usage_page"] == "ff00" and e["usage"] == "0002"]
            rec = {"pid": f"{pid:04x}", "kind": RECEIVER_PIDS[pid], "devices": [], "error": None}
            if not long_ifaces:
                rec["error"] = "no long-report HID++ collection found"
            else:
                try:
                    rec["devices"], rec["raw_seen"] = probe_receiver(long_ifaces[0])
                except Exception as ex:
                    rec["error"] = repr(ex)
            result["receivers"].append(rec)
            print(f"  {rec['kind']} ({rec['pid']}): {len(rec['devices'])} device(s) answered"
                  + (f" [{rec['error']}]" if rec["error"] else ""))

    with open(os.path.join(out, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    lines = [f"# Logitech probe - {result['host']}", "", f"OS: {result['os']}", "", "## HID interfaces", ""]
    for e in interfaces:
        lines.append(f"- {e['vid']}:{e['pid']} iface {e['interface']} page {e['usage_page']} usage {e['usage']} - {e['product']}")
    for rec in result["receivers"]:
        lines += ["", f"## {rec['kind']} ({rec['pid']})", ""]
        if rec["error"]:
            lines.append(f"Error: {rec['error']}")
        for d in rec["devices"]:
            lines.append(f"### Slot {d['slot']}: {d.get('name', '?')} (HID++ {d['protocol']})")
            for ft in d["features"]:
                lines.append(f"- {ft['id']} {ft['name']} (idx {ft['index']}, v{ft['version']})")
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
