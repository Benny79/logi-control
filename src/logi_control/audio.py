"""AudioToggle for Linux: switch the default audio output between headset and speakers.

Port of Benny79/audio-toggle (Windows). Same ideas, same settings names:
  - find the headset and the speakers among the playback devices by part of their name
  - switch automatically when the headset powers on/off (with on/off delays)

Uses PipeWire/PulseAudio through `pactl` (present on CachyOS) and, for headset power, the optional
`headsetcontrol` CLI (the same tool the Windows app used).
"""
import json, os, re, shutil, subprocess, sys, time

DEFAULTS = {
    "headset_match": "PRO_X_2|PRO X 2",       # alternatives separated by |, case-insensitive; matched on sink name or description
    "speaker_match": "",                      # empty = first sink that is not the headset
    "headset_sound": "",                      # sound file path; empty = built-in desktop sound, "none" = silent
    "speaker_sound": "",
    "auto_switch": True,
    "headset_on_delay": 2.0,
    "headset_off_delay": 4.0,
    "poll_seconds": 2.0,
}


def config_path():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "audio.json")


def load_config(path=None):
    path = path or config_path()
    cfg = dict(DEFAULTS)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


def save_default_config(path=None):
    path = path or config_path()
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
    return path


# ---- sinks (pactl) -----------------------------------------------------------------------------
def _pactl(*args):
    if not shutil.which("pactl"):
        raise RuntimeError("pactl not found - install pipewire-pulse (CachyOS has it by default)")
    r = subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=5)
    if r.returncode != 0:
        raise RuntimeError(f"pactl {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def list_sinks():
    """[{name, description, state}] for every playback device (monitor sources are not sinks)."""
    out = []
    for s in json.loads(_pactl("--format=json", "list", "sinks")):
        out.append({"name": s["name"], "description": s.get("description", ""), "state": s.get("state", "")})
    return out


def default_sink():
    return _pactl("get-default-sink").strip()


def set_default_sink(name):
    _pactl("set-default-sink", name)
    # move playing streams too, otherwise they stay on the old device
    for line in _pactl("list", "short", "sink-inputs").splitlines():
        sid = line.split("\t")[0]
        if sid.strip():
            try:
                _pactl("move-sink-input", sid, name)
            except RuntimeError:
                pass


def _matches(sink, pattern):
    hay = (sink["name"] + " " + sink["description"]).lower()
    return any(p.strip() and p.strip().lower() in hay for p in pattern.split("|"))


def find_devices(sinks, cfg):
    hs = next((s for s in sinks if _matches(s, cfg["headset_match"])), None)
    if cfg["speaker_match"]:
        sp = next((s for s in sinks if _matches(s, cfg["speaker_match"]) and s is not hs), None)
    else:
        sp = next((s for s in sinks if s is not hs), None)
    return hs, sp


def choose_target(current, hs, sp):
    """Which sink a manual toggle should go to."""
    if hs is not None and current == hs["name"]:
        return sp or hs
    return hs or sp


# ---- headset power (headsetcontrol) ----------------------------------------------------------------
def parse_power(text):
    """Port of the Windows app's ParsePower. Returns (state, detail) with state in on/off/unknown."""
    u = text.upper()
    m = re.search(r"(\d{1,3})\s*%", text)
    pct = m.group(1) + "%" if m else None
    if "NO SUPPORTED" in u or "NO DEVICE" in u:
        return "unknown", "headset not detected by headsetcontrol"
    if "UNAVAILABLE" in u:
        return "off", "off / out of range"
    if "CHARGING" in u and "NOT CHARGING" not in u:
        return "on", "on, charging" + (f" ({pct})" if pct else "")
    if pct:
        return "on", f"on, battery {pct}"
    return "unknown", "unknown"


HEADSET_ID = "046d:0af7"        # PRO X 2 LIGHTSPEED. Asking only this device keeps headsetcontrol away from the mouse/keyboard receivers.
_targeted_ok = True


def query_power():
    """Battery/power of the headset. Runs about every 2 s, so it must only touch the headset's own USB device."""
    global _targeted_ok
    exe = shutil.which("headsetcontrol")
    if not exe:
        return "unknown", "headsetcontrol not installed (sudo pacman -S headsetcontrol, or AUR)"
    try:
        r = None
        if _targeted_ok:
            r = subprocess.run([exe, "-d", HEADSET_ID, "-b"], capture_output=True, text=True, timeout=4)
            out = (r.stdout + "\n" + r.stderr).lower()
            if "unrecognized option" in out or "invalid option" in out or "unknown option" in out:
                _targeted_ok = False            # old headsetcontrol without -d: fall back to scanning everything
                r = None
        if r is None:
            r = subprocess.run([exe, "-b"], capture_output=True, text=True, timeout=4)
    except subprocess.TimeoutExpired:
        return "unknown", "no answer from headsetcontrol"
    return parse_power(r.stdout + "\n" + r.stderr)


SOUND_DIRS = ("/usr/share/sounds/freedesktop/stereo", "/usr/share/sounds/ocean/stereo", "/usr/share/sounds/Oxygen/stereo")
DEFAULT_CUES = {"headset": ("device-added.oga", "service-login.oga", "message.oga"),
                "speakers": ("device-removed.oga", "service-logout.oga", "message-new-instant.oga")}


def resolve_cue(setting, kind):
    """setting: '' = a built-in desktop sound, 'none' = silent, otherwise a file path."""
    if setting and setting.lower() == "none":
        return None
    if setting:
        return setting if os.path.exists(setting) else None
    for d in SOUND_DIRS:
        for name in DEFAULT_CUES[kind]:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    return None


def play_cue(path):
    """Play a short sound on the current default output (called right after switching, so it comes out of the new device)."""
    if path and os.path.exists(path):
        player = shutil.which("pw-play") or shutil.which("paplay")
        if player:
            subprocess.Popen([player, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---- actions -------------------------------------------------------------------------------------------------
def status(cfg, say=print):
    sinks = list_sinks()
    cur = default_sink()
    hs, sp = find_devices(sinks, cfg)
    say(f"Now:      {cur}")
    say(f"Headset:  {hs['description'] if hs else 'NOT FOUND (headset_match=%r)' % cfg['headset_match']}")
    say(f"Speakers: {sp['description'] if sp else 'NOT FOUND'}")
    say(f"Power:    {query_power()[1]}")
    return {"current": cur, "headset": hs, "speakers": sp}


def switch_to(target, hs, cfg, say=print):
    set_default_sink(target["name"])
    is_hs = hs is not None and target["name"] == hs["name"]
    say(f"Switched to {'headset' if is_hs else 'speakers'}: {target['description']}")
    play_cue(resolve_cue(cfg["headset_sound"] if is_hs else cfg["speaker_sound"], "headset" if is_hs else "speakers"))


def toggle(cfg, say=print):
    sinks = list_sinks()
    hs, sp = find_devices(sinks, cfg)
    target = choose_target(default_sink(), hs, sp)
    if target is None:
        raise RuntimeError("no playback devices found")
    switch_to(target, hs, cfg, say)


class AutoSwitcher:
    """Follow headset power: act only after a new state has held for the configured delay."""
    def __init__(self, on_delay, off_delay):
        self.on_delay, self.off_delay = on_delay, off_delay
        self.confirmed = None      # last state we acted on
        self.pending = None
        self.since = 0.0

    def feed(self, state, now):
        """Returns 'on' / 'off' when an action is due, else None. 'unknown' never triggers."""
        if state == "unknown":
            self.pending = None
            return None
        if state == self.confirmed:
            self.pending = None
            return None
        if state != self.pending:
            self.pending, self.since = state, now
            return None
        need = self.on_delay if state == "on" else self.off_delay
        if now - self.since >= need:
            self.confirmed, self.pending = state, None
            return state
        return None


def watch(cfg, say=print, stop=lambda: False):
    if not acquire_watch_lock():
        raise RuntimeError("another Audio Switcher (window, tray app or service) is already auto-switching")
    say("Watching headset power. Ctrl+C to stop.")
    auto = AutoSwitcher(cfg["headset_on_delay"], cfg["headset_off_delay"])
    spin = "|/-\\"
    i = 0
    while not stop():
        state, detail = query_power()
        i += 1
        if sys.stderr.isatty():
            sys.stderr.write(f"\r  [{spin[i % 4]}] headset: {detail:<48}")
            sys.stderr.flush()
        act = auto.feed(state, time.monotonic()) if cfg["auto_switch"] else None
        if act:
            if sys.stderr.isatty():
                sys.stderr.write("\n")
            hs, sp = find_devices(list_sinks(), cfg)
            target = hs if act == "on" else sp
            if target is None:
                say(f"  headset {act}, but no matching device to switch to")
            else:
                switch_to(target, hs, cfg, say)
        time.sleep(max(2.0, cfg["poll_seconds"]))


SERVICE = """[Unit]
Description=logi-control audio auto-switch (headset <-> speakers)

[Service]
WorkingDirectory={root}
Environment=PYTHONPATH={root}/src
ExecStart={root}/.venv/bin/python -m logi_control audio watch
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
"""


def install_service(say=print):
    """Install + start a systemd user service so the watcher runs at login."""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    d = os.path.expanduser("~/.config/systemd/user")
    steps = ["write service file", "reload systemd", "enable and start"]
    say(f"[1/3] [#..] {steps[0]}")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "logi-audio.service")
    with open(path, "w", encoding="utf-8") as f:
        f.write(SERVICE.format(root=root))
    say(f"[2/3] [##.] {steps[1]}")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    say(f"[3/3] [###] {steps[2]}")
    subprocess.run(["systemctl", "--user", "enable", "--now", "logi-audio.service"], check=True)
    say("Done. Check it with:  systemctl --user status logi-audio   (logs: journalctl --user -u logi-audio -f)")


def remove_service(say=print):
    subprocess.run(["systemctl", "--user", "disable", "--now", "logi-audio.service"])
    path = os.path.expanduser("~/.config/systemd/user/logi-audio.service")
    if os.path.exists(path):
        os.remove(path)
    subprocess.run(["systemctl", "--user", "daemon-reload"])
    say("Removed the audio auto-switch service.")


def save_config(cfg, path=None):
    """Write only settings that differ from the defaults' keys we know; keeps unknown keys."""
    path = path or config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump({k: cfg[k] for k in cfg}, f, indent=2)


def autostart_path():
    return os.path.expanduser("~/.config/autostart/logi-audio.desktop")


def install_autostart(say=print):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    say("[1/2] [#.] writing the autostart entry")
    os.makedirs(os.path.dirname(autostart_path()), exist_ok=True)
    with open(autostart_path(), "w", encoding="utf-8") as f:
        f.write(f"""[Desktop Entry]
Type=Application
Name=logi-control
Comment=logi-control tray app (audio switcher + device control)
Path={root}
Exec=env PYTHONPATH={root}/src {root}/.venv/bin/python -m logi_control gui --tray
Terminal=false
X-GNOME-Autostart-enabled=true
""")
    say("[2/2] [##] done - logi-control starts in the tray at your next login (turn the background service off first: ./run.sh audio remove-service)")


def remove_autostart(say=print):
    if os.path.exists(autostart_path()):
        os.remove(autostart_path())
    say("Removed the tray autostart entry.")


def service_active():
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", "logi-audio.service"], capture_output=True, text=True, timeout=3)
        return r.stdout.strip() == "active"
    except Exception:  # noqa: BLE001
        return False


# ---- self-update (git) -------------------------------------------------------------------------------
def repo_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _git(*args, timeout=60):
    r = subprocess.run(["git", "-C", repo_root(), *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "git failed")
    return r.stdout.strip()


def current_version():
    return _git("rev-parse", "--short", "HEAD")


def updates_behind():
    """Fetch and count commits on the remote that we do not have yet."""
    try:
        _git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    except RuntimeError:
        # Local-only branch (e.g. a work branch never pushed): nothing to update from.
        branch = _git("rev-parse", "--abbrev-ref", "HEAD")
        raise RuntimeError("Updates off: branch '%s' has no remote copy (switch to main to get updates)" % branch) from None
    _git("fetch", "-q")
    return int(_git("rev-list", "--count", "HEAD..@{u}"))


def apply_update(say=print):
    """Pull the new code and refresh dependencies. Returns the new short commit."""
    say("[1/2] pulling the latest code")
    _git("pull", "--ff-only", timeout=120)
    say("[2/2] refreshing dependencies")
    req = os.path.join(repo_root(), "requirements.txt")
    if os.path.exists(req):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--upgrade", "-r", req], capture_output=True, timeout=300)
    return current_version()


# ---- single watcher lock, desktop shortcuts --------------------------------------------------------------
_LOCK = None


def acquire_watch_lock():
    """True if this process is now the only auto-switcher (window, tray app, `audio watch`, service all share one lock)."""
    global _LOCK
    if _LOCK is not None:
        return True
    try:
        import fcntl
    except ImportError:          # not Linux/macOS: no lock, assume sole watcher
        return True
    d = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    f = open(os.path.join(d, "logi-audio.lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close(); return False
    _LOCK = f
    return True


def _desktop(name, comment, tail, icon, cats):
    root = repo_root()
    return f"""[Desktop Entry]
Type=Application
Name={name}
Comment={comment}
Path={root}
Exec=env PYTHONPATH={root}/src {root}/.venv/bin/python -m logi_control {tail}
Icon={icon}
Terminal=false
Categories={cats}
"""


def install_shortcuts(say=print):
    """Add logi-control and Audio Switcher to the application menu."""
    d = os.path.expanduser("~/.local/share/applications")
    os.makedirs(d, exist_ok=True)
    items = (("logi-control.desktop", _desktop("logi-control", "Logitech G915 / G502 / PRO X 2 control", "gui",
                                                 "preferences-desktop-peripherals", "Utility;Settings;HardwareSettings;")),
             ("logi-audio.desktop", _desktop("Audio Switcher", "Headset / speakers auto-switch", "audio gui",
                                              "audio-headset", "AudioVideo;Audio;Mixer;")))
    for i, (fn, text) in enumerate(items, 1):
        say(f"[{i}/{len(items)}] {fn}")
        with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
            f.write(text)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", d], capture_output=True)
    say("Done. Look for logi-control and Audio Switcher in your application menu.")
