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
    from PySide6.QtGui import QColor, QPainter, QPen, QFont, QPalette
    from PySide6.QtCore import QRectF, QPointF, QSocketNotifier, QUrl
    from PySide6.QtGui import QDesktopServices, QPainterPath
    from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                                   QPushButton, QSlider, QSpinBox, QComboBox, QColorDialog, QListWidget, QProgressBar,
                                   QPlainTextEdit, QGroupBox, QCheckBox, QLineEdit, QMessageBox, QInputDialog, QListWidgetItem)
    from . import features as fx, lighting as lt, scenes as sc, headset as hs
    from .cli import status as read_status
    from .keyboard_layout import KEYS, NAME_OF
    from .hidpp import open_devices
    from . import themes, gamepad as gp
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

    class PadWidget(QWidget):
        """Live picture of an Xbox-style pad: sticks, triggers, d-pad and buttons. reader = gamepad.Reader or None."""
        LIT = QColor(31, 209, 122); DARK = QColor(45, 45, 50); EDGE = QColor(110, 110, 120)
        FACE = {"A": QColor(96, 176, 66), "B": QColor(214, 64, 52), "X": QColor(56, 120, 214), "Y": QColor(232, 186, 48)}
        def __init__(self):
            super().__init__(); self.reader = None; self.setMinimumSize(620, 300)
        def _btn(self, p, r, name, round_=True):
            on = bool(self.reader and self.reader.buttons.get(name))
            col = (self.FACE.get(name, self.LIT) if on else self.DARK)
            p.setBrush(col); p.setPen(QPen(self.FACE.get(name, self.EDGE), 2))
            p.drawEllipse(r) if round_ else p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor("black") if on else QColor("white")); p.drawText(r, Qt.AlignCenter, name)
        def _stick(self, p, cx, cy, rad, xa, ya, click):
            p.setBrush(self.DARK); p.setPen(QPen(self.EDGE, 2)); p.drawEllipse(QPointF(cx, cy), rad, rad)
            x = self.reader.norm(xa) if self.reader else 0; y = self.reader.norm(ya) if self.reader else 0
            on = bool(self.reader and self.reader.buttons.get(click))
            p.setBrush(self.LIT if on else QColor(150, 150, 160)); p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx + x * rad * 0.75, cy + y * rad * 0.75), rad * 0.28, rad * 0.28)
            p.setPen(QColor("white")); p.drawText(QRectF(cx - rad, cy + rad + 2, rad * 2, 18), Qt.AlignCenter, f"{click}  {x:+.2f} {y:+.2f}")
        def _trigger(self, p, r, axis):
            """Horizontal bar above the bumper; fills left to right as the trigger is pulled."""
            v = self.reader.norm(axis) if self.reader else 0
            p.setBrush(self.DARK); p.setPen(QPen(self.EDGE, 2)); p.drawRoundedRect(r, 6, 6)
            if v > 0:
                p.setBrush(self.LIT); p.setPen(Qt.NoPen); p.drawRoundedRect(QRectF(r.x(), r.y(), r.width() * v, r.height()), 6, 6)
            p.setPen(QColor("black") if v > 0.5 else QColor("white")); p.drawText(r, Qt.AlignCenter, f"{axis} {v:.0%}")
        @staticmethod
        def _body():
            """Xbox-style outline: wide top, two grips, a curved gap between them (drawn in a 620 x 300 box, centre x = 310)."""
            b = QPainterPath(); b.moveTo(150, 52)
            b.cubicTo(250, 40, 370, 40, 470, 52)                                  # top edge
            b.cubicTo(540, 58, 575, 110, 585, 170)                                # right shoulder
            b.cubicTo(598, 240, 590, 290, 545, 300)                               # right grip
            b.cubicTo(505, 308, 480, 290, 455, 265)
            b.cubicTo(420, 265, 200, 265, 165, 265)                               # gap between the grips
            b.cubicTo(140, 290, 115, 308, 75, 300)                                # left grip
            b.cubicTo(30, 290, 22, 240, 35, 170)
            b.cubicTo(45, 110, 80, 58, 150, 52)                                   # left shoulder
            b.closeSubpath(); return b
        def paintEvent(self, _e):
            p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
            s = min(self.width() / 640, self.height() / 320)
            p.translate((self.width() - 640 * s) / 2, (self.height() - 320 * s) / 2); p.scale(s, s); p.translate(10, 10)
            f = QFont(); f.setPixelSize(12); f.setBold(True); p.setFont(f)
            p.setBrush(QColor(22, 22, 26)); p.setPen(Qt.NoPen); p.drawRoundedRect(QRectF(-10, -10, 640, 320), 12, 12)   # own backdrop: readable on light themes
            self._trigger(p, QRectF(95, -4, 110, 20), "LT"); self._trigger(p, QRectF(415, -4, 110, 20), "RT")
            self._btn(p, QRectF(95, 22, 110, 22), "LB", False); self._btn(p, QRectF(415, 22, 110, 22), "RB", False)
            p.setBrush(QColor(34, 34, 40)); p.setPen(QPen(self.EDGE, 2)); p.drawPath(self._body())
            # Xbox layout: left stick high, d-pad low; face buttons high, right stick low
            self._stick(p, 155, 122, 40, "LX", "LY", "LS"); self._stick(p, 385, 190, 40, "RX", "RY", "RS")
            hx = self.reader.norm("HatX") if self.reader else 0; hy = self.reader.norm("HatY") if self.reader else 0
            for dx, dy, lab in ((0, -1, "^"), (0, 1, "v"), (-1, 0, "<"), (1, 0, ">")):
                on = (dx and round(hx) == dx) or (dy and round(hy) == dy)
                r = QRectF(250 + dx * 27 - 13, 192 + dy * 27 - 13, 26, 26)
                p.setBrush(self.LIT if on else self.DARK); p.setPen(QPen(self.EDGE, 2)); p.drawRoundedRect(r, 4, 4)
                p.setPen(QColor("black") if on else QColor("white")); p.drawText(r, Qt.AlignCenter, lab)
            for name, x, y in (("Y", 455, 88), ("X", 420, 123), ("B", 490, 123), ("A", 455, 158)):
                self._btn(p, QRectF(x - 16, y - 16, 32, 32), name)
            self._btn(p, QRectF(310 - 20, 62, 40, 40), "Xbox")                     # round guide button, top centre
            self._btn(p, QRectF(264 - 22, 112, 44, 24), "View", False); self._btn(p, QRectF(356 - 22, 112, 44, 24), "Menu", False)
            self._btn(p, QRectF(310 - 22, 146, 44, 22), "Share", False)      # Series X|S pads; older pads just never light it
            if not self.reader:
                p.setPen(QColor(200, 200, 210)); p.drawText(QRectF(160, 272, 300, 20), Qt.AlignCenter, "No controller open")
            p.end()

    class Win(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setAttribute(Qt.WA_TranslucentBackground, True)     # set before the first show; never toggled afterwards
            self.setWindowTitle("logi-control"); self.resize(960, 780)
            self.pool = QThreadPool(); self.pool.setMaxThreadCount(1)   # one device operation at a time
            self.devices = []; self.jobs = []; self.busy = 0; self.color = QColor(0, 120, 255); self.mcolor = QColor(0, 120, 255); self.bcolor = QColor(0, 120, 255)
            root = QWidget(); root.setObjectName("root"); root.setAttribute(Qt.WA_StyledBackground, True)    # paints the theme background under everything
            v = QVBoxLayout(root); self.setCentralWidget(root)
            self.tabs = QTabWidget(); v.addWidget(self.tabs, 1)
            self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(110); v.addWidget(self.log)
            row = QHBoxLayout(); self.status = QLabel("Starting..."); self.bar = QProgressBar(); self.bar.setMaximumHeight(14)
            self.bar.setRange(0, 1); self.bar.setValue(0); self.bar.setTextVisible(False)
            row.addWidget(self.status, 1); row.addWidget(self.bar, 1); v.addLayout(row)
            self._keyboard_tab(); self._mouse_tab(); self._headset_tab(); self._scenes_tab(); self._controller_tab()
            # audio switcher tab (its watcher keeps running while the window is hidden in the tray)
            self.awork = Work(); self.audio = AudioPanel(self.awork); self.tabs.addTab(self.audio, "Audio")
            self._settings_tab()
            self.upbar = UpdateBar(self.awork, ["gui"], before_restart=lambda: setattr(self.tray, "quitting", True)); v.addWidget(self.upbar)
            self.tray = Tray(self, self.audio, "logi-control", style="g")
            self._scanned = False           # device scan waits until the window is first shown (tray start stays quiet)
            self._polling = False
            self.poll_timer = QTimer(self); self.poll_timer.timeout.connect(self.poll); self.poll_timer.start(POLL_MS)

        def paintEvent(self, e):
            """System theme: keep the desktop's own widget style and just paint the window colour (with the chosen opacity) behind it."""
            if getattr(self, "_native", False):
                p = QPainter(self); c = QColor(self.palette().color(QPalette.Window)); c.setAlpha(round(self._opacity * 2.55))
                p.setCompositionMode(QPainter.CompositionMode_Source); p.fillRect(self.rect(), c); p.end()
            else:
                super().paintEvent(e)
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

        # ---- colour pickers (one colour per device, plus one for the combo scenes) ----
        def _swatch(self, attr):
            b = QPushButton(); b.clicked.connect(lambda: self._pick(attr, b)); self._paint(attr, b); return b
        def _paint(self, attr, b):
            c = getattr(self, attr)
            b.setStyleSheet(f"background:{c.name()}; color:{'black' if c.lightness() > 128 else 'white'}; padding:6px")
            b.setText("Colour " + c.name())
        def _pick(self, attr, b):
            c = QColorDialog.getColor(getattr(self, attr), self, "Colour")
            if c.isValid(): setattr(self, attr, c); self._paint(attr, b)
        def rgb(self): return (self.color.red(), self.color.green(), self.color.blue())
        @staticmethod
        def _rgb(c): return [c.red(), c.green(), c.blue()]

        # ---- keyboard tab ----
        def _keyboard_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Keyboard")
            self.kb_info = QLabel("Keyboard: scanning..."); l.addWidget(self.kb_info)
            row = QHBoxLayout(); self.swatch = self._swatch("color"); row.addWidget(QLabel("Colour")); row.addWidget(self.swatch, 1); l.addLayout(row)
            row = QHBoxLayout()
            for text, fn in (("Apply colour", self.apply_color), ("Lights off", self.apply_off), ("Give keyboard back to its memory", self.release)):
                b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
            l.addLayout(row)
            g = QGroupBox("Per-key colours"); gl = QVBoxLayout(g)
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
            self.kb_note = QLabel(); self.kb_note.setStyleSheet("color:#9aa"); self.kb_note.setWordWrap(True); self.kb_note.setMinimumWidth(100)
            l.addWidget(self.kb_note)
            from . import state; self.state = state; self._kb_seen = None
            self.sync_preview(force=True)
            self.sync_timer = QTimer(self); self.sync_timer.timeout.connect(self.sync_preview); self.sync_timer.start(1500)
        def sync_preview(self, force=False):
            """Show what the keyboard is displaying. The keyboard cannot be read back, so this is the last colours logi-control sent."""
            t = self.state.mtime()
            if not force and t == self._kb_seen: return
            self._kb_seen = t
            cols = self.state.keyboard_colors([k[1] for k in KEYS])
            self.kb.colors = cols or {}; self.kb.update()
            self.kb_note.setText("Preview = the last colours sent from logi-control." if cols is not None else
                                 "Colours unknown (keyboard is on its own memory/effect, or nothing was sent from logi-control yet) - preview shows dark keys.")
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
                if d is None: raise RuntimeError("keyboard not found (Settings tab > Rescan devices)")
                lt.host_mode(d); lt.set_frame(d, cols)
            self.run("Sending keyboard colours", work)
        def kb_test(self):
            self.kb_send({k: (255, 255, 255) for k in self.kb.selected})
        def kb_save(self):
            n = self.kb_name.text().strip().replace(" ", "-")
            if not n: return
            sc.save_scene(n, {"keyboard": {"keys": {str(k): list(v) for k, v in self.kb.colors.items()}, "base": [0, 0, 0]}})
            self.kb_name.clear(); self.reload_scenes(); self.say(f"Saved scene {n}")
        def apply_color(self):
            rgb = self._rgb(self.color)
            self.run("Setting keyboard colour", lambda log: sc.apply({"keyboard": {"rgb": rgb}}, self.dev("G915"), None, log))
        def apply_off(self):
            self.run("Keyboard lights off", lambda log: sc.apply({"keyboard": {"off": True}}, self.dev("G915"), None, log))
        def release(self):
            d = self.dev("G915")
            if d: self.run("Releasing keyboard", lambda log: lt.release(d))

        # ---- mouse tab ----
        def _mouse_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Mouse")
            self.ms_info = QLabel("Mouse: scanning..."); l.addWidget(self.ms_info)
            g = QGroupBox("Sensor"); gl = QGridLayout(g)
            self.dpi = QSpinBox(); self.dpi.setRange(100, 25600); self.dpi.setSingleStep(50)
            b = QPushButton("Set DPI"); b.clicked.connect(self.set_dpi)
            self.rate = QComboBox(); b2 = QPushButton("Set polling"); b2.clicked.connect(self.set_rate)
            gl.addWidget(QLabel("DPI"), 0, 0); gl.addWidget(self.dpi, 0, 1); gl.addWidget(b, 0, 2)
            gl.addWidget(QLabel("Polling interval"), 1, 0); gl.addWidget(self.rate, 1, 1); gl.addWidget(b2, 1, 2)
            l.addWidget(g)
            g = QGroupBox("Lighting"); gl = QHBoxLayout(g)
            self.mswatch = self._swatch("mcolor"); gl.addWidget(self.mswatch, 1)
            for text, fn in (("Apply colour", self.apply_mouse_color), ("Lights off", self.apply_mouse_off), ("Save mouse as scene", self.mouse_save)):
                bb = QPushButton(text); bb.clicked.connect(fn); gl.addWidget(bb)
            l.addWidget(g); l.addStretch(1)
        def set_dpi(self):
            d = self.dev("G502"); val = self.dpi.value()
            if d: self.run(f"Setting DPI {val}", lambda log: fx.set_dpi(d, val), lambda _r: self.refresh_now())
        def set_rate(self):
            d = self.dev("G502"); ms = self.rate.currentData()
            if d and ms: self.run(f"Setting polling {ms} ms", lambda log: fx.set_report_rate(d, ms), lambda _r: self.refresh_now())
        def apply_mouse_color(self):
            rgb = self._rgb(self.mcolor)
            self.run("Setting mouse colour", lambda log: sc.apply({"mouse": {"rgb": rgb}}, None, self.dev("G502"), log))
        def apply_mouse_off(self):
            self.run("Mouse lights off", lambda log: sc.apply({"mouse": {"off": True}}, None, self.dev("G502"), log))
        def mouse_save(self):
            n, ok = QInputDialog.getText(self, "Save mouse as scene", "Scene name:")
            n = n.strip().replace(" ", "-")
            if ok and n:
                sc.save_scene(n, {"mouse": {"rgb": self._rgb(self.mcolor)}}); self.reload_scenes(); self.say(f"Saved scene {n}")

        # ---- scenes tab: saved scenes plus the settings that only make sense for both devices together ----
        def _scenes_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Scenes")
            self.scenes = QListWidget(); l.addWidget(self.scenes, 1); self.reload_scenes()
            row = QHBoxLayout(); b = QPushButton("Apply selected scene"); b.clicked.connect(self.apply_scene); row.addWidget(b)
            b = QPushButton("Delete selected scene"); b.clicked.connect(self.delete_scene); row.addWidget(b); l.addLayout(row)
            g = QGroupBox("Keyboard + mouse together"); gl = QHBoxLayout(g)
            self.bswatch = self._swatch("bcolor"); gl.addWidget(self.bswatch, 1)
            for text, fn in (("Apply to both", self.apply_both), ("Both lights off", self.off_both)):
                bb = QPushButton(text); bb.clicked.connect(fn); gl.addWidget(bb)
            self.sname = QLineEdit(); self.sname.setPlaceholderText("name for a new scene")
            b2 = QPushButton("Save as scene (both)"); b2.clicked.connect(self.save_scene)
            gl.addWidget(self.sname); gl.addWidget(b2); l.addWidget(g)
        def reload_scenes(self):
            self.scenes.clear(); self.scene_data = sc.list_scenes()
            for n, d in self.scene_data.items():
                tags = " + ".join(k for k in ("keyboard", "mouse") if k in d) or "empty"
                it = QListWidgetItem(f"{n}    [{tags}]"); it.setData(Qt.UserRole, n); self.scenes.addItem(it)
        def _scene_name(self):
            it = self.scenes.currentItem()
            return it.data(Qt.UserRole) if it else None
        def apply_scene(self):
            n = self._scene_name()
            if not n: return
            s = self.scene_data[n]
            self.run(f"Applying scene {n}", lambda log: sc.apply(s, self.dev("G915"), self.dev("G502"), log))
        def delete_scene(self):
            n = self._scene_name()
            if not n: return
            if QMessageBox.question(self, "Delete scene", f"Delete scene '{n}'?") == QMessageBox.Yes:
                try:
                    import os
                    os.remove(os.path.join(sc.DIR, n + ".json"))
                except OSError as e:
                    self.say(f"Could not delete {n}: {e}")
                self.reload_scenes()
        def apply_both(self):
            rgb = self._rgb(self.bcolor)
            self.run("Setting both lights", lambda log: sc.apply({"keyboard": {"rgb": rgb}, "mouse": {"rgb": rgb}}, self.dev("G915"), self.dev("G502"), log))
        def off_both(self):
            self.run("Both lights off", lambda log: sc.apply({"keyboard": {"off": True}, "mouse": {"off": True}}, self.dev("G915"), self.dev("G502"), log))
        def save_scene(self):
            n = self.sname.text().strip().replace(" ", "-")
            if not n: return
            rgb = self._rgb(self.bcolor)
            sc.save_scene(n, {"keyboard": {"rgb": rgb}, "mouse": {"rgb": rgb}}); self.sname.clear(); self.reload_scenes()

        # ---- controller tab: Xbox-style pads (status, live input test, read-only diagnostic) ----
        def _controller_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.ctl_tab = w; self.tabs.addTab(w, "Controller")
            g = QGroupBox("Connected controllers"); gl = QVBoxLayout(g)
            row = QHBoxLayout(); self.pad_box = QComboBox(); self.pad_box.currentIndexChanged.connect(self.pad_open)
            row.addWidget(self.pad_box, 1)
            b = QPushButton("Refresh"); b.clicked.connect(self.pad_refresh); row.addWidget(b); gl.addLayout(row)
            self.pad_info = QLabel(""); self.pad_info.setTextInteractionFlags(Qt.TextSelectableByMouse); self.pad_info.setWordWrap(True)
            gl.addWidget(self.pad_info); l.addWidget(g)
            g = QGroupBox("Live test - press buttons and move the sticks"); gl = QVBoxLayout(g)
            self.pad_view = PadWidget(); gl.addWidget(self.pad_view); l.addWidget(g, 1)
            row = QHBoxLayout()
            b = QPushButton("Run diagnostic"); b.clicked.connect(self.pad_diag); b.setEnabled(gp.supported()); row.addWidget(b)
            b = QPushButton("Open diagnostic log"); b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(gp.DIAG_LOG)))
            row.addWidget(b); row.addStretch(1); l.addLayout(row)
            self.pads = []; self.pad_reader = None; self.pad_note = None
            self.pad_timer = QTimer(self); self.pad_timer.timeout.connect(self.pad_refresh)
            self.tabs.currentChanged.connect(self.pad_tab_changed)
        def pad_tab_changed(self, _i):
            """Only hold the controller open while its tab is showing; check for plug/unplug every 3 s meanwhile."""
            if self.tabs.currentWidget() is self.ctl_tab:
                self.pad_refresh(); self.pad_timer.start(3000)
            else:
                self.pad_timer.stop(); self.pad_close()
        def pad_refresh(self):
            pads = gp.find_pads()
            if [p["event"] for p in pads] != [p["event"] for p in self.pads]:
                self.pads = pads
                self.pad_box.blockSignals(True); self.pad_box.clear()
                for p in pads: self.pad_box.addItem(f"{p['name']}  ({p['usb_id']})", p["event"])
                if not pads: self.pad_box.addItem("No controller found")
                self.pad_box.blockSignals(False); self.pad_open()
            self.pad_show_info()
        def pad_show_info(self):
            i = self.pad_box.currentIndex(); lines = []
            if 0 <= i < len(self.pads):
                p = self.pads[i]
                lines.append(f"{p['maker']}  -  USB ID {p['usb_id']}  -  driver: {p['driver'] or 'unknown'}  -  {p['event']}, {p['js']}")
                lines.append("Input: reading live" if self.pad_reader else "Input: not readable")
            lines += gp.hints(self.pads)
            if self.pad_note: lines.append(self.pad_note)
            self.pad_info.setText("\n".join(lines))
        def pad_open(self, _i=None):
            self.pad_close(); self.pad_note = None
            ev = self.pad_box.currentData()
            if ev:
                try:
                    self.pad_reader = gp.Reader(ev)
                    self.pad_sn = QSocketNotifier(self.pad_reader.fileno(), QSocketNotifier.Read, self)
                    self.pad_sn.activated.connect(self.pad_read)
                except OSError as e:
                    self.pad_reader = None; self.pad_note = f"Could not open {ev}: {e.strerror}"
            self.pad_view.reader = self.pad_reader; self.pad_view.update(); self.pad_show_info()
        def pad_read(self, *_a):
            try:
                if self.pad_reader.read(): self.pad_view.update()
            except OSError:          # unplugged mid-read: drop it and look again
                self.pad_close(); self.pads = []; self.pad_refresh()
        def pad_close(self):
            sn = getattr(self, "pad_sn", None)
            if sn: sn.setEnabled(False); sn.deleteLater(); self.pad_sn = None
            if self.pad_reader: self.pad_reader.close(); self.pad_reader = None
            self.pad_view.reader = None; self.pad_view.update()
        def pad_diag(self):
            self.run("Controller diagnostic", lambda log: gp.run_diagnostic(log),
                     lambda path: self.say(f"Controller diagnostic log: {path}  (Controller > Open diagnostic log)"))

        # ---- settings tab: device list, rescan, refresh interval ----
        def _settings_tab(self):
            w = QWidget(); l = QVBoxLayout(w); self.tabs.addTab(w, "Settings")
            g = QGroupBox("Devices found"); gl = QVBoxLayout(g)
            self.info = QLabel("Scanning..."); self.info.setTextInteractionFlags(Qt.TextSelectableByMouse); gl.addWidget(self.info)
            r = QPushButton("Rescan devices"); r.clicked.connect(lambda: self.scan(full=True)); gl.addWidget(r); l.addWidget(g)
            g = QGroupBox("Appearance"); gl = QHBoxLayout(g)
            self.theme_box = QComboBox(); self.theme_box.addItems(list(themes.THEMES)); self.theme_box.setCurrentText(themes.load())
            self.theme_box.currentTextChanged.connect(self.set_theme)
            gl.addWidget(QLabel("Theme")); gl.addWidget(self.theme_box, 1)
            self.opacity = QSlider(Qt.Horizontal); self.opacity.setRange(0, 100); self.opacity.setValue(themes.load_opacity())
            self.opacity_lab = QLabel(f"{self.opacity.value()}%"); self.opacity_lab.setMinimumWidth(40)
            self.opacity.valueChanged.connect(lambda v: self.opacity_lab.setText(f"{v}%"))
            self.theme_timer = QTimer(self); self.theme_timer.setSingleShot(True); self.theme_timer.timeout.connect(self.apply_theme)
            self.opacity.valueChanged.connect(lambda _v: self.theme_timer.start(150))     # restyle once the slider pauses, not on every tick
            gl.addWidget(QLabel("Window opacity (0% = see-through, 100% = solid)")); gl.addWidget(self.opacity, 1); gl.addWidget(self.opacity_lab); l.addWidget(g)
            g = QGroupBox("Refresh"); gl = QHBoxLayout(g)
            self.poll_sec = QSpinBox(); self.poll_sec.setRange(5, 600); self.poll_sec.setValue(POLL_MS // 1000); self.poll_sec.setSuffix(" s")
            self.poll_sec.valueChanged.connect(lambda v: self.poll_timer.start(v * 1000))
            gl.addWidget(QLabel("Re-read battery, DPI and polling rate every")); gl.addWidget(self.poll_sec); gl.addStretch(1); l.addWidget(g)
            l.addStretch(1)
        def set_theme(self, name):
            themes.save(name); self.apply_theme()
        def _system_palette(self):
            pal = QApplication.palette(); hx = lambda role: pal.color(role).name()
            return dict(bg=hx(pal.ColorRole.Window), panel=hx(pal.ColorRole.Button), input=hx(pal.ColorRole.Base), border=hx(pal.ColorRole.Mid),
                        text=hx(pal.ColorRole.WindowText), dim=hx(pal.ColorRole.PlaceholderText), accent=hx(pal.ColorRole.Highlight),
                        accent_text=hx(pal.ColorRole.HighlightedText))
        def apply_theme(self):
            """Theme colours + window transparency. The window is translucent from the start (switching that on a visible window
            makes it jump and leave ghost frames), so every theme paints its own background, including 'System'."""
            name = self.theme_box.currentText(); level = self.opacity.value(); themes.save_opacity(level); pct = themes.real_opacity(level)
            pal = themes.THEMES.get(name)
            self._native = pal is None; self._opacity = pct          # None = System: native widget style, no style sheet
            qss = themes.build_qss(pal, pct) if pal else ""
            self.centralWidget().setAttribute(Qt.WA_StyledBackground, not self._native)   # native: let our paintEvent show through
            self.update()
            if qss != getattr(self, "_qss", None):
                self._qss = qss; QApplication.instance().setStyleSheet(qss)
        def show_status(self, st, quiet=False):
            lines = []; kb_line = "Keyboard: not found - tap a key, then Settings > Rescan devices"
            ms_line = "Mouse: not found - move it, then Settings > Rescan devices"
            for d in st:
                bits = [d["name"]]
                if "battery" in d and "estimated_percent" in d["battery"]: bits.append(f"battery ~{d['battery']['estimated_percent']}%")
                if "dpi" in d and "current" in d["dpi"]: bits.append(f"{d['dpi']['current']} DPI")
                if "report_rate" in d and "current_hz" in d["report_rate"]: bits.append(f"{d['report_rate']['current_hz']} Hz")
                line = "  -  ".join(bits); lines.append(line)
                if "G915" in d["name"]: kb_line = line
                if "G502" in d["name"]:
                    ms_line = line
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
            self.kb_info.setText(kb_line); self.ms_info.setText(ms_line)
            missing = [n for n in ("G502", "G915") if not any(n in d["name"] for d in st)]
            if missing:
                lines.append("")
                lines.append("NOT FOUND: " + ", ".join(missing) + "  -> tap a key / move the mouse to wake it, then click Rescan devices.")
            self.info.setText("\n".join(lines) or "No devices found - wake the keyboard and mouse, then click Rescan devices.")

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
    w.apply_theme()
    if not (start_in_tray and w.tray.available):
        w.show()
    return app.exec()
