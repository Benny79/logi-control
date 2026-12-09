"""PRO X 2 (046D:0AF7). Protocol seen in a G HUB capture: output report 0x51, 63 data bytes, on the vendor interface (usage page 0xFFA0).
Sidetone: 0a 00 03 1a 00 05 00 07 1a 01 <level 0-100>   (levels 0x64 and 0x00 observed)"""
import os, time
from ._hid import hid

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


PRESETS = {"flat": [0, 0, 0, 0, 0], "bass": [4, 2, 0, 0, 0], "fps": [-1, -1, 4, 3, 2], "moba": [0, 1, 1, 2, 4]}

def eq_names():
    return sorted(PRESETS)

def parse_eq(text):
    """'bass' or five whole-dB numbers ('0 1 1 2 4'), bands 80/240/750/2200/6600 Hz."""
    t = text.replace("gains", "").replace(",", " ").split()
    if len(t) == 1 and t[0].lower() in PRESETS:
        return list(PRESETS[t[0].lower()])
    try:
        g = [int(x) for x in t]
    except ValueError:
        raise ValueError("EQ: a preset (%s) or five numbers like 0 1 1 2 4 (bands 80/240/750/2200/6600 Hz, -12..12 dB)" % ", ".join(eq_names()))
    if len(g) != 5 or any(not -12 <= x <= 12 for x in g):
        raise ValueError("EQ needs five numbers between -12 and 12 (80/240/750/2200/6600 Hz)")
    return g

def set_eq(text, say=print):
    """Builds the full EQ frame (filter coefficients included) for the gains and sends it, like G HUB does."""
    from . import eq
    gains = parse_eq(text)
    frames = eq.build(gains)
    h = open_headset()
    try:
        for i, fr in enumerate(frames, 1):
            say(f"  [{i}/{len(frames)}] [{'#' * i}{'.' * (len(frames) - i)}] EQ {gains}")
            h.write(fr); time.sleep(0.05)
        _log(f"eq {gains}: sent {len(frames)} reports")
    finally:
        h.close()
