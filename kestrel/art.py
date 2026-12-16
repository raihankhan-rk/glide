"""Kestrel's native chrome, signal ribbon and click-through teaching layer."""

from math import sin, pi
from functools import lru_cache

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QPen,
    QLinearGradient,
    QRadialGradient,
    QPixmap,
    QIcon,
    QFont,
    QPolygonF,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget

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
}


@lru_cache(maxsize=64)
def icon(name, color="#c8c8d2"):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[name]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(source.encode()).render(p)
    p.end()
    return QIcon(pix)


def brand(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 32, size / 32)
    p.setPen(Qt.NoPen)
    g = QLinearGradient(10, 2, 22, 29)
    g.setColorAt(0, QColor("#fff8fb"))
    g.setColorAt(0.6, QColor("#c4adff"))
    g.setColorAt(1, QColor("#8873ff"))
    p.setBrush(g)
    for points in [
        [(1, 4), (21, 13), (16, 18), (10, 16)],
        [(6, 17), (16, 20), (30, 6), (22, 24), (12, 29), (15, 23)],
    ]:
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
    p.end()
    return pix


def ribbon(p, w, phase, intensity):
    p.save()
    p.translate(0, 50)
    p.scale(w / 500, 1)
    glow = QRadialGradient(300, 45, 218)
    glow.setColorAt(0, QColor(120, 91, 255, 44))
    glow.setColorAt(1, QColor(124, 89, 240, 0))
    p.fillRect(QRectF(0, -50, 500, 220), glow)
    for i in range(38):
        t = i / 37
        h = 1 + intensity * 0.75
        path = QPainterPath(QPointF(-2, 32 + 15 * t))
        path.cubicTo(
            85, 30 + 20 * t, 125, 44 - h * (12 + 35 * t) * sin(phase + 1.1 * t), 185, 34 - 12 * t
        )
        path.cubicTo(235, 41 + 30 * t * h, 255, 38 - 47 * h * sin(phase + t * 2), 312, 29 - 19 * t)
        path.cubicTo(
            372, 12 + h * 70 * sin(phase + 2 * t + 0.6), 419, 22 - 35 * h * t, 505, 37 + 5 * t
        )
        gradient = QLinearGradient(0, 0, 500, 0)
        for x, color in [
            (0, "#6a7aff"),
            (0.26, "#789cff"),
            (0.53, "#b096ff"),
            (0.74, "#ffb7dd"),
            (1, "#a075ff"),
        ]:
            c = QColor(color)
            c.setAlphaF((0.19 + 0.4 * t * t) * (0.27 if x in (0, 1) else 1))
            gradient.setColorAt(x, c)
        p.setPen(QPen(gradient, 0.85))
        p.drawPath(path)
    p.restore()


class Surface(QWidget):
    def __init__(self, compact=False, extra=Qt.Window):
        super().__init__(None, extra | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.compact = compact
        self.phase = 0.65
        self.volume = 0
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.animate)

    def animate(self):
        self.phase = (self.phase + 0.046 + self.volume * 0.08) % (2 * pi)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        radius = 18 if self.compact else 24
        path.addRoundedRect(rect, radius, radius)
        gradient = QLinearGradient(0, 0, 0, 200)
        gradient.setColorAt(0, QColor("#23232e"))
        gradient.setColorAt(1, QColor("#121218"))
        p.fillPath(path, gradient)
        if not self.compact:
            p.save()
            p.setClipPath(path)
            ribbon(p, self.width(), self.phase, self.volume)
            p.restore()
        p.setPen(QPen(QColor("#494854"), 1))
        p.drawPath(path)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()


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
        for color, width in [("#231834", 6), ("#c7ffce", 3)]:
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
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#c7ffce"))
        p.drawRoundedRect(rect, 13, 13)
        p.setPen(QColor("#14241b"))
        p.drawText(rect, Qt.AlignCenter, title)
        p.end()
