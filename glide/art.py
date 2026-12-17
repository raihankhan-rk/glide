"""Glide's light chrome: the orb, soft white surfaces and the click-through drawing layer."""

from math import sin, cos, pi
from functools import lru_cache

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QRadialGradient,
    QConicalGradient,
    QPixmap,
    QIcon,
    QFont,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget

BLUE = "#2f7cf6"
INK = "#1d1d1f"
MUTED = "#6e6e73"
RED = "#e5484d"

ICONS = {
    "close": "M6 6l12 12M6 18 18 6",
    "minus": "M5 12h14",
    "settings": "M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "mic": "M9 5a3 3 0 1 1 6 0v7a3 3 0 1 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v4",
    "send": "M5 11l7-7 7 7M12 4v16",
    "echo": "M6 3v5h5M6 8a8 8 0 1 1-1 7M10 12l5 3",
    "history": "M4 5h16M4 12h16M4 19h11",
    "play": "M6 4v16l13-8z",
    "act": "M4 3l16 8-7 2-3 7z",
    "guide": "M2 12C7 3 17 3 22 12 17 21 7 21 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "stop": "M6 6h12v12H6z",
    "trash": "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    "back": "M20 12H4m7-7-7 7 7 7",
    "help": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 3q-1 .3-1 2M12 17v.1",
    "save": "M6 3h12v18l-6-4-6 4Z",
    "download": "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    "check": "M4 12l5 5 11-11",
    "more": "M5 12h.01M12 12h.01M19 12h.01",
    "key": "M15 7a4 4 0 1 1-3.5 6L7 17.5V20H4v-3l5.5-5.5A4 4 0 0 1 15 7",
}


@lru_cache(maxsize=64)
def icon(name, color=MUTED):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[name]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(source.encode()).render(p)
    p.end()
    return QIcon(pix)


def orb(p, rect, phase=0.0, level=0.0, busy=False):
    """A blue glass sphere. It breathes with the microphone and turns while working."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    centre = rect.center()
    radius = min(rect.width(), rect.height()) / 2 * (0.86 + 0.14 * min(1, level))
    body = QRadialGradient(centre + QPointF(-radius * 0.3, -radius * 0.35), radius * 1.5)
    body.setColorAt(0, QColor("#bfe3ff"))
    body.setColorAt(0.45, QColor("#4d9bff"))
    body.setColorAt(1, QColor("#1b46d8"))
    p.setPen(Qt.NoPen)
    p.setBrush(body)
    p.drawEllipse(centre, radius, radius)
    if busy:
        sweep = QConicalGradient(centre, -phase * 180 / pi)
        sweep.setColorAt(0, QColor(255, 255, 255, 210))
        sweep.setColorAt(0.35, QColor(255, 255, 255, 0))
        sweep.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(QPen(sweep, max(1.6, radius * 0.16), Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(centre, radius * 0.72, radius * 0.72)
    shine = QRadialGradient(centre + QPointF(-radius * 0.32, -radius * 0.42), radius * 0.6)
    shine.setColorAt(0, QColor(255, 255, 255, 190))
    shine.setColorAt(1, QColor(255, 255, 255, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(shine)
    drift = QPointF(cos(phase) * radius * 0.05, sin(phase) * radius * 0.05)
    p.drawEllipse(
        centre + QPointF(-radius * 0.3, -radius * 0.4) + drift, radius * 0.5, radius * 0.4
    )
    p.restore()


def brand(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    orb(p, QRectF(0, 0, size, size).adjusted(size * 0.06, size * 0.06, -size * 0.06, -size * 0.06))
    p.end()
    return pix


def code(text, size=188):
    """A QR code for a link, as an image."""
    import segno

    rows = [list(row) for row in segno.make(text, error="m").matrix]
    cell = max(1, size // (len(rows) + 4))
    side = cell * (len(rows) + 4)
    pix = QPixmap(side, side)
    pix.fill(Qt.white)
    p = QPainter(pix)
    for y, row in enumerate(rows):
        for x, dark in enumerate(row):
            if dark:
                p.fillRect((x + 2) * cell, (y + 2) * cell, cell, cell, QColor("#1d1d1f"))
    p.end()
    return pix


def card(p, rect, radius):
    """A white surface with a soft drop shadow drawn inside the window's transparent margin."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for spread, alpha in ((9, 5), (6, 8), (3, 12), (1, 16)):
        p.setBrush(QColor(15, 23, 42, alpha))
        p.drawRoundedRect(
            rect.adjusted(-spread, -spread + 3, spread, spread + 3),
            radius + spread,
            radius + spread,
        )
    p.setBrush(QColor(255, 255, 255, 250))
    p.setPen(QPen(QColor(0, 0, 0, 22), 1))
    p.drawRoundedRect(rect, radius, radius)


class Orb(QWidget):
    def __init__(self, size=28):
        super().__init__()
        self.setFixedSize(size, size)
        self.phase = 0.0
        self.level = 0.0
        self.busy = False
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        self.phase = (self.phase + 0.16) % (2 * pi)
        self.update()

    def animate(self, busy, listening):
        self.busy = busy
        if not listening:
            self.level = 0.0
        if busy or listening:
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        orb(p, QRectF(self.rect()), self.phase, self.level, self.busy)
        p.end()


class Overlay(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        self.expiry = QTimer(self, singleShot=True)
        self.expiry.timeout.connect(self.hide)

    def mark(self, action, persistent=False):
        self.action = action
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.expiry.stop()
        self.show()
        self.raise_()
        self.update()
        if not persistent:
            self.expiry.start(9000)

    def paintEvent(self, event):
        a = self.action
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        def point(x, y):
            return QPointF(x * (self.width() - 1) / 1000, y * (self.height() - 1) / 1000)

        start = point(a.x, a.y)
        x, y = start.x(), start.y()
        for color, width in [("#ffffff", 7), (BLUE, 3.5)]:
            p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            if a.kind in ("drag", "arrow"):
                from math import atan2, cos

                end = point(a.x2, a.y2)
                angle = atan2(end.y() - y, end.x() - x)
                p.drawLine(start, end)
                for delta in (-0.55, 0.55):
                    p.drawLine(end, end - QPointF(16 * cos(angle + delta), 16 * sin(angle + delta)))
            elif a.kind == "box":
                p.drawRoundedRect(QRectF(start, point(a.x2, a.y2)).normalized(), 9, 9)
            else:
                p.drawEllipse(start, 27, 27)
        p.setFont(QFont("Inter", 12, QFont.DemiBold))
        title = p.fontMetrics().elidedText(a.describe(), Qt.ElideRight, 370)
        width = p.fontMetrics().horizontalAdvance(title) + 30
        rect = QRectF(
            max(6, min(x - width / 2, self.width() - width - 6)),
            y - 79 if y > 86 else y + 38,
            width,
            36,
        )
        p.setPen(QPen(QColor(0, 0, 0, 28), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(rect, 13, 13)
        p.setPen(QColor(INK))
        p.drawText(rect, Qt.AlignCenter, title)
        p.end()
