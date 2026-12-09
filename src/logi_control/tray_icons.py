"""Original tray 'G' designs, tinted with the keyboard's main colour."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

DARK = QColor(15, 15, 18)
NAMES = ["bold", "glow", "mono", "pixel", "hex", "badge"]

_PIXEL = [".######.", "##....##", "##......", "##..####", "##....##", "##....##", ".######."]
DEFAULT = "pixel"


def _tint(rgb):
    r, g, b = rgb if rgb else (200, 200, 200)
    if max(r, g, b) < 60:
        r = g = b = 140
    return QColor(r, g, b)


def _font_g(size=58):
    f = QFont("Sans"); f.setBold(True); f.setPixelSize(size)
    p = QPainterPath(); p.addText(0, 0, f, "G")
    br = p.boundingRect(); p.translate(32 - br.center().x(), 32 - br.center().y())
    return p


def _mono_g():
    p = QPainterPath()
    r = QRectF(12, 12, 40, 40)
    p.arcMoveTo(r, 45); p.arcTo(r, 45, 315)
    p.lineTo(34, 32)
    return p


def _pixel_g(x0=5.0, y0=5.5, cw=6.8, rh=7.6):
    p = QPainterPath()
    for y, row in enumerate(_PIXEL):
        for x, ch in enumerate(row):
            if ch == "#":
                p.addRect(x0 + x * cw, y0 + y * rh, cw, rh)
    return p.simplified()


def _hex(r=29):
    import math
    return QPolygonF([QPointF(32 + r * math.cos(math.radians(60 * i + 30)), 32 + r * math.sin(math.radians(60 * i + 30))) for i in range(6)])


def make_icon(style, rgb):
    c = _tint(rgb)
    pm = QPixmap(64, 64); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    outline = lambda path, w: (p.setPen(QPen(DARK, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)), p.setBrush(Qt.NoBrush), p.drawPath(path))
    fill = lambda path: (p.setPen(Qt.NoPen), p.setBrush(c), p.drawPath(path))
    if style == "glow":
        g = _font_g(52)
        for w, a in ((14, 40), (10, 70), (6, 110)):
            gc = QColor(c); gc.setAlpha(a)
            p.setPen(QPen(gc, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush); p.drawPath(g)
        outline(g, 3); fill(g)
    elif style == "mono":
        m = _mono_g()
        p.setPen(QPen(DARK, 13, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush); p.drawPath(m)
        p.setPen(QPen(c, 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.drawPath(m)
    elif style == "pixel":
        g = _pixel_g(); outline(g, 3); fill(g)
    elif style == "hex":
        h = QPainterPath(); h.addPolygon(_hex()); h.closeSubpath()
        g = _font_g(36); cut = h.subtracted(g)
        outline(h, 3); fill(cut)
    elif style == "badge":
        b = QPainterPath(); b.addRoundedRect(QRectF(4, 4, 56, 56), 14, 14)
        g = _font_g(40); cut = b.subtracted(g)
        outline(b, 3); fill(cut)
    else:  # bold
        g = _font_g(); outline(g, 5); fill(g)
    p.end()
    return QIcon(pm)
