import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from logi_control import hidpp as hp

NAME = b"G502 TEST"

class World:
    """One receiver (c541) with a single awake device in slot 3."""
    slot = 3
    feats = {hp.F_NAME: 1, hp.F_DPI: 2, hp.F_REPORT_RATE: 3, hp.F_BATTERY_VOLTAGE: 4}
    writes = 0

class FakeDev:
    def open_path(self, p): self.q = []
    def set_nonblocking(self, n): pass
    def close(self): pass
    def write(self, msg):
        World.writes += 1
        idx, fi, fn = msg[1], msg[2], msg[3] >> 4
        if idx != World.slot:
            return
        sw = msg[3] & 0x0F
        if fi == 0 and fn == 1:
            self.q.append(bytes([0x11, idx, 0, (1 << 4) | sw, 4, 2]) + bytes(14))
        elif fi == 0 and fn == 0:
            fid = int.from_bytes(msg[4:6], "big")
            self.q.append(bytes([0x11, idx, 0, sw, World.feats.get(fid, 0)]) + bytes(15))
        elif fi == World.feats[hp.F_NAME] and fn == 0:
            self.q.append(bytes([0x11, idx, fi, sw, len(NAME)]) + bytes(15))
        elif fi == World.feats[hp.F_NAME] and fn == 1:
            off = msg[4]
            self.q.append(bytes([0x11, idx, fi, (1 << 4) | sw]) + (NAME[off:off + 16] + bytes(16))[:16])
    def read(self, n, ms=0):
        return self.q.pop(0) if self.q else []
    def read(self, n, ms=0):
        if self.q: return list(self.q.pop(0))
        time.sleep(min(ms, 5) / 1000); return []

class FakeHid:
    @staticmethod
    def enumerate(v, p):
        return [{"product_id": 0xC541, "usage_page": 0xFF00, "usage": 2, "path": b"/dev/hidraw9"}]
    device = FakeDev

def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(hp, "hid", FakeHid); monkeypatch.setattr(hp, "CACHE_PATH", str(tmp_path / "devices.json"))
    World.feats = {hp.F_NAME: 1, hp.F_DPI: 2, hp.F_REPORT_RATE: 3, hp.F_BATTERY_VOLTAGE: 4}
    monkeypatch.setattr(hp.time, "sleep", lambda s: None)

def test_full_then_fast(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    devs, _ = hp.open_devices(fast=True)                  # no cache yet -> full scan, writes cache
    assert [d.name for d in devs] == ["G502 TEST"] and (tmp_path / "devices.json").exists()
    World.writes = 0
    devs2, _ = hp.open_devices(fast=True)                 # cache hit -> just ping + verify
    assert devs2[0].index == 3 and devs2[0].name == "G502 TEST" and World.writes == 2
    assert devs2[0].feature_index(hp.F_DPI) == 2 and World.writes == 2   # served from cache, no extra traffic

def test_firmware_change_falls_back(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    hp.open_devices(fast=True)
    World.feats = {hp.F_NAME: 5, hp.F_DPI: 6, hp.F_REPORT_RATE: 7, hp.F_BATTERY_VOLTAGE: 8}   # new firmware, new indices
    devs, _ = hp.open_devices(fast=True)
    assert devs[0].feature_index(hp.F_DPI) == 6           # full scan re-learned the indices

def test_repaired_slot_falls_back(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    hp.open_devices(fast=True)
    World.slot = 5                                        # re-paired into another slot
    devs, _ = hp.open_devices(fast=True)
    World.slot = 3
    assert devs[0].index == 5
