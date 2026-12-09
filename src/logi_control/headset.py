"""PRO X 2 (046D:0AF7). Protocol seen in a G HUB capture: output report 0x51, 63 data bytes, on the vendor interface (usage page 0xFFA0).
Sidetone: 0a 00 03 1a 00 05 00 07 1a 01 <level 0-100>   (levels 0x64 and 0x00 observed)"""
import hid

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
        return r
    finally:
        h.close()
