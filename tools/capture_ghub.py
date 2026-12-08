"""capture_ghub.py - records the HID++ bytes G HUB sends while you change one lighting setting at a time (read-only listener)"""
import sys, os, json, time, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(HERE, "..", "logs")

# One setting per step. Do exactly what the prompt says in G HUB, then press Enter.
STEPS = [
    ("baseline", "Do NOTHING in G HUB for 5 seconds (this records background traffic)"),
    ("g915-solid-red", "G915 lighting: set a SOLID color to pure RED (255,0,0)"),
    ("g915-solid-blue", "G915 lighting: set a SOLID color to pure BLUE (0,0,255)"),
    ("g915-solid-green", "G915 lighting: set a SOLID color to pure GREEN (0,255,0)"),
    ("g915-brightness-low", "G915: lower the brightness slider to about 20%"),
    ("g915-brightness-high", "G915: raise the brightness slider to 100%"),
    ("g915-one-key-white", "G915 per-key editor: set ONLY the 'A' key to WHITE and apply"),
    ("g915-effect-cycle", "G915: choose the 'Color cycle' effect (any speed)"),
    ("g915-back-to-solid", "G915: go back to your normal lighting"),
]

JS = r"""
function findExport(mod, name) { try { return Process.getModuleByName(mod).getExportByName(name); } catch (e) {} try { return Module.getExportByName(mod, name); } catch (e) {} try { return Module.findExportByName(mod, name); } catch (e) {} return null; }
var keep = {16:1, 17:1, 6:1, 7:1, 81:1};
function hexs(p, n) { var u = new Uint8Array(p.readByteArray(n)); var s = ''; for (var i = 0; i < u.length; i++) s += ('0' + u[i].toString(16)).slice(-2); return s; }
function hook(mod, name, bufIdx, lenIdx) {
  var a = findExport(mod, name);
  if (!a) { send({hook: name, status: 'not found in ' + mod}); return; }
  Interceptor.attach(a, { onEnter: function (args) { try { var len = args[lenIdx].toInt32(); if (len < 2 || len > 64) return; var first = args[bufIdx].readU8(); if (!keep[first]) return; send({fn: name, len: len, data: hexs(args[bufIdx], len)}); } catch (e) {} } });
  send({hook: name, status: 'hooked'});
}
hook('kernel32.dll', 'WriteFile', 1, 2);
hook('hid.dll', 'HidD_SetFeature', 1, 2);
hook('hid.dll', 'HidD_SetOutputReport', 1, 2);
send({status: 'ready'});
"""

def say(m): print(m, flush=True)

def ensure_frida():
    try:
        import frida  # noqa
    except ImportError:
        say("[setup] Installing frida (one time, about 30 MB)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "frida"])
    import frida
    return frida

def main():
    frida = ensure_frida()
    say("[1/3] Looking for G HUB's background process (lghub_agent.exe)...")
    dev = frida.get_local_device()
    procs = [p for p in dev.enumerate_processes() if p.name.lower() == "lghub_agent.exe"]
    if not procs:
        sys.exit("G HUB is not running. Start G HUB, wait for it to show your devices, then run this again.")
    pid = procs[0].pid
    say(f"      found pid {pid}")
    say("[2/3] Attaching listener (it only records; it sends nothing to your devices)...")
    session = frida.attach(pid)
    current = {"label": "startup"}
    records = []
    script = session.create_script(JS)
    def on_message(msg, _data):
        if msg.get("type") != "send":
            if msg.get("type") == "error": say("      script error: " + str(msg.get("description")))
            return
        p = msg["payload"]
        if "data" in p:
            p["step"] = current["label"]; p["t"] = time.time()
            records.append(p)
        else:
            say("      " + json.dumps(p))
    script.on("message", on_message)
    script.load()
    time.sleep(1)
    say(f"[3/3] Capturing in {len(STEPS)} steps. Keep G HUB's window open next to this one.")
    os.makedirs(LOGS, exist_ok=True)
    out = os.path.join(LOGS, "ghub-capture.json")
    for i, (label, text) in enumerate(STEPS, 1):
        say(f"\n--- Step {i}/{len(STEPS)}: {text}")
        input("    Press Enter when you are ready to start this step... ")
        current["label"] = label
        before = len(records)
        input("    Do it now in G HUB, then press Enter when finished... ")
        say(f"    captured {len(records) - before} packet(s)  [{'#' * i}{'.' * (len(STEPS) - i)}]")
        current["label"] = "between-steps"
        with open(out, "w") as f: json.dump(records, f, indent=1)
    session.detach()
    say(f"\nDone. {len(records)} packets saved to {out}. Tell Claude 'done'.")

main()
