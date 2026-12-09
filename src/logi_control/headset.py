"""PRO X 2 (046D:0AF7). Protocol seen in a G HUB capture: output report 0x51, 63 data bytes, on the vendor interface (usage page 0xFFA0).
Sidetone: 0a 00 03 1a 00 05 00 07 1a 01 <level 0-100>   (levels 0x64 and 0x00 observed)"""
import hid, os, time

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "logs", "headset.log")

def _log(msg):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f: f.write(time.strftime("%H:%M:%S ") + msg + "\n")

VID, PID, PAGE = 0x046D, 0x0AF7, 0xFFA0

def open_headset():
    for d in hid.enumerate(VID, PID):
        if d.get("usage_page") == PAGE:
            h = hid.device(); h.open_path(d["path"]); return h
    raise RuntimeError("PRO X 2 vendor interface not found (is the headset on and connected?)")

def send(h, payload, read_ms=600):
    h.write(bytes([0x51]) + bytes(payload).ljust(63, b"\0"))
    reply = h.read(64, read_ms)
    return bytes(reply) if reply else b""

def set_sidetone(level, say=print):
    if not 0 <= level <= 100:
        raise ValueError("sidetone is 0-100")
    h = open_headset()
    try:
        say(f"  sending sidetone {level}...")
        r = send(h, bytes.fromhex("0a0003 1a00 0500 071a01".replace(" ", "")) + bytes([level]))
        say(f"  reply: {r.hex() or '(none)'}")
        _log(f"sidetone {level}: reply {r.hex() or '(none)'}")
        return r
    finally:
        h.close()


def sweep(say=print, levels=(0, 10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90, 100), pause=3.0):
    """Sends each level, pausing so you can listen; logs every reply."""
    h = open_headset()
    try:
        for i, lv in enumerate(levels, 1):
            r = send(h, bytes.fromhex("0a00031a000500071a01") + bytes([lv]))
            say(f"[{i}/{len(levels)}] [{'#' * i}{'.' * (len(levels) - i)}] sidetone {lv}: reply {r.hex() or '(none)'}")
            _log(f"sweep {lv}: reply {r.hex() or '(none)'}")
            time.sleep(pause)
    finally:
        h.close()


def eq_names():
    import json
    return sorted(json.load(open(_EQ))) if os.path.exists(_EQ) else []

_EQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "headset_eq.json")

def set_eq(name, say=print):
    """Replays a whole EQ frame G HUB sent for a preset (5 reports: four 0x3d chunks + one 0x15 end chunk)."""
    import json
    frames = json.load(open(_EQ)).get(name)
    if not frames:
        raise ValueError("unknown EQ preset '%s' (known: %s)" % (name, ", ".join(eq_names())))
    h = open_headset()
    try:
        for i, fr in enumerate(frames, 1):
            say(f"  [{i}/{len(frames)}] [{'#' * i}{'.' * (len(frames) - i)}] sending EQ chunk")
            h.write(bytes.fromhex(fr))
            time.sleep(0.05)
        _log(f"eq {name}: sent {len(frames)} reports")
    finally:
        h.close()


def set_eq_gains(gains, say=print):
    """EXPERIMENT: sends the flat frame with only the five gain bytes (80/240/750/2200/6600 Hz, whole dB, -12..12)
    changed and the filter coefficients left as in 'flat'. Tests whether the headset follows the gain bytes alone."""
    import json
    if len(gains) != 5 or any(not -12 <= g <= 12 for g in gains):
        raise ValueError("give 5 gains between -12 and 12, e.g. 12 0 0 0 0")
    frames = [bytearray.fromhex(f) for f in json.load(open(_EQ))["flat"]]
    for i, g in enumerate(gains):
        frames[0][14 + 4 * i] = g & 0xFF
    h = open_headset()
    try:
        for i, fr in enumerate(frames, 1):
            say(f"  [{i}/{len(frames)}] [{'#' * i}{'.' * (len(frames) - i)}] sending EQ chunk")
            h.write(bytes(fr)); time.sleep(0.05)
        _log(f"eqgain {gains}: sent {len(frames)} reports")
    finally:
        h.close()
