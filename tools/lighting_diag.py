"""lighting_diag.py - tries variants of the G915 solid-color command to find which one the keyboard accepts"""
import sys, os, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.hidpp import open_devices, HidppError
from logi_control import lighting as lt

def say(m): print(m, flush=True)

def main():
    say("[1/3] Finding the keyboard...")
    devices, channels = open_devices(lambda m: None)
    kb = [d for d in devices if "G915" in d.name]
    if not kb:
        sys.exit("G915 not found. Press a key to wake it and try again.")
    d = kb[0]
    try:
        say("[2/3] Switching to software mode...")
        try: say(f"      mode (was, now): {lt.host_mode(d)}")
        except HidppError as e: say(f"      mode switch failed: {e}")
        R = (255, 0, 0)
        tests = []
        for cluster in (0, 1):
            for persist in (0, 1, 2, 3):
                for tail in (0, 1):
                    tests.append((f"cluster={cluster} persist={persist} tail={tail}",
                                  bytes([cluster, 1, *R, persist, 0, 0, 0, 0, 0, 0, tail])))
        tests.append(("short params (cluster,effect,rgb only)", bytes([0, 1, *R])))
        tests.append(("effect 0 (off) cluster 0", bytes([0, 0] + [0] * 9 + [1])))
        results = []
        say(f"[3/3] Trying {len(tests)} variants (watch the keyboard; red means one worked)...")
        for i, (label, params) in enumerate(tests, 1):
            bar = "#" * int(i / len(tests) * 20)
            try:
                r = d.call(lt.F_RGB_EFFECTS, 1, params, timeout_ms=800)
                status = "OK " + r.hex()
            except HidppError as e:
                status = "ERR " + str(e)
            say(f"  [{i}/{len(tests)}] [{bar:<20}] {label}: {status}")
            results.append({"label": label, "params": params.hex(), "status": status})
            time.sleep(0.4)
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs", "lighting-diag.json")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(results, open(out, "w"), indent=1)
        say("Done. Results saved. Tell Claude 'done'. (Run light > release to restore the keyboard.)")
    finally:
        for c in channels: c.close()

main()
