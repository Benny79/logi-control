"""Audio Switcher widgets (PySide6), shared by the standalone Audio Switcher window and the main logi-control window.

AudioPanel  - current output, Switch button, headset power, auto-switch + delays (does the auto-switching itself)
UpdateBar   - version label + Update button (check, pull, refresh dependencies, restart)
Tray        - tray icon + menu; closing the window hides it to the tray
Run standalone: python -m logi_control audio gui [--tray]
"""
import subprocess, sys, traceback


def _need_qt():
    try:
        import PySide6  # noqa: F401
    except ImportError:
        print("[setup] Installing PySide6 (one time, ~200 MB)...", flush=True)
        cmd = [sys.executable, "-m", "pip", "install", "-q", "PySide6"]
        if sys.platform != "win32" and sys.prefix == sys.base_prefix:
            cmd.insert(5, "--break-system-packages")
        subprocess.check_call(cmd)


_need_qt()
from PySide6.QtCore import Qt, QObject, QRunnable, QThreadPool, Signal, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QPainter, QPixmap, QIcon, QAction  # noqa: E402
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox,  # noqa: E402
                               QDoubleSpinBox, QSystemTrayIcon, QMenu)
from . import audio as au  # noqa: E402

HS_COL, SP_COL, OTHER_COL = QColor(40, 190, 90), QColor(70, 140, 230), QColor(230, 150, 40)
DARK_QSS = ("QWidget{background:#202024;color:#fff} QLabel#dim{color:#9696a0} QPushButton{background:#3a3a44;border:0;"
            "padding:8px 14px;border-radius:6px} QPushButton:hover{background:#4a4a56} QPushButton:disabled{color:#777}")


def icon_for(kind):
    pm = QPixmap(64, 64); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    col = HS_COL if kind == "headset" else SP_COL if kind == "speakers" else OTHER_COL
    p.setBrush(col); p.setPen(Qt.NoPen)
    if kind == "headset":
        p.setPen(QColor(255, 255, 255)); p.setBrush(Qt.NoBrush); p.drawArc(14, 10, 36, 36, 0, 180 * 16)
        p.setPen(Qt.NoPen); p.setBrush(col); p.drawRoundedRect(8, 28, 12, 22, 4, 4); p.drawRoundedRect(44, 28, 12, 22, 4, 4)
    else:
        p.drawRoundedRect(14, 8, 36, 48, 6, 6); p.setBrush(QColor(20, 20, 24))
        p.drawEllipse(24, 14, 16, 16); p.drawEllipse(20, 32, 24, 24)
    p.end()
    return QIcon(pm)


def icon_g(rgb):
    """Tray 'G' in the keyboard's main colour (design set in tray_icons.DEFAULT)."""
    from .tray_icons import make_icon, DEFAULT
    return make_icon(DEFAULT, rgb)


class _Sig(QObject):
    done = Signal(object); failed = Signal(str)


class _Job(QRunnable):
    def __init__(self, fn):
        super().__init__(); self.fn = fn; self.s = _Sig(); self.setAutoDelete(False)
    def run(self):
        try: self.s.done.emit(self.fn())
        except Exception as e:  # noqa: BLE001
            self.s.failed.emit(f"{e}\n{traceback.format_exc(limit=2)}")


class Work:
    """Background jobs; keeps references so signals are not garbage collected."""
    def __init__(self):
        self.pool = QThreadPool(); self.pool.setMaxThreadCount(2); self.jobs = []
    def run(self, fn, done, fail=None):
        j = _Job(fn); self.jobs.append(j)
        def drop():
            if j in self.jobs: self.jobs.remove(j)
        def ok(r):
            try: done(r)
            finally: drop()
        def bad(m):
            try:
                if fail: fail(m)
            finally: drop()
        j.s.done.connect(ok); j.s.failed.connect(bad); self.pool.start(j)


