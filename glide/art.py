"""Glide's companion, floating panels and click-through drawing layer."""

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

ACCENT = "#d4befc"
INK = "#f9f5f4"
MUTED = "#bcb6c5"
RED = "#ff989c"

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
    "keyboard": "M2 5h20v14H2zM6 9h.01M10 9h.01M14 9h.01M18 9h.01M7 14h10",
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


def glider(p, rect, *, eyes_closed=False, level=0.0, tilt=-6):
    """The same folded wings as the SwiftUI companion, on a 120 × 72 artboard."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(rect.center())
    p.rotate(tilt)
    scale = min(rect.width() / 120, rect.height() / 72)
    p.scale(scale, scale)
    p.translate(-60, -36)
    p.setPen(Qt.NoPen)

    folds = QPainterPath(QPointF(5, 19))
    folds.lineTo(115, 19)
    folds.quadTo(87, 46, 87, 61)
    folds.quadTo(60, 41, 33, 61)
    folds.quadTo(33, 46, 5, 19)
    p.fillPath(folds, QColor("#ad89db"))
    wings = QPainterPath(QPointF(60, 8))
    wings.cubicTo(38, 8, 34, 22, 7, 14)
    wings.quadTo(-2, 11, 4, 22)
    wings.cubicTo(21, 47, 36, 64, 60, 64)
    wings.cubicTo(84, 64, 99, 47, 116, 22)
    wings.quadTo(122, 11, 113, 14)
    wings.cubicTo(86, 22, 82, 8, 60, 8)
    wash = QLinearGradient(0, 8, 0, 64)
    wash.setColorAt(0, QColor("#fff8e7"))
    wash.setColorAt(1, QColor("#ffb690"))
    p.fillPath(wings, wash)
    face = QColor("#352435")
    for side in (-1, 1):
        p.setBrush(QColor("#ff9983"))
        p.drawEllipse(QPointF(60 + side * 22, 43), 6, 3)
        p.setBrush(face)
        height = 4 if eyes_closed else 16
        p.drawRoundedRect(QRectF(55.5 + side * 14, 35 - height / 2, 9, height), 4, 4)
    if level > 0.08:
        p.drawEllipse(QPointF(60, 44), 4, 3 + level * 5)
    else:
        smile = QPainterPath(QPointF(55, 42))
        smile.quadTo(60, 49, 65, 42)
        p.setPen(QPen(face, 3.5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(smile)
    p.restore()


def dots(p, rect, spacing):
    p.setPen(QPen(QColor(212, 190, 252, 33), 1.5, Qt.SolidLine, Qt.RoundCap))
    p.drawPoints(
        [
            QPointF(x, y)
            for x in range(int(rect.left()) + 9, int(rect.right()), spacing)
            for y in range(int(rect.top()) + 9, int(rect.bottom()), spacing)
        ]
    )


class Sky(QWidget):
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect, 20, 20)
        p.setClipPath(clip)
        sky = QRadialGradient(rect.center().x(), 34, 246)
        sky.setColorAt(0, QColor("#594052"))
        sky.setColorAt(0.5, QColor("#332c40"))
        sky.setColorAt(1, QColor("#232129"))
        p.fillRect(rect, sky)
        dots(p, rect, 16)
        p.end()


def brand(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    glider(p, QRectF(0, 0, size, size))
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
    """Paint a continuous surface as the island grows around a reply."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for spread in range(10, 0, -1):
        p.setBrush(QColor(14, 9, 23, 13 - spread))
        p.drawRoundedRect(
            rect.adjusted(-spread, -spread + 3, spread, spread + 3),
            radius + spread,
            radius + spread,
        )
    wash = QLinearGradient(rect.topLeft(), rect.bottomRight())
    wash.setColorAt(0, QColor("#322b3e"))
    wash.setColorAt(0.46, QColor("#211f28"))
    wash.setColorAt(1, QColor("#18171c"))
    p.setBrush(wash)
    p.setPen(QPen(QColor(255, 255, 255, 46), 1))
    p.drawRoundedRect(rect, radius, radius)
    if rect.height() > 58:
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        p.setClipPath(clip)
        dots(p, rect, 15)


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
        self.blink = QTimer(self, interval=4800)
        self.blink.timeout.connect(self.blink_eyes)
        self.eyes_closed = False

    def blink_eyes(self):
        self.eyes_closed = not self.eyes_closed
        self.blink.start(120 if self.eyes_closed else 4800)
        self.update()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def showEvent(self, event):
        self.blink.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.blink.stop()
        super().hideEvent(event)

    def tick(self):
        self.envelope += (self.level - self.envelope) * (
            0.72 if self.level > self.envelope else 0.2
        )
        speed = 0.16 if self.busy else 0.088 + self.envelope * 0.16
        self.phase = (self.phase + speed) % (2 * pi)
        if self.voice == "Listening":
            self.levels.append(self.envelope)
        self.update()

    def animate(self, busy, voice):
        self.busy = busy
        self.voice = voice
        if voice != "Listening":
            self.level = self.envelope = 0.0
            self.levels.clear()
        if busy or (voice and voice != "Check mic"):
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        rect = QRectF(self.rect())
        tilt = -6
        if self.busy:
            p.setRenderHint(QPainter.Antialiasing)
            sweep = QConicalGradient(rect.center(), -self.phase * 180 / pi)
            sweep.setColorAt(0, QColor("#ffbd99"))
            sweep.setColorAt(0.55, QColor(212, 190, 252, 120))
            sweep.setColorAt(1, QColor(212, 190, 252, 0))
            p.setPen(QPen(sweep, 2))
            p.drawEllipse(rect.adjusted(3, 3, -3, -3))
            rect.adjust(6, 6, -6, -6)
        elif self.voice:
            tilt += (5 + self.envelope * 10) * sin(self.phase)
            rect.translate(0, sin(self.phase * 2) * 1.5)
        elif self.underMouse():
            tilt = 6
        glider(p, rect, eyes_closed=self.eyes_closed, level=self.envelope, tilt=tilt)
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
        accent = "#b55908" if not self.expiry.isActive() else "#654dae"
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
