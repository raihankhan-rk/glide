"""Glide's light chrome: the orb, soft white surfaces and the click-through drawing layer."""

from collections import deque
from math import atan2, cos, pi, sin
from functools import lru_cache

from PySide6.QtCore import Qt, QEasingCurve, QRectF, QPointF, QTimer, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QLinearGradient,
    QPen,
    QRadialGradient,
    QConicalGradient,
    QPixmap,
    QIcon,
    QFont,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget

ACCENT = "#654dae"
INK = "#292639"
MUTED = "#676279"
RED = "#e5484d"

ICONS = {
    "chevron": "M6 9l6 6 6-6",
    "home": "M3 10l9-7 9 7v10H14v-6h-4v6H3z",
    "model": "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
    "phone": "M8 2h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2M11 18h2",
    "clock": "M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v5l3 2",
    "wave": "M3 10v4M7.5 6v12M12 3v18M16.5 7v10M21 10v4",
    "alert": "M12 7v6m0 4v.01M12 2a10 10 0 1 1-.01 0z",
    "pause": "M8 5v14m8-14v14",
    "power": "M12 2v9M6 5a9 9 0 1 0 12 0",
    "refresh": "M20 5v6h-6m6 0A8.5 8.5 0 1 0 19 17",
    "close": "M6 6l12 12M6 18 18 6",
    "minus": "M5 12h14",
    "settings": "M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "mic": "M9 5a3 3 0 1 1 6 0v7a3 3 0 1 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v4",
    "send": "M5 11l7-7 7 7M12 4v16",
    "echo": "M4 8h13a4 4 0 0 1 0 8H7m8-11 3 3-3 3M9 13l-3 3 3 3",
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


def orb(p, rect, phase=0.0, busy=False):
    """The dawn sky and two overlapping ridges."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    centre = rect.center()
    size = min(rect.width(), rect.height())
    radius = size * (0.26 if busy else 0.44)
    body = QRadialGradient(centre + QPointF(radius * 0.36, radius * 0.12), radius * 1.44)
    for stop, color in (
        (0, "#fff2cc"),
        (0.34, "#ffc9af"),
        (0.61, "#d1adf0"),
        (1, "#8270d6"),
    ):
        body.setColorAt(stop, QColor(color))
    p.setPen(Qt.NoPen)
    p.setBrush(body)
    p.drawEllipse(centre, radius, radius)
    if busy:
        sweep = QConicalGradient(centre, -phase * 180 / pi)
        sweep.setColorAt(0, QColor(ACCENT))
        sweep.setColorAt(0.55, QColor("#d9a5cf"))
        sweep.setColorAt(1, QColor(101, 77, 174, 10))
        p.setPen(QPen(sweep, 2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(centre, radius + 4, radius + 4)
    else:
        p.translate(centre)
        p.scale(radius, radius)
        p.setBrush(QColor("#fffae8"))
        p.drawEllipse(QPointF(0.37, -0.19), 0.21, 0.21)
        ridge = QPainterPath(QPointF(-1, 0))
        ridge.cubicTo(-0.20, -0.33, 0.36, 0.65, 1, 0)
        ridge.arcTo(QRectF(-1, -1, 2, 2), 0, -180)
        p.fillPath(ridge, QColor("#7961bd"))
        foreground = QPainterPath(QPointF(-0.8, 0.6))
        foreground.cubicTo(0.05, 0.74, 0.12, 0.01, 1, 0)
        foreground.arcTo(QRectF(-1, -1, 2, 2), 0, -143.13)
        p.fillPath(foreground, QColor("#493982"))
    p.restore()


class Sunrise(QWidget):
    """A scalable illustration behind the dashboard controls."""

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 18, 18)
        p.setClipPath(clip)
        p.scale(self.width() / 600, self.height() / 120)
        sky = QLinearGradient(0, 0, 0, 120)
        sky.setColorAt(0, QColor("#d7d3fa"))
        sky.setColorAt(0.65, QColor("#ffddd6"))
        sky.setColorAt(1, QColor("#ffe9c7"))
        p.fillRect(0, 0, 600, 120, sky)
        sun = QPointF(469, 64)
        light = QRadialGradient(sun, 94)
        light.setColorAt(0, QColor("#ffdfab"))
        light.setColorAt(1, QColor(255, 212, 170, 0))
        p.fillRect(0, 0, 600, 120, light)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#fff7df"))
        p.drawEllipse(sun, 21, 21)
        for color, y, first, second in (
            ("#dabed6", 82, (294, 22, 363, 98, 465, 74), (527, 61, 546, 27, 600, 51)),
            ("#baa7d7", 70, (235, 97, 316, 32, 414, 78), (510, 121, 525, 61, 600, 69)),
            ("#988bc8", 90, (190, 50, 349, 128, 456, 93), (522, 70, 563, 86, 600, 64)),
            ("#7060a9", 120, (236, 102, 354, 108, 453, 115), (521, 120, 554, 88, 600, 83)),
        ):
            hill = QPainterPath(QPointF(0, y))
            hill.cubicTo(*first)
            hill.cubicTo(*second)
            hill.lineTo(600, 120)
            hill.lineTo(0, 120)
            p.fillPath(hill, QColor(color))
        mist = QLinearGradient(220, 0, 440, 0)
        mist.setColorAt(0, QColor("#efebfa"))
        mist.setColorAt(1, QColor(239, 235, 250, 0))
        p.fillRect(0, 0, 600, 120, mist)
        p.setPen(QPen(QColor("#6d5b89"), 1.3, Qt.SolidLine, Qt.RoundCap))
        for x, y, span in [(379, 30, 8), (401, 22, 5), (409, 36, 4)]:
            wing = QPainterPath(QPointF(x - span, y - 2))
            wing.quadTo(x - 2, y - 2, x, y + 1)
            wing.quadTo(x + 1, y - 2, x + span, y - 3)
            p.drawPath(wing)
        p.end()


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


def card(p, rect, radius, dark=False):
    """A rounded surface with a shadow inside the window's transparent margin."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for spread in range(10, 0, -1):
        p.setBrush(QColor(38, 26, 65, 11 - spread))
        p.drawRoundedRect(
            rect.adjusted(-spread, -spread + 3, spread, spread + 3),
            radius + spread,
            radius + spread,
        )
    wash = QLinearGradient(rect.topLeft(), rect.bottomRight())
    wash.setColorAt(0, QColor("#342c4d" if dark else "#f4f0ff"))
    wash.setColorAt(0.44, QColor("#221f2e" if dark else "#fffdfc"))
    wash.setColorAt(1, QColor("#17151f" if dark else "#ffffff"))
    p.setBrush(wash)
    p.setPen(QPen(QColor(255, 255, 255, 55) if dark else QColor(73, 57, 130, 46), 1))
    p.drawRoundedRect(rect, radius, radius)


def voice_orb(p, size, phase, volume, warning):
    """A drifting sunrise around a glider. The outer edge follows the microphone."""
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(size / 2, size / 2)
    p.scale(size / 64, size / 64)
    radius = 20 + 1.6 * sin(phase) + 5 * volume
    halo = QRadialGradient(0, 0, 32)
    halo.setColorAt(0.44, QColor(115, 86, 221, 130))
    halo.setColorAt(1, QColor(147, 108, 241, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(), 32, 32)

    rim = QPainterPath()
    for i in range(81):
        angle = i * pi / 40
        fold = sin(5 * angle + phase) + 0.48 * cos(3 * angle - 2 * phase)
        r = radius + (1.35 + 1.3 * volume) * fold
        point = QPointF(r * cos(angle), r * sin(angle))
        if i == 0:
            rim.moveTo(point)
        else:
            rim.lineTo(point)
    rim.closeSubpath()
    sky = QRadialGradient(7 * sin(phase), -5, radius * 1.4)
    sky.setColorAt(0, QColor("#fff7dc"))
    sky.setColorAt(0.34, QColor("#ffbe86" if warning else "#ffc5b7"))
    sky.setColorAt(0.68, QColor("#cfadff").darker(100 + int(volume * 24)))
    sky.setColorAt(1, QColor("#7062de"))
    p.setPen(QPen(QColor(255, 255, 255, 200), 1.2))
    p.setBrush(sky)
    p.drawPath(rim)

    p.setPen(QPen(QColor("#392768"), 3.1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    if warning:
        p.drawLine(0, -7, 0, 1)
        p.drawPoint(0, 6)
    else:
        wing = QPainterPath(QPointF(-9, -2))
        wing.quadTo(-3, -1, -1, 4)
        wing.quadTo(2, -3, 9, -5)
        p.drawPath(wing)


class Orb(QWidget):
    def __init__(self, size=28):
        super().__init__()
        self.setFixedSize(size, size)
        self.phase = 0.0
        self.level = self.envelope = 0.0
        self.levels = deque(maxlen=11)
        self.voice = ""
        self.busy = False
        self.timer = QTimer(self, interval=42)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        self.envelope += (self.level - self.envelope) * (
            0.72 if self.level > self.envelope else 0.2
        )
        speed = 0.16 if self.busy else 0.088 + self.envelope * 0.16
        self.phase = (self.phase + speed) % (2 * pi)
        if self.voice == "Listening" and not self.busy:
            self.levels.append(self.envelope)
        self.update()

    def animate(self, busy, voice):
        self.busy = busy
        self.voice = voice
        if voice != "Listening" or busy:
            self.level = self.envelope = 0.0
            self.levels.clear()
        if busy or (voice and voice != "Check mic"):
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        if self.voice and not self.busy:
            voice_orb(p, self.width(), self.phase, self.envelope, self.voice == "Check mic")
        else:
            orb(p, QRectF(self.rect()), self.phase, self.busy)
        p.end()


class Waveform(QWidget):
    """A short history of actual microphone levels, driven by the orb's clock."""

    def __init__(self, orb, dark=False):
        super().__init__()
        self.setFixedSize(44, 22)
        self.orb = orb
        self.dark = dark
        orb.timer.timeout.connect(self.update)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), 0)
        gradient.setColorAt(0, QColor("#b0a4ff" if self.dark else "#6952bb"))
        gradient.setColorAt(1, QColor("#ffc8ab" if self.dark else "#d46e71"))
        p.setPen(Qt.NoPen)
        p.setBrush(gradient)
        levels = self.orb.levels
        for i in range(11):
            index = i + len(levels) - 11
            level = levels[index] if index >= 0 else 0
            height = 2.6 + 17 * min(1, level) ** 0.65
            p.drawRoundedRect(QRectF(0.7 + 4 * i, 11 - height / 2, 2.6, height), 1.3, 1.3)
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
        self.stroke = QVariantAnimation(self, duration=240)
        self.stroke.setStartValue(0.0)
        self.stroke.setEndValue(1.0)
        self.stroke.setEasingCurve(QEasingCurve.OutCubic)
        self.stroke.valueChanged.connect(lambda _: self.update())

    def hideEvent(self, event):
        self.stroke.stop()
        super().hideEvent(event)

    def mark(self, action, persistent=False):
        self.action = action
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.expiry.stop()
        self.stroke.stop()
        # Approval targets must be complete the moment the buttons appear.
        if not persistent:
            self.stroke.start()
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
        progress = (
            self.stroke.currentValue() if self.stroke.state() == QVariantAnimation.Running else 1.0
        )
        path = QPainterPath()
        if a.kind == "box":
            box = QRectF(start, point(a.x2, a.y2)).normalized()
            x, y = box.center().x(), box.top()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(101, 77, 174, int(18 * progress)))
            p.drawRoundedRect(box, 9, 9)
            path.addRoundedRect(box, 9, 9)
        elif a.kind in ("drag", "arrow"):
            end = point(a.x2, a.y2)
            angle = atan2(end.y() - y, end.x() - x)
            tip = start + (end - start) * progress
            path.moveTo(start)
            path.lineTo(tip)
            for delta in (-0.55, 0.55):
                path.moveTo(tip)
                path.lineTo(tip - QPointF(16 * cos(angle + delta), 16 * sin(angle + delta)))
        else:
            circle = QRectF(x - 27, y - 27, 54, 54)
            path.arcMoveTo(circle, 105)
            path.arcTo(circle, 105, -360 * progress)
        accent = "#b55908" if not self.expiry.isActive() else ACCENT
        p.setBrush(Qt.NoBrush)
        for color, width in [("#ffffff", 6), (accent, 3)]:
            pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            if a.kind == "box" and progress < 1:
                length = path.length() / width
                pen.setDashPattern([max(0.01, length * progress), length + 1])
            p.setPen(pen)
            p.drawPath(path)
        font = QApplication.font()
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        title = p.fontMetrics().elidedText(a.describe(), Qt.ElideRight, 370)
        width = p.fontMetrics().horizontalAdvance(title) + 30
        rect = QRectF(
            max(6, min(x - width / 2, self.width() - width - 6)),
            y - 80
            if y > 86
            else min(self.height() - 42, (box.bottom() if a.kind == "box" else y) + 38),
            width,
            36,
        )
        p.setOpacity(progress)
        rect.translate(0, (1 - progress) * 7)
        p.setPen(QPen(QColor("white"), 2))
        p.setBrush(QColor(accent))
        p.drawRoundedRect(rect, 18, 18)
        p.setPen(QColor("white"))
        p.drawText(rect, Qt.AlignCenter, title)
        p.end()