class UpdateBar(QWidget):
    """Version + Update button. restart_tail = the args after `python -m logi_control` used to relaunch the app."""
    def __init__(self, work, restart_tail, before_restart=None):
        super().__init__()
        self.work, self.tail, self.before_restart = work, restart_tail, before_restart
        self.behind = 0; self.updating = False
        self.local_newer = False      # the folder holds newer code than this running copy (committed locally, pulled in a terminal...)
        row = QHBoxLayout(self); row.setContentsMargins(0, 0, 0, 0)
        self.ver = QLabel("Version ..."); self.ver.setObjectName("dim")
        self.msg = QLabel(""); self.msg.setObjectName("dim")
        self.btn = QPushButton("Check for updates"); self.btn.clicked.connect(self.click)
        row.addWidget(self.ver); row.addWidget(self.msg, 1); row.addWidget(self.btn)
        try: self.running = au.current_version()      # what this process loaded; compared with the folder on every check
        except Exception: self.running = None  # noqa: BLE001
        if self.running: self.ver.setText("Version " + self.running)
        self.timer = QTimer(self); self.timer.timeout.connect(self.check); self.timer.start(30 * 60 * 1000)
        QTimer.singleShot(3000, self.check)

    def check(self):
        if self.updating: return
        def work():
            """(commits on GitHub we don't have, commit in the folder now, note). A missing upstream is a note, not a failure."""
            head = au.current_version()
            try: return au.updates_behind(), head, ""
            except RuntimeError as e: return 0, head, str(e)
        def done(r):
            n, head, note = r
            self.behind = n; self.local_newer = bool(self.running and head and head != self.running)
            if n:
                self.btn.setText("Update (%d new)" % n)
            elif self.local_newer:
                self.btn.setText("Restart to load " + head)
                note = note or "A newer version is in the folder - restart to use it"
                self.ver.setText(f"Version {self.running} (running)")
            else:
                self.btn.setText("Up to date - check again")
            self.btn.setStyleSheet("background:#2a8a4a;color:#fff" if (n or self.local_newer) else "")
            self.msg.setText(note.splitlines()[0] if note else "")
        self.work.run(work, done, lambda m: self.msg.setText(m.splitlines()[0]))

    def click(self):
        if self.updating: return
        if not self.behind and self.local_newer:      # nothing to pull: just reload the code that's already in the folder
            self.updating = True; self.btn.setEnabled(False); self.btn.setText("Restarting...")
            QTimer.singleShot(300, self.restart); return
        if not self.behind:
            self.btn.setText("Checking..."); self.check(); return
        self.updating = True; self.btn.setEnabled(False); self.btn.setText("Updating...")
        def work():
            v = au.apply_update(lambda m: None)
            try: au.install_shortcuts(lambda m: None)
            except Exception: pass  # noqa: BLE001
            return v
        def done(v):
            self.ver.setText("Version " + v); self.btn.setText("Restarting...")
            QTimer.singleShot(600, self.restart)
        def fail(m):
            self.updating = False; self.btn.setEnabled(True); self.btn.setText("Update failed - retry"); self.msg.setText(m.splitlines()[0])
        self.work.run(work, done, fail)

    def restart(self):
        import os
        if self.before_restart: self.before_restart()
        os.execv(sys.executable, [sys.executable, "-m", "logi_control", *self.tail])


