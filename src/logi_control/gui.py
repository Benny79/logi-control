"""logi-control window (PySide6): devices, lighting, scenes, headset. Run: python -m logi_control gui"""
import subprocess, sys, traceback


POLL_MS = 20000      # how often the open window re-reads the devices (ms)


def _need_qt():
    try:
        import PySide6  # noqa: F401
    except ImportError:
        print("[setup] Installing PySide6 (one time, ~200 MB)...", flush=True)
        cmd = [sys.executable, "-m", "pip", "install", "-q", "PySide6"]
        if sys.platform != "win32" and sys.prefix == sys.base_prefix: cmd.insert(5, "--break-system-packages")
        subprocess.check_call(cmd)


def main(start_in_tray=False):
    _need_qt()
    from PySide6.QtCore import Qt, QObject, QRunnable, QThreadPool, Signal, QTimer
    from PySide6.QtGui import QColor, QPainter, QPen, QFont
    from PySide6.QtCore import QRectF
    from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                                   QPushButton, QSlider, QSpinBox, QComboBox, QColorDialog, QListWidget, QProgressBar,
                                   QPlainTextEdit, QGroupBox, QCheckBox, QLineEdit, QMessageBox)
    from . import features as fx, lighting as lt, scenes as sc, headset as hs
    from .cli import status as read_status
    from .keyboard_layout import KEYS, NAME_OF
    from .hidpp import open_devices
    from .audio_gui import AudioPanel, UpdateBar, Tray, Work

    class Sig(QObject):
        done = Signal(object); failed = Signal(str); log = Signal(str)

    class Job(QRunnable):
        def __init__(self, fn):
            super().__init__(); self.fn = fn; self.s = Sig()
        def run(self):
            try: self.s.done.emit(self.fn(self.s.log.emit))
            except Exception as e:
                self.s.failed.emit(f"{e}")
                self.s.log.emit(traceback.format_exc(limit=2))


    class KeyboardWidget(QWidget):
        """Clickable picture of the G915. colors = {key_id: (r,g,b)}, selected = set of key ids."""
        changed = Signal()
        clicked = Signal(int)
        BOUNDS = (-1.9, -1.3, 22.7, 6.6)
        def __init__(self):
            super().__init__(); self.colors = {}; self.selected = set(); self.setMinimumSize(720, 250); self.setMouseTracking(False)
        def _scale(self):
            x0, y0, x1, y1 = self.BOUNDS
            u = min((self.width() - 8) / (x1 - x0), (self.height() - 8) / (y1 - y0))
            return u, 4 - x0 * u, 4 - y0 * u
        def _rect(self, k):
            _n, _i, x, y, w, h = k; u, ox, oy = self._scale(); g = 0.06
            return QRectF(ox + (x + g) * u, oy + (y + g) * u, (w - 2 * g) * u, (h - 2 * g) * u)
        def paintEvent(self, _e):
            p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); u, _ox, _oy = self._scale()
            f = QFont(); f.setPixelSize(max(7, int(u * 0.28))); p.setFont(f)
            for k in KEYS:
                r = self._rect(k); rgb = self.colors.get(k[1]); sel = k[1] in self.selected
                col = QColor(*rgb) if rgb else QColor(45, 45, 50)
                p.setBrush(col); p.setPen(QPen(QColor(255, 215, 0) if sel else QColor(110, 110, 120), 3 if sel else 1))
                p.drawRoundedRect(r, 4, 4)
                p.setPen(QColor("black") if col.lightness() > 128 else QColor("white"))
                p.drawText(r, Qt.AlignCenter, k[0])
        def _hit(self, pos):
            for k in KEYS:
                if self._rect(k).contains(pos): return k[1]
            return None
        def mousePressEvent(self, e):
            kid = self._hit(e.position())
            if kid is None: return
            if e.modifiers() & Qt.ControlModifier: self.selected ^= {kid}
            else: self.selected = {kid}
            self.update(); self.changed.emit(); self.clicked.emit(kid)
        def mouseMoveEvent(self, e):
            if e.buttons() & Qt.LeftButton:
                kid = self._hit(e.position())
                if kid is not None and kid not in self.selected:
                    self.selected.add(kid); self.update(); self.changed.emit(); self.clicked.emit(kid)

    class Win(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("logi-control"); self.resize(960, 780)
            self.pool = QThreadPool(); self.pool.setMaxThreadCount(1)   # one device operation at a time
            self.devices = []; self.jobs = []; self.busy = 0; self.color = QColor(0, 120, 255)
            root = QWidget(); v = QVBoxLayout(root); self.setCentralWidget(root)
            self.tabs = QTabWidget(); v.addWidget(self.tabs, 1)
            self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(110); v.addWidget(self.log)
            row = QHBoxLayout(); self.status = QLabel("Starting..."); self.bar = QProgressBar(); self.bar.setMaximumHeight(14)
            self.bar.setRange(0, 1); self.bar.setValue(0); self.bar.setTextVisible(False)
            row.addWidget(self.status, 1); row.addWidget(self.bar, 1); v.addLayout(row)
            self._devices_tab(); self._light_tab(); self._scenes_tab(); self._headset_tab()
            # audio switcher tab (its watcher keeps running while the window is hidden in the tray)
            self.awork = Work(); self.audio = AudioPanel(self.awork); self.tabs.addTab(self.audio, "Audio")
            self.upbar = UpdateBar(self.awork, ["gui"], before_restart=lambda: setattr(self.tray, "quitting", True)); v.addWidget(self.upbar)
            self.tray = Tray(self, self.audio, "logi-control", style="g")
            self._scanned = False           # device scan waits until the window is first shown (tray start stays quiet)
            self._polling = False
            self.poll_timer = QTimer(self); self.poll_timer.timeout.connect(self.poll); self.poll_timer.start(POLL_MS)

        def showEvent(self, e):
            super().showEvent(e)
            if not self._scanned:
                self._scanned = True; QTimer.singleShot(100, lambda: self.scan(full=False))
        def closeEvent(self, e): self.tray.handle_close(e)

        # ---- plumbing ----
        def run(self, label, fn, then=None):
            self.busy += 1; self.bar.setRange(0, 0); self.status.setText(label + "...")
            self.say(label + "...")
            j = Job(fn); self.jobs.append(j)      # keep a reference so its signals aren't garbage-collected
            j.s.log.connect(self.say)
            def fin():
                self.busy -= 1
                if j in self.jobs: self.jobs.remove(j)
                if not self.busy: self.bar.setRange(0, 1); self.bar.setValue(1)
            def ok(r):
                fin(); self.status.setText(label + ": done"); self.say(label + ": done")
                if then: then(r)
            def bad(m):
                fin(); self.status.setText(label + ": FAILED"); self.say(label + ": FAILED - " + m)
            j.s.done.connect(ok); j.s.failed.connect(bad); self.pool.start(j)
        def say(self, m):
            self.log.appendPlainText(m)
            try:
                import os, time
                d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "logs"); os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, "gui.log"), "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M:%S ") + m + "\n")
            except OSError:
                pass
        def dev(self, needle): return next((d for d in self.devices if needle in d.name), None)

        def scan(self, full=True):
            if full is not True: full = False       # Qt's clicked(bool) passes a bool; the startup call passes False
            def work(log):
                if full:
                    log("Tip: tap a key on the keyboard and move the mouse now - sleeping devices don't answer.")
                for c in getattr(self, "channels", []):
                    try: c.close()
                    except Exception: pass
                devs, self.channels = open_devices(log, fast=not full)
                self.devices = devs
                return read_status(devs)
            self.run("Scanning devices (10-30 s)" if full else "Connecting to devices", work, self.show_status)

        def poll(self):
            """Quietly re-read battery / DPI / polling rate so the window never shows stale numbers."""
            if self._polling or self.busy or not self.devices or not self.isVisible():
                return
            self._polling = True
            j = Job(lambda log: read_status(self.devices)); self.jobs.append(j)
            def fin():
                self._polling = False
                if j in self.jobs: self.jobs.remove(j)
            def ok(st):
                fin(); self.show_status(st, quiet=True)
            j.s.done.connect(ok); j.s.failed.connect(lambda m: fin())     # failures stay silent; next poll retries
            self.pool.start(j)
        def refresh_now(self):
            """Read back from the devices (used after a Set so the box shows what the device really has)."""
            self._polling = False; self.poll()

        # ---- devices ----
        def _devices_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Devices")
            self.info = QLabel("Scanning..."); self.info.setTextInteractionFlags(Qt.TextSelectableByMouse); l.addWidget(self.info)
            g = QGroupBox("Mouse (G502)"); gl = QGridLayout(g)
            self.dpi = QSpinBox(); self.dpi.setRange(100, 25600); self.dpi.setSingleStep(50)
            b = QPushButton("Set DPI"); b.clicked.connect(self.set_dpi)
            self.rate = QComboBox(); b2 = QPushButton("Set polling"); b2.clicked.connect(self.set_rate)
            gl.addWidget(QLabel("DPI"), 0, 0); gl.addWidget(self.dpi, 0, 1); gl.addWidget(b, 0, 2)
            gl.addWidget(QLabel("Polling interval"), 1, 0); gl.addWidget(self.rate, 1, 1); gl.addWidget(b2, 1, 2)
            l.addWidget(g)
            r = QPushButton("Rescan devices"); r.clicked.connect(lambda: self.scan(full=True)); l.addWidget(r); l.addStretch(1)
        def show_status(self, st, quiet=False):
            lines = []
            for d in st:
                bits = [d["name"]]
                if "battery" in d and "estimated_percent" in d["battery"]: bits.append(f"battery ~{d['battery']['estimated_percent']}%")
                if "dpi" in d and "current" in d["dpi"]: bits.append(f"{d['dpi']['current']} DPI")
                if "report_rate" in d and "current_hz" in d["report_rate"]: bits.append(f"{d['report_rate']['current_hz']} Hz")
                lines.append("  -  ".join(bits))
                if "G502" in d["name"]:
                    if "dpi" in d and "current" in d["dpi"]:
                        rg = d["dpi"].get("range")
                        if rg: self.dpi.setRange(rg["min"], rg["max"]); self.dpi.setSingleStep(rg["step"])
                        if not (quiet and self.dpi.hasFocus()):          # don't fight the user while they type
                            self.dpi.setValue(d["dpi"]["current"])
                    if "report_rate" in d and "supported_ms" in d["report_rate"]:
                        if not (quiet and (self.rate.hasFocus() or self.rate.view().isVisible())):
                            sup = d["report_rate"]["supported_ms"]
                            if [self.rate.itemData(i) for i in range(self.rate.count())] != sup:
                                self.rate.clear()
                                for ms in sup: self.rate.addItem(f"{ms} ms ({round(1000/ms)} Hz)", ms)
                            self.rate.setCurrentIndex(max(0, self.rate.findData(d["report_rate"]["current_ms"])))
            missing = [n for n in ("G502", "G915") if not any(n in d["name"] for d in st)]
            if missing:
                lines.append("")
                lines.append("NOT FOUND: " + ", ".join(missing) + "  -> tap a key / move the mouse to wake it, then click Rescan devices.")
            self.info.setText("\n".join(lines) or "No devices found - wake the keyboard and mouse, then click Rescan devices.")
        def set_dpi(self):
            d = self.dev("G502"); val = self.dpi.value()
            if d: self.run(f"Setting DPI {val}", lambda log: fx.set_dpi(d, val), lambda _r: self.refresh_now())
        def set_rate(self):
            d = self.dev("G502"); ms = self.rate.currentData()
            if d and ms: self.run(f"Setting polling {ms} ms", lambda log: fx.set_report_rate(d, ms), lambda _r: self.refresh_now())

        # ---- lighting ----
        def _light_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Lighting")
            row = QHBoxLayout(); self.target = QComboBox(); self.target.addItems(["Keyboard + mouse", "Keyboard", "Mouse"])
            self.swatch = QPushButton("Pick colour"); self.swatch.clicked.connect(self.pick); self._paint()
            row.addWidget(QLabel("Apply to")); row.addWidget(self.target); row.addWidget(self.swatch); l.addLayout(row)
            row = QHBoxLayout()
            for text, fn in (("Apply colour", self.apply_color), ("Lights off", self.apply_off), ("Give keyboard back to its memory", self.release)):
                b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
            l.addLayout(row)
            g = QGroupBox("Per-key colours (keyboard)"); gl = QVBoxLayout(g)
            self.kb = KeyboardWidget(); gl.addWidget(self.kb, 1)
            self.kb.changed.connect(self.kb_selection); self.kb.clicked.connect(self.kb_clicked)
            self.kb_label = QLabel("Click a key (Ctrl+click adds, drag selects several). Keys you haven't coloured stay dark.")
            self.kb_label.setWordWrap(True); self.kb_label.setMinimumWidth(100)    # long text must never widen the window
            gl.addWidget(self.kb_label)
            row = QHBoxLayout()
            self.paint_on_click = QCheckBox("Click paints with the colour"); self.paint_on_click.setChecked(True)
            self.live = QCheckBox("Send to keyboard as I go"); self.live.setChecked(True)
            row.addWidget(self.paint_on_click); row.addWidget(self.live); row.addStretch(1); gl.addLayout(row)
            row = QHBoxLayout()
            for text, fn in (("Paint selected", self.kb_paint), ("Clear selected", self.kb_clear), ("Select all", self.kb_all),
                             ("Select none", self.kb_none), ("Fill all with colour", self.kb_fill), ("Light only selected", self.kb_test),
                             ("Send to keyboard", self.kb_send)):
                b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
            gl.addLayout(row)
            row = QHBoxLayout(); self.kb_name = QLineEdit(); self.kb_name.setPlaceholderText("scene name")
            b = QPushButton("Save keyboard as scene"); b.clicked.connect(self.kb_save)
            row.addWidget(self.kb_name); row.addWidget(b); gl.addLayout(row)
            l.addWidget(g, 1)
            self.kb_timer = QTimer(self); self.kb_timer.setSingleShot(True); self.kb_timer.timeout.connect(self.kb_send)
        def rgb(self): return (self.color.red(), self.color.green(), self.color.blue())
        def kb_selection(self):
            names = [NAME_OF[i] for i in sorted(self.kb.selected)]
            if len(names) > 12: txt = f"{len(names)} keys ({', '.join(names[:12])}, ...)"
            else: txt = ", ".join(names) if names else "none"
            self.kb_label.setText("Selected: " + txt + "   (Ctrl+click adds, drag selects several)")
        def kb_clicked(self, kid):
            if self.paint_on_click.isChecked(): self.kb.colors[kid] = self.rgb(); self.kb.update(); self.kb_live()
        def kb_live(self):
            if self.live.isChecked(): self.kb_timer.start(250)
        def kb_paint(self):
            for k in self.kb.selected: self.kb.colors[k] = self.rgb()
            self.kb.update(); self.kb_live()
        def kb_clear(self):
            for k in self.kb.selected: self.kb.colors.pop(k, None)
            self.kb.update(); self.kb_live()
        def kb_all(self): self.kb.selected = {k[1] for k in KEYS}; self.kb.update(); self.kb_selection()
        def kb_none(self): self.kb.selected = set(); self.kb.update(); self.kb_selection()
        def kb_fill(self):
            self.kb.colors = {k[1]: self.rgb() for k in KEYS}; self.kb.update(); self.kb_live()
        def kb_send(self, colors=None):
            cols = dict(colors) if isinstance(colors, dict) else dict(self.kb.colors)
            def work(log):
                d = self.dev("G915")
                if d is None: raise RuntimeError("keyboard not found (rescan on the Devices tab)")
                lt.host_mode(d); lt.set_frame(d, cols)
            self.run("Sending keyboard colours", work)
        def kb_test(self):
            self.kb_send({k: (255, 255, 255) for k in self.kb.selected})
        def kb_save(self):
            n = self.kb_name.text().strip().replace(" ", "-")
            if not n: return
            sc.save_scene(n, {"keyboard": {"keys": {str(k): list(v) for k, v in self.kb.colors.items()}, "base": [0, 0, 0]}})
            self.kb_name.clear(); self.reload_scenes(); self.say(f"Saved scene {n}")
        def _paint(self):
            self.swatch.setStyleSheet(f"background:{self.color.name()}; color:{'black' if self.color.lightness() > 128 else 'white'}; padding:6px")
            self.swatch.setText("Colour " + self.color.name())
        def pick(self):
            c = QColorDialog.getColor(self.color, self, "Colour")
            if c.isValid(): self.color = c; self._paint()
        def targets(self):
            t = self.target.currentText()
            return (t != "Mouse", t != "Keyboard")
        def apply_color(self):
            r, g, b = self.color.red(), self.color.green(), self.color.blue(); kb, ms = self.targets()
            def work(log):
                scene = {}
                if kb: scene["keyboard"] = {"rgb": [r, g, b]}
                if ms: scene["mouse"] = {"rgb": [r, g, b]}
                sc.apply(scene, self.dev("G915"), self.dev("G502"), log)
            self.run("Setting lights", work)
        def apply_off(self):
            kb, ms = self.targets()
            def work(log):
                scene = {}
                if kb: scene["keyboard"] = {"off": True}
                if ms: scene["mouse"] = {"off": True}
                sc.apply(scene, self.dev("G915"), self.dev("G502"), log)
            self.run("Lights off", work)
        def release(self):
            d = self.dev("G915")
            if d: self.run("Releasing keyboard", lambda log: lt.release(d))

        # ---- scenes ----
        def _scenes_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Scenes")
            self.scenes = QListWidget(); l.addWidget(self.scenes, 1); self.reload_scenes()
            row = QHBoxLayout(); b = QPushButton("Apply selected scene"); b.clicked.connect(self.apply_scene); row.addWidget(b)
            self.sname = QLineEdit(); self.sname.setPlaceholderText("name for a new scene")
            b2 = QPushButton("Save current colour as scene"); b2.clicked.connect(self.save_scene)
            row.addWidget(self.sname); row.addWidget(b2); l.addLayout(row)
        def reload_scenes(self):
            self.scenes.clear(); self.scene_data = sc.list_scenes()
            for n in self.scene_data: self.scenes.addItem(n)
        def apply_scene(self):
            it = self.scenes.currentItem()
            if not it: return
            s = self.scene_data[it.text()]
            self.run(f"Applying scene {it.text()}", lambda log: sc.apply(s, self.dev("G915"), self.dev("G502"), log))
        def save_scene(self):
            n = self.sname.text().strip().replace(" ", "-")
            if not n: return
            rgb = [self.color.red(), self.color.green(), self.color.blue()]
            sc.save_scene(n, {"keyboard": {"rgb": rgb}, "mouse": {"rgb": rgb}}); self.sname.clear(); self.reload_scenes()

        # ---- headset ----
        def _headset_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Headset")
            g = QGroupBox("Sidetone"); gl = QHBoxLayout(g)
            self.side = QSlider(Qt.Horizontal); self.side.setRange(0, 100); self.side.setValue(0); self.sl = QLabel("0")
            self.side.valueChanged.connect(lambda v: self.sl.setText(str(v))); self.side.sliderReleased.connect(self.send_side)
            gl.addWidget(self.side, 1); gl.addWidget(self.sl); l.addWidget(g)
            g = QGroupBox("Equaliser (dB)"); gl = QGridLayout(g); self.eqs = []
            for i, hz in enumerate((80, 240, 750, 2200, 6600)):
                s = QSlider(Qt.Vertical); s.setRange(-12, 12); s.setValue(0); s.setMinimumHeight(180)
                lab = QLabel("0"); s.valueChanged.connect(lambda v, lab=lab: lab.setText(f"{v:+d}"))
                s.sliderReleased.connect(self.maybe_send_eq)
                gl.addWidget(lab, 0, i, Qt.AlignHCenter); gl.addWidget(s, 1, i, Qt.AlignHCenter); gl.addWidget(QLabel(f"{hz} Hz"), 2, i, Qt.AlignHCenter)
                self.eqs.append(s)
            l.addWidget(g)
            row = QHBoxLayout()
            for name in hs.eq_names():
                b = QPushButton(name); b.clicked.connect(lambda _=False, n=name: self.preset(n)); row.addWidget(b)
            self.auto = QCheckBox("Send when I let go of a slider"); self.auto.setChecked(True); row.addWidget(self.auto)
            b = QPushButton("Send EQ"); b.clicked.connect(self.send_eq); row.addWidget(b); l.addLayout(row); l.addStretch(1)
        def send_side(self):
            v = self.side.value(); self.run(f"Sidetone {v}", lambda log: hs.set_sidetone(v, log))
        def preset(self, name):
            for s, g in zip(self.eqs, hs.parse_eq(name)): s.setValue(g)
            self.send_eq()
        def maybe_send_eq(self):
            if self.auto.isChecked(): self.send_eq()
        def send_eq(self):
            g = " ".join(str(s.value()) for s in self.eqs); self.run(f"EQ {g}", lambda log: hs.set_eq(g, log))

    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    w = Win()
    if not (start_in_tray and w.tray.available):
        w.show()
    return app.exec()
