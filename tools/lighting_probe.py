"""lighting_probe.py - read-only query of lighting features (8070/8071/8081) on all devices; writes logs\\lighting-probe.json"""
import sys, os, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.hidpp import open_devices, HidppError

LIGHT = {0x8070: "ColorLEDEffects", 0x8071: "RGBEffects", 0x8081: "PerKeyLightingV2", 0x8040: "BrightnessControl", 0x8080: "PerKeyLighting"}
# Only getter-style calls (function 0 and a few info selectors). Nothing here changes a device.
QUERIES = {
    0x8081: [(0, bytes([i])) for i in range(0, 6)],
    0x8071: [(0, bytes([0, 0, 0])), (0, bytes([0, 0, 1])), (0, bytes([0, 1, 0])), (0, bytes([1, 0, 0])), (1, bytes([0, 0, 0]))],
    0x8070: [(0, b""), (0, bytes([0])), (0, bytes([1]))],
    0x8040: [(0, b""), (1, b"")],
}

def say(m): print(m, file=sys.stderr, flush=True)

def main():
    say("[1/3] Finding devices...")
    devices, channels = open_devices(say)
    results = []
    try:
        say(f"[2/3] Querying lighting features on {len(devices)} device(s)...")
        total = sum(len(QUERIES.get(f, [])) for d in devices for f in LIGHT if d.supports(f)) or 1
        done = 0
        for d in devices:
            item = {"name": d.name, "features": {}}
            for fid, fname in LIGHT.items():
                if not d.supports(fid):
                    continue
                entry = {"name": fname, "index": d.feature_index(fid), "calls": []}
                for fn, params in QUERIES.get(fid, []):
                    done += 1
                    say(f"  [{done}/{total}] {d.name[:12]} {fname} fn{fn} params={params.hex() or '-'}")
                    try:
                        r = d.call(fid, fn, params, timeout_ms=600)
                        entry["calls"].append({"fn": fn, "params": params.hex(), "reply": r.hex()})
                    except HidppError as e:
                        entry["calls"].append({"fn": fn, "params": params.hex(), "error": str(e)})
                item["features"][f"{fid:04x}"] = entry
            results.append(item)
    finally:
        for c in channels: c.close()
    say("[3/3] Writing logs\\lighting-probe.json")
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "lighting-probe.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))
    say("Done.")

main()
