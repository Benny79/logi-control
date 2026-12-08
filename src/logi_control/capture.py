"""Shared engine for the capture tools: listens to the bytes G HUB writes to HID devices (read-only)."""
import os, sys, json, time, subprocess

JS = r"""
function findExport(mod, name) { try { return Process.getModuleByName(mod).getExportByName(name); } catch (e) {} try { return Module.getExportByName(mod, name); } catch (e) {} try { return Module.findExportByName(mod, name); } catch (e) {} return null; }
var keep = {16:1, 17:1, 6:1, 7:1, 81:1};
function hexs(p, n) { var u = new Uint8Array(p.readByteArray(n)); var s = ''; for (var i = 0; i < u.length; i++) s += ('0' + u[i].toString(16)).slice(-2); return s; }
function hook(mod, name, bufIdx, lenIdx) {
  var a = findExport(mod, name);
  if (!a) { send({hook: name, status: 'not found in ' + mod}); return; }
  Interceptor.attach(a, { onEnter: function (args) { try { var len = args[lenIdx].toInt32(); if (len < 2 || len > 70) return; var first = args[bufIdx].readU8(); if (!keep[first]) return; send({fn: name, len: len, data: hexs(args[bufIdx], len)}); } catch (e) {} } });
}
hook('kernel32.dll', 'WriteFile', 1, 2);
hook('hid.dll', 'HidD_SetFeature', 1, 2);
hook('hid.dll', 'HidD_SetOutputReport', 1, 2);
send({status: 'ready'});
"""

def say(m): print(m, flush=True)

def run(steps, out_name, title):
    try:
        import frida
    except ImportError:
        say("[setup] Installing frida (one time)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "frida"])
        import frida
    say(f"=== {title} ===")
    say("[1/3] Looking for G HUB (lghub_agent.exe)...")
    procs = [p for p in frida.get_local_device().enumerate_processes() if p.name.lower() == "lghub_agent.exe"]
    if not procs:
        sys.exit("G HUB is not running. Start it, wait until it shows your devices, then run this again.")
    say("[2/3] Attaching a listener (it only records; it sends nothing)...")
    session = frida.attach(procs[0].pid)
    cur = {"label": "startup"}; records = []
    script = session.create_script(JS)
    def on_message(msg, _d):
        if msg.get("type") == "send" and "data" in msg["payload"]:
            p = msg["payload"]; p["step"] = cur["label"]; p["t"] = time.time(); records.append(p)
    script.on("message", on_message); script.load(); time.sleep(1)
    say(f"[3/3] {len(steps)} steps. Keep G HUB open beside this window. Type s + Enter to skip a step.")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "logs", out_name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    for i, (label, text) in enumerate(steps, 1):
        say(f"\n--- Step {i}/{len(steps)}: {text}")
        if input("    Enter = start, s = skip: ").strip().lower() == "s":
            continue
        cur["label"] = label; n0 = len(records)
        input("    Do it in G HUB now, then press Enter: ")
        say(f"    got {len(records) - n0} packets  [{'#' * i}{'.' * (len(steps) - i)}]")
        cur["label"] = "between"
        json.dump(records, open(out, "w"), indent=1)
    session.detach()
    say(f"\nDone: {len(records)} packets saved. Tell Claude 'done'.")