class AudioPanel(QWidget):
    state = Signal(str, str)          # kind (headset/speakers/other), title

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.cfg = au.load_config()
        self.busy = False
        self.auto = au.AutoSwitcher(self.cfg["headset_on_delay"], self.cfg["headset_off_delay"])
        self.hs = self.sp = None; self.current = ""
        lay = QVBoxLayout(self); lay.setSpacing(8)
        self.now = QLabel("Looking..."); f = self.now.font(); f.setPointSize(18); f.setBold(True); self.now.setFont(f)
        self.dev = QLabel(""); self.dev.setObjectName("dim"); self.dev.setWordWrap(True)
        self.power = QLabel("Headset: ..."); self.power.setObjectName("dim")
        self.btn = QPushButton("Switch"); self.btn.clicked.connect(self.switch_now); self.btn.setEnabled(False)
        lay.addWidget(self.now); lay.addWidget(self.dev); lay.addWidget(self.btn); lay.addWidget(self.power)
        self.chk = QCheckBox("Switch automatically with the headset's power"); self.chk.setChecked(bool(self.cfg["auto_switch"]))
        self.chk.toggled.connect(self.on_auto); lay.addWidget(self.chk)
        row = QHBoxLayout()
        self.on_d, self.off_d = QDoubleSpinBox(), QDoubleSpinBox()
        for sb, v in ((self.on_d, self.cfg["headset_on_delay"]), (self.off_d, self.cfg["headset_off_delay"])):
            sb.setRange(0, 120); sb.setDecimals(1); sb.setSingleStep(0.5); sb.setValue(v); sb.setSuffix(" s")
            sb.valueChanged.connect(self.on_delays)
        row.addWidget(QLabel("Headset on after")); row.addWidget(self.on_d); row.addWidget(QLabel("off after")); row.addWidget(self.off_d)
        row.addStretch(1); lay.addLayout(row)
        self.note = QLabel(""); self.note.setObjectName("dim"); self.note.setWordWrap(True); lay.addWidget(self.note); lay.addStretch(1)
        # only one watcher may switch at a time (window, tray app, `audio watch`, service)
        self.watching = au.acquire_watch_lock()
        if not self.watching:
            self.note.setText("Another Audio Switcher is already doing the auto-switching, so this one only shows status.")
            self.chk.setEnabled(False)
        elif au.service_active():
            self.note.setText("The background service is also running; turn it off so only one watcher switches: ./run.sh audio remove-service")
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick)
        self.timer.start(int(max(2.0, self.cfg["poll_seconds"]) * 1000))
        self.tick()

    def auto_on(self):
        return self.chk.isChecked() and bool(self.watching)

    def on_auto(self, v):
        self.cfg["auto_switch"] = bool(v); au.save_config(self.cfg)
    def set_auto(self, v):
        if self.chk.isEnabled(): self.chk.setChecked(bool(v))
    def on_delays(self, _v):
        self.cfg["headset_on_delay"], self.cfg["headset_off_delay"] = self.on_d.value(), self.off_d.value()
        self.auto.on_delay, self.auto.off_delay = self.on_d.value(), self.off_d.value(); au.save_config(self.cfg)

    def tick(self):
        if self.busy: return
        self.busy = True
        def work():
            sinks = au.list_sinks(); cur = au.default_sink()
            hs, sp = au.find_devices(sinks, self.cfg)
            state, detail = au.query_power()
            return cur, hs, sp, state, detail
        def fail(m):
            self.busy = False; self.note.setText(m.splitlines()[0])
        self.work.run(work, self.on_state, fail)

    def on_state(self, r):
        import time
        self.busy = False
        self.current, self.hs, self.sp, state, detail = r
        self.power.setText("Headset: " + detail)
        on_hs = self.hs is not None and self.current == self.hs["name"]
        on_sp = self.sp is not None and self.current == self.sp["name"]
        kind = "headset" if on_hs else "speakers" if on_sp else "other"
        title = "Headset" if on_hs else "Speakers" if on_sp else "Other output"
        self.now.setText(title)
        self.now.setStyleSheet("color:%s" % (HS_COL if on_hs else SP_COL if on_sp else OTHER_COL).name())
        self.dev.setText(next((d["description"] for d in (self.hs, self.sp) if d and d["name"] == self.current), self.current))
        target = au.choose_target(self.current, self.hs, self.sp)
        self.btn.setEnabled(target is not None and target["name"] != self.current)
        if target is not None:
            self.btn.setText("Switch to " + ("headset" if (self.hs and target["name"] == self.hs["name"]) else "speakers"))
        self.state.emit(kind, title)
        if self.auto_on():
            act = self.auto.feed(state, time.monotonic())
            if act:
                tgt = self.hs if act == "on" else self.sp
                if tgt is not None: self.do_switch(tgt)

    def do_switch(self, target):
        def work():
            au.set_default_sink(target["name"]); return target
        def done(t):
            is_hs = self.hs is not None and t["name"] == self.hs["name"]
            au.play_cue(au.resolve_cue(self.cfg["headset_sound"] if is_hs else self.cfg["speaker_sound"], "headset" if is_hs else "speakers"))
            self.tick()
        self.work.run(work, done, lambda m: self.note.setText(m.splitlines()[0]))

    def switch_now(self):
        tgt = au.choose_target(self.current, self.hs, self.sp)
        if tgt is not None: self.do_switch(tgt)


