import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from logi_control import audio as au

CFG = dict(au.DEFAULTS)
SINKS = [
    {"name": "alsa_output.pci-0000_0b_00.4.analog-stereo", "description": "Starship/Matisse HD Audio Controller Analog Stereo", "state": "RUNNING"},
    {"name": "alsa_output.usb-Logitech_PRO_X_2_LIGHTSPEED-00.analog-stereo", "description": "PRO X 2 LIGHTSPEED Analog Stereo", "state": "IDLE"},
]

def test_find_devices():
    hs, sp = au.find_devices(SINKS, CFG)
    assert "PRO_X_2" in hs["name"] and "pci" in sp["name"]

def test_toggle_target():
    hs, sp = au.find_devices(SINKS, CFG)
    assert au.choose_target(hs["name"], hs, sp) is sp
    assert au.choose_target(sp["name"], hs, sp) is hs
    assert au.choose_target("other", hs, sp) is hs
    assert au.choose_target("x", None, sp) is sp

def test_speaker_match():
    cfg = dict(CFG, speaker_match="HD Audio")
    hs, sp = au.find_devices(SINKS, cfg)
    assert sp["name"].startswith("alsa_output.pci")

def test_parse_power():
    assert au.parse_power("Battery: 85%")[0] == "on"
    assert au.parse_power("Status: BATTERY_UNAVAILABLE")[0] == "off"
    assert au.parse_power("Battery: CHARGING")[0] == "on"
    assert au.parse_power("No supported device found")[0] == "unknown"

def test_autoswitch_delays():
    a = au.AutoSwitcher(2, 4)
    assert a.feed("on", 0) is None
    assert a.feed("on", 1) is None
    assert a.feed("on", 2.1) == "on"
    assert a.feed("on", 3) is None              # already acted on
    assert a.feed("off", 10) is None
    assert a.feed("on", 11) is None             # flapped back: confirmed state, nothing to do
    assert a.feed("off", 20) is None
    assert a.feed("off", 24.1) == "off"
    assert a.feed("unknown", 30) is None

def test_cue_settings(tmp_path):
    f = tmp_path / "x.wav"; f.write_bytes(b"x")
    assert au.resolve_cue("none", "headset") is None
    assert au.resolve_cue(str(f), "speakers") == str(f)
    assert au.resolve_cue("/no/such/file.wav", "speakers") is None


def test_query_power_targets_headset_only(monkeypatch):
    import subprocess
    from logi_control import audio as au
    calls = []
    class R:  # noqa: D401
        stdout = "Battery: 80%"; stderr = ""; returncode = 0
    monkeypatch.setattr(au.shutil, "which", lambda n: "/usr/bin/headsetcontrol")
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: (calls.append(cmd), R())[1])
    monkeypatch.setattr(au, "_targeted_ok", True)
    assert au.query_power()[0] == "on"
    assert calls[0] == ["/usr/bin/headsetcontrol", "-d", "046d:0af7", "-b"]
