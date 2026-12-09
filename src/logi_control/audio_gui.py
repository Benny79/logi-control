"""Audio Switcher window + tray icon (PySide6). Linux port of the Windows AudioToggle window.

Close the window = hide to the tray (the app keeps running). Minimize works as usual.
Run: python -m logi_control audio gui [--tray]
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


def main(start_in_tray=False):
    _need_qt()
    from PySide6.QtCore import Qt, QObject, QRunnable, QThreadPool, Signal, QTimer
    from PySide6.QtGui import QColor, QPainter, QPixmap, QIcon, QAction
    from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox,
                                   QDoubleSpinBox, QSystemTrayIcon, QMenu)
    from . import audio as au

    HS_COL, SP_COL, OTHER_COL = QColor(40, 190, 90), QColor(70, 140, 230), QColor(230, 150, 40)

    def icon_for(kind):
        pm = QPixmap(64, 64); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        col = HS_COL if kind == "headset" else SP_COL if kind == "speakers" else OTHER_COL
        p.setBrush(col); p.setPen(Qt.NoPen)
        if kind == "headset":   # headband + ear cups
            p.setPen(QColor(255, 255, 255)); p.setBrush(Qt.NoBrush); p.drawArc(14, 10, 36, 36, 0, 180 * 16)
            p.setPen(Qt.NoPen); p.setBrush(col); p.drawRoundedRect(8, 28, 12, 22, 4, 4); p.drawRoundedRect(44, 28, 12, 22, 4, 4)
        else:                   # speaker
            p.drawRoundedRect(14, 8, 36, 48, 6, 6); p.setBrush(QColor(20, 20, 24))
            p.drawEllipse(24, 14, 16, 16); p.drawEllipse(20, 32, 24, 24)
        p.end()
        return QIcon(pm)

    class Sig(QObject):
        done = Signal(object); failed = Signal(str)

    class Job(QRunnable):
        def __init__(self, fn):
            super().__init__(); self.fn = fn; self.s = Sig(); self.setAutoDelete(False)
        def run(self):
            try: self.s.done.emit(self.fn())
            except Exception as e:  # noqa: BLE001
                self.s.failed.emit(f"{e}\n{traceback.format_exc(limit=2)}")

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.cfg = au.load_config()
            self.pool = QThreadPool(); self.pool.setMaxThreadCount(2)
            self.jobs = []                       # keep references so signals are not garbage collected
            self.busy = False
            self.updating = False
            self.auto = au.AutoSwitcher(self.cfg["headset_on_delay"], self.cfg["headset_off_delay"])
            self.hs = self.sp = None
            self.current = ""
            self.setWindowTitle("Audio Switcher")
            self.setStyleSheet("QWidget{background:#202024;color:#fff} QLabel#dim{color:#9696a0} QPushButton{background:#3a3a44;"
                               "border:0;padding:8px 14px;border-radius:6px} QPushButton:hover{background:#4a4a56} "
                               "QPushButton:disabled{color:#777}")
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
            row.addWidget(QLabel("On after")); row.addWidget(self.on_d); row.addWidget(QLabel("Off after")); row.addWidget(self.off_d)
            lay.addLayout(row)
            vrow = QHBoxLayout()
            self.ver = QLabel("Version ..."); self.ver.setObjectName("dim")
            self.upd = QPushButton("Check for updates"); self.upd.clicked.connect(self.on_update_click)
            vrow.addWidget(self.ver); vrow.addStretch(1); vrow.addWidget(self.upd); lay.addLayout(vrow)
            self.behind = 0
            self.note = QLabel(""); self.note.setObjectName("dim"); self.note.setWordWrap(True); lay.addWidget(self.note)
            if au.service_active():
                self.note.setText("The background service is also running. Turn it off so only one watcher switches: ./run.sh audio remove-service")
            self.resize(380, 280)

            # tray
            self.tray = None
            self.quitting = False
            if QSystemTrayIcon.isSystemTrayAvailable():
                self.tray = QSystemTrayIcon(icon_for("speakers"), self)
                menu = QMenu()
                a_open = QAction("Open window", menu); a_open.triggered.connect(self.show_window)
                a_sw = QAction("Switch now", menu); a_sw.triggered.connect(self.switch_now)
                self.a_auto = QAction("Auto-switch", menu); self.a_auto.setCheckable(True); self.a_auto.setChecked(self.chk.isChecked())
                self.a_auto.toggled.connect(self.chk.setChecked)
                a_quit = QAction("Quit", menu); a_quit.triggered.connect(self.quit)
                for a in (a_open, a_sw, self.a_auto): menu.addAction(a)
                menu.addSeparator(); menu.addAction(a_quit)
                self.menu = menu; self.tray.setContextMenu(menu)
                self.tray.activated.connect(lambda r: self.toggle_window() if r == QSystemTrayIcon.Trigger else None)
                self.tray.show()
            self.utimer = QTimer(self); self.utimer.timeout.connect(self.check_update); self.utimer.start(30 * 60 * 1000)
            QTimer.singleShot(3000, self.check_update)
            try: self.ver.setText("Version " + au.current_version())
            except Exception: pass
            self.timer = QTimer(self); self.timer.timeout.connect(self.tick)
            self.timer.start(int(max(0.5, self.cfg["poll_seconds"]) * 1000))
            self.tick()

        # ---- window behaviour ----
        def show_window(self):
            self.showNormal(); self.raise_(); self.activateWindow()
        def toggle_window(self):
            self.hide() if self.isVisible() and not self.isMinimized() else self.show_window()
        def closeEvent(self, e):
            if self.tray and not self.quitting:
                e.ignore(); self.hide()          # close = hide to the tray
            else:
                e.accept()
        def quit(self):
            self.quitting = True
            if self.tray: self.tray.hide()
            QApplication.quit()

        # ---- settings ----
        def on_auto(self, v):
            self.cfg["auto_switch"] = bool(v); au.save_config(self.cfg)
            if self.tray: self.a_auto.blockSignals(True); self.a_auto.setChecked(bool(v)); self.a_auto.blockSignals(False)
        def on_delays(self, _v):
            self.cfg["headset_on_delay"], self.cfg["headset_off_delay"] = self.on_d.value(), self.off_d.value()
            self.auto.on_delay, self.auto.off_delay = self.on_d.value(), self.off_d.value()
            au.save_config(self.cfg)

        # ---- updates ----
        def check_update(self):
            if self.updating: return
            def work(): return au.updates_behind()
            def done(n):
                self.behind = n
                self.upd.setText("Update (%d new)" % n if n else "Up to date - check again")
                self.upd.setStyleSheet("background:#2a8a4a" if n else "")
                if n and self.tray: self.tray.setToolTip("Audio Switcher: update available")
            self.run_job(work, done)

        def on_update_click(self):
            if self.updating: return
            if not self.behind:
                self.upd.setText("Checking..."); self.check_update(); return
            self.updating = True; self.upd.setEnabled(False); self.upd.setText("Updating...")
            def work(): return au.apply_update(lambda m: None)
            def done(v):
                self.ver.setText("Version " + v); self.upd.setText("Restarting...")
                QTimer.singleShot(600, self.restart)
            def fail(msg):
                self.updating = False; self.upd.setEnabled(True); self.upd.setText("Update failed - retry")
                self.note.setText(msg.splitlines()[0])
            j = Job(work); self.jobs.append(j)
            j.s.done.connect(done); j.s.failed.connect(fail); self.pool.start(j)

        def restart(self):
            import os
            self.quitting = True
            if self.tray: self.tray.hide()
            os.execv(sys.executable, [sys.executable, "-m", "logi_control", "audio", "gui"])

        # ---- work ----
        def run_job(self, fn, done):
            j = Job(fn); self.jobs.append(j)
            def fin(r, j=j):
                try: done(r)
                finally:
                    if j in self.jobs: self.jobs.remove(j)
            def fail(msg, j=j):
                self.note.setText(msg.splitlines()[0])
                if j in self.jobs: self.jobs.remove(j)
            j.s.done.connect(fin); j.s.failed.connect(fail); self.pool.start(j)

        def tick(self):
            if self.busy: return
            self.busy = True
            def work():
                sinks = au.list_sinks(); cur = au.default_sink()
                hs, sp = au.find_devices(sinks, self.cfg)
                state, detail = au.query_power()
                return cur, hs, sp, state, detail
            self.run_job(work, self.on_state)

        def on_state(self, r):
            import time
            self.busy = False
            self.current, self.hs, self.sp, state, detail = r
            self.power.setText("Headset: " + detail)
            on_hs = self.hs is not None and self.current == self.hs["name"]
            on_sp = self.sp is not None and self.current == self.sp["name"]
            kind = "headset" if on_hs else "speakers" if on_sp else "other"
            cur_desc = next((d["description"] for d in (self.hs, self.sp) if d and d["name"] == self.current), self.current)
            self.now.setText("Headset" if on_hs else "Speakers" if on_sp else "Other output")
            self.now.setStyleSheet("color:%s" % (HS_COL if on_hs else SP_COL if on_sp else OTHER_COL).name())
            self.dev.setText(cur_desc)
            target = au.choose_target(self.current, self.hs, self.sp)
            self.btn.setEnabled(target is not None and target["name"] != self.current)
            if target is not None:
                tk = "headset" if (self.hs and target["name"] == self.hs["name"]) else "speakers"
                self.btn.setText("Switch to " + tk)
            ic = icon_for(kind)
            self.setWindowIcon(ic)
            if self.tray: self.tray.setIcon(ic); self.tray.setToolTip("Audio: " + self.now.text())
            if self.cfg["auto_switch"]:
                act = self.auto.feed(state, time.monotonic())
                if act:
                    tgt = self.hs if act == "on" else self.sp
                    if tgt is not None: self.do_switch(tgt)

        def do_switch(self, target):
            def work():
                au.set_default_sink(target["name"])
                return target
            def done(t):
                is_hs = self.hs is not None and t["name"] == self.hs["name"]
                au.play_cue(au.resolve_cue(self.cfg["headset_sound"] if is_hs else self.cfg["speaker_sound"], "headset" if is_hs else "speakers"))
                self.tick()
            self.run_job(work, done)

        def switch_now(self):
            tgt = au.choose_target(self.current, self.hs, self.sp)
            if tgt is not None: self.do_switch(tgt)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Audio Switcher")
    w = Window()
    if not (start_in_tray and w.tray):
        w.show()
    return app.exec()
