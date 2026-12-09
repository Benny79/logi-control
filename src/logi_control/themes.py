"""App themes for the logi-control window (Qt style sheets). 'System' = follow the desktop's own Qt/KDE theme."""
import json, os

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ui.json")

THEMES = {
    "System (follow KDE colours)": None,
    "CachyOS Nord": dict(bg="#2e3440", panel="#3b4252", input="#434c5e", border="#4c566a", text="#eceff4", dim="#9aa5b8",
                         accent="#88c0d0", accent_text="#2e3440"),
    "Emerald": dict(bg="#0d1712", panel="#13241b", input="#1a3326", border="#24493a", text="#e6f4ec", dim="#8fb3a0",
                    accent="#1fd17a", accent_text="#06140d"),
    "Breeze Dark": dict(bg="#31363b", panel="#2a2e32", input="#232629", border="#4d4d4d", text="#eff0f1", dim="#a1a9b1",
                        accent="#3daee9", accent_text="#ffffff"),
    # Twilight = Breeze's light application colours with dark chrome (tab bar), like KDE's own Breeze Twilight.
    "Breeze Twilight": dict(bg="#eff0f1", panel="#e3e5e7", input="#fcfcfc", border="#bcc0c4", text="#31363b", dim="#6e7780",
                            accent="#3daee9", accent_text="#ffffff", tab_bg="#31363b", tab_text="#bdc3c7", tab_sel_bg="#eff0f1", tab_sel_text="#1d99f3"),
    "Midnight": dict(bg="#14171f", panel="#1c2029", input="#252a36", border="#323847", text="#e8eaf0", dim="#8c93a6",
                     accent="#4aa8ff", accent_text="#06121f"),
}
DEFAULT = "CachyOS Nord"


def _rgba(hexcol, alpha):
    """Same colour with the given opacity (percent). Fully opaque colours stay plain hex."""
    if alpha >= 100:
        return hexcol
    h = hexcol.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{round(alpha * 2.55)})"


def build_qss(p, alpha=100):
    """p = colour dict, alpha = background opacity in percent (text stays solid)."""
    if not p:
        return ""
    p = dict(p)
    for k in ("bg", "panel", "input", "tab_bg", "tab_sel_bg"):
        if k in p:
            p[k] = _rgba(p[k], alpha)
    return f"""
QWidget {{ color:{p['text']}; }}
QMainWindow, QDialog, #root {{ background:{p['bg']}; }}
QMenu {{ background:{p['panel']}; color:{p['text']}; border:1px solid {p['border']}; }}
QMenu::item:selected {{ background:{p['accent']}; color:{p['accent_text']}; }}
QToolTip {{ background:{p['panel']}; color:{p['text']}; border:1px solid {p['border']}; }}
QLabel {{ background:transparent; }}
QTabWidget::pane {{ border:1px solid {p['border']}; background:transparent; top:-1px; }}
QTabBar::tab {{ background:{p.get('tab_bg', p['panel'])}; color:{p.get('tab_text', p['dim'])}; padding:7px 16px; border:1px solid {p['border']}; border-bottom:none;
               border-top-left-radius:6px; border-top-right-radius:6px; margin-right:2px; }}
QTabBar::tab:selected {{ background:{p.get('tab_sel_bg', 'transparent')}; color:{p.get('tab_sel_text', p['accent'])}; border-bottom:2px solid {p['accent']}; }}
QTabBar::tab:hover:!selected {{ color:{p.get('tab_hover', p['text'])}; }}
QPushButton {{ background:{p['input']}; color:{p['text']}; border:1px solid {p['border']}; border-radius:6px; padding:6px 12px; }}
QPushButton:hover {{ border-color:{p['accent']}; }}
QPushButton:pressed {{ background:{p['accent']}; color:{p['accent_text']}; }}
QPushButton:disabled {{ color:{p['dim']}; }}
QGroupBox {{ border:1px solid {p['border']}; border-radius:8px; margin-top:14px; padding-top:8px; }}
QGroupBox::title {{ subcontrol-origin:margin; left:12px; padding:0 6px; color:{p['accent']}; background:{p['bg']}; }}
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QListWidget {{ background:{p['input']}; color:{p['text']};
    border:1px solid {p['border']}; border-radius:5px; padding:4px; selection-background-color:{p['accent']}; selection-color:{p['accent_text']}; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color:{p['accent']}; }}
QComboBox QAbstractItemView {{ background:{p['panel']}; color:{p['text']}; selection-background-color:{p['accent']}; selection-color:{p['accent_text']}; border:1px solid {p['border']}; }}
QListWidget::item:selected {{ background:{p['accent']}; color:{p['accent_text']}; }}
QProgressBar {{ background:{p['input']}; border:none; border-radius:5px; }}
QProgressBar::chunk {{ background:{p['accent']}; border-radius:5px; }}
QSlider::groove:horizontal {{ height:6px; background:{p['input']}; border-radius:3px; }}
QSlider::sub-page:horizontal {{ background:{p['accent']}; border-radius:3px; }}
QSlider::groove:vertical {{ width:6px; background:{p['input']}; border-radius:3px; }}
QSlider::add-page:vertical {{ background:{p['accent']}; border-radius:3px; }}
QSlider::handle {{ background:{p['text']}; border:2px solid {p['accent']}; width:14px; height:14px; margin:-5px; border-radius:8px; }}
QCheckBox {{ spacing:8px; }}
QCheckBox::indicator {{ width:16px; height:16px; border:1px solid {p['border']}; border-radius:4px; background:{p['input']}; }}
QCheckBox::indicator:checked {{ background:{p['accent']}; border-color:{p['accent']}; }}
QScrollBar:vertical {{ background:{p['bg']}; width:12px; }}
QScrollBar::handle:vertical {{ background:{p['border']}; border-radius:5px; min-height:24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
"""


def _read():
    try:
        with open(_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(**kw):
    d = _read(); d.update(kw)
    try:
        with open(_PATH, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def load():
    n = _read().get("theme")
    if n == "System (follow KDE)":          # old name
        n = "System (follow KDE colours)"
    return n if n in THEMES else DEFAULT


def save(name):
    _write(theme=name)


MIN_OPACITY = 60        # the slider's 0% is this real window opacity; its 100% is fully solid


def real_opacity(level):
    """Slider level 0-100 -> real window opacity in percent (60-100)."""
    return MIN_OPACITY + (100 - MIN_OPACITY) * max(0, min(100, level)) / 100


def load_opacity():
    """Slider level 0-100 (100 = solid)."""
    d = _read()
    try:
        if "level" in d:
            return max(0, min(100, int(d["level"])))
        if "opacity" in d:                  # older saved real opacity (30-100) -> new slider scale
            return max(0, min(100, round((int(d["opacity"]) - MIN_OPACITY) * 100 / (100 - MIN_OPACITY))))
    except (TypeError, ValueError):
        pass
    return 100


def save_opacity(level):
    _write(level=int(level))