class Tray(QObject):
    """Tray icon for `window`. Window close = hide to the tray. Falls back to a normal window when no tray exists."""
    def __init__(self, window, panel, name="Audio Switcher", style="audio"):
        super().__init__(window)
        self.window, self.panel, self.name, self.style = window, panel, name, style
        self.quitting = False
        self.icon = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.icon = QSystemTrayIcon(icon_for("speakers"), window)
        self._kb_t = None
        if style == "g":
            from . import state
            self.state = state
            self.ktimer = QTimer(self); self.ktimer.timeout.connect(self.refresh_g); self.ktimer.start(1500)
            self.refresh_g(force=True)
        m = QMenu()
        a_open = QAction("Open window", m); a_open.triggered.connect(self.show_window)
        a_sw = QAction("Switch audio now", m); a_sw.triggered.connect(panel.switch_now)
        self.a_auto = QAction("Auto-switch audio", m); self.a_auto.setCheckable(True); self.a_auto.setChecked(panel.chk.isChecked())
        self.a_auto.setEnabled(panel.chk.isEnabled())
        self.a_auto.toggled.connect(panel.set_auto); panel.chk.toggled.connect(self._sync)
        a_quit = QAction("Quit", m); a_quit.triggered.connect(self.quit)
        for a in (a_open, a_sw, self.a_auto): m.addAction(a)
        m.addSeparator(); m.addAction(a_quit)
        self.menu = m; self.icon.setContextMenu(m)
        self.icon.activated.connect(lambda r: self.toggle_window() if r == QSystemTrayIcon.Trigger else None)
        panel.state.connect(self.on_state)
        self.icon.show()

    @property
    def available(self): return self.icon is not None
    def _sync(self, v):
        self.a_auto.blockSignals(True); self.a_auto.setChecked(bool(v)); self.a_auto.blockSignals(False)
    def refresh_g(self, force=False):
        t = self.state.mtime()
        if not force and t == self._kb_t:
            return
        self._kb_t = t
        ic = icon_g(self.state.keyboard_majority())
        self.window.setWindowIcon(ic)
        if self.icon: self.icon.setIcon(ic)
    def on_state(self, kind, title):
        if self.style == "g":
            if self.icon: self.icon.setToolTip(f"{self.name} - audio: {title}")
            return
        ic = icon_for(kind); self.window.setWindowIcon(ic)
        if self.icon: self.icon.setIcon(ic); self.icon.setToolTip(f"{self.name} - audio: {title}")
    def show_window(self):
        self.window.showNormal(); self.window.raise_(); self.window.activateWindow()
    def toggle_window(self):
        w = self.window
        w.hide() if w.isVisible() and not w.isMinimized() else self.show_window()
    def handle_close(self, event):
        """Call from the window's closeEvent."""
        if self.available and not self.quitting:
            event.ignore(); self.window.hide()
        else:
            event.accept()
    def quit(self):
        self.quitting = True
        if self.icon: self.icon.hide()
        QApplication.quit()


class AudioWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Audio Switcher"); self.setStyleSheet(DARK_QSS)
        self.work = Work()
        lay = QVBoxLayout(self)
        self.panel = AudioPanel(self.work); lay.addWidget(self.panel, 1)
        self.upbar = UpdateBar(self.work, ["audio", "gui"], before_restart=lambda: setattr(self.tray, "quitting", True)); lay.addWidget(self.upbar)
        self.tray = Tray(self, self.panel)
        self.resize(400, 320)
    def closeEvent(self, e): self.tray.handle_close(e)


def main(start_in_tray=False):
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Audio Switcher")
    w = AudioWindow()
    if not (start_in_tray and w.tray.available):
        w.show()
    return app.exec()
