"""Glide's companion, floating panels and click-through drawing layer."""

from collections import deque
from math import atan2, cos, pi, sin
from functools import lru_cache
import sys
from time import monotonic

from . import desktop

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, QVariantAnimation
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
    "cursor": "M3 3l17 7-7 3-3 7Z M13 13l7 7",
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


CURSOR_COLORS = {
    "Apricot": "#ff9c69",
    "Rose": "#ff729e",
    "Iris": "#ad92ff",
    "Lagoon": "#54cbff",
    "Mint": "#57e7b1",
    "Lemon": "#ffda5e",
}
CURSOR_STYLES = ("Scout", "Orbit", "Wing")
CURSOR_MOTIONS = ("Float", "Pulse", "Still")

# One cell is two display points. Keep the dark outline at every scale.
SPRITES = {
    "Scout": (
        "..##..........##..",
        "..#h#........#h#..",
        "..#hh########hh#..",
        "..#hhhaaaaaaaah#..",
        ".#haaaaaaaaaaaas#.",
        ".#aa##########as#.",
        "#sa#vvvvvvvvvv#as#",
        "#sa#vvEEvvEEvv#as#",
        "#sa#vvEEvvEEvv#as#",
        ".#a#vvEEvvEEvv#a#.",
        ".#sa##########as#.",
        "..#saaahhhhaaas#..",
        "...##ssssssss##...",
        ".....########.....",
    ),
    "Orbit": (
        "........##........",
        ".......#hh#.......",
        "........##........",
        ".....########.....",
        "....#haaaaaas#....",
        "...#ha######as#...",
        "...#a#vvEEvv#s#...",
        "...#a#vEEEEv#s#...",
        "..##a#vvEEvv#s##..",
        ".#hhh########aaa#.",
        "#haaaaaaaaaaaaaas#",
        ".#sssahhsshhasss#.",
        "..##############..",
        "......#hss#.......",
        ".......###........",
    ),
}


@lru_cache(maxsize=32)
def sprite(style, color, blink):
    shell = QColor(CURSOR_COLORS[color])
    inks = {
        "#": QColor("#211b31"),
        "v": QColor("#151a2b"),
        "a": shell,
        "h": shell.lighter(144),
        "s": shell.darker(154),
        "E": QColor("#cbffff"),
        "g": QColor("#186484"),
    }
    rows = SPRITES[style]
    pix = QPixmap(18, len(rows))
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    for y, pixels in enumerate(rows):
        for x, cell in enumerate(pixels):
            if cell != ".":
                if cell == "E" and blink and y != 8:
                    cell = "v"
                elif cell == "v" and not blink and "E" in pixels[x - 1 : x + 2]:
                    cell = "g"
                p.fillRect(x, y, 1, 1, inks[cell])
    p.end()
    return pix


def draw_cursor(p, style, color, motion, phase, *, left=False, below=False):
    """Draw the same artwork in Settings and on the desktop, anchored at the tip."""
    p.save()
    accent = QColor(CURSOR_COLORS[color])
    p.scale(-1 if left else 1, -1 if below else 1)
    p.setRenderHint(QPainter.Antialiasing)
    if motion == "Pulse":
        pulse = phase * 3 % 1
        halo = QColor(accent)
        halo.setAlphaF(0.8 * (1 - pulse))
        p.setPen(QPen(halo, 2))
        p.setBrush(Qt.NoBrush)
        radius = 5 + pulse * 16
        p.drawEllipse(QPointF(), radius, radius)
    bob = 2 * sin(phase * 4 * pi) if motion == "Float" else 0
    if style == "Wing":
        wing = QPainterPath(QPointF())
        wing.quadTo(8, -21, 28, -25 + bob)
        wing.lineTo(22, -10)
        wing.lineTo(30, -5)
        wing.quadTo(15, 2, 0, 0)
        fill = QLinearGradient(0, 0, 26, -19)
        fill.setColorAt(0, accent)
        fill.setColorAt(0.5, accent.lighter(153))
        fill.setColorAt(1, QColor("#b9a0ff"))
        p.setBrush(fill)
        p.setPen(QPen(QColor("#372448"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(wing)
        p.drawLine(QPointF(4, -2), QPointF(22, -10))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#fcf3ff"))
        for x, y, r in ((32, -30, 2.2), (38, -35, 1.2)):
            p.drawEllipse(QPointF(x, y + bob), r, r)
    else:
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        bot = sprite(style, color, motion != "Still" and phase > 0.958)
        p.save()
        p.translate(6, -10 + round(bob))
        if not below:
            p.translate(0, -2 * bot.height())
        p.scale(2, -2 if below else 2)
        p.drawPixmap(0, 0, bot)
        p.restore()
        # The stepped pointer stays fixed while the character hovers.
        for i, width in enumerate((2, 6, 10, 12, 10, 6, 2)):
            p.fillRect(i, -2 - 2 * i, width, 2, QColor("#211b31"))
            if width > 4:
                p.fillRect(i + 2, -2 - 2 * i, width - 4, 2, accent.lighter(155))
    p.restore()


class ActionCursor(QWidget):
    """A small, input-transparent companion. Animation never delays the action."""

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
        self.setFixedSize(96, 96)
        self.tip = self.rect().center()
        self.path = QPainterPath()
        self.flight = QVariantAnimation(self, duration=480)
        self.flight.setStartValue(0.0)
        self.flight.setEndValue(1.0)
        self.flight.valueChanged.connect(self.advance)
        self.idle = QTimer(self, interval=50)
        self.idle.timeout.connect(self.update)
        self.configure("Scout", "Apricot", "Float")

    def configure(self, style, color, motion):
        self.style_name = style
        self.color = color
        self.motion = motion
        if motion == "Still":
            self.idle.stop()
        elif self.isVisible():
            self.idle.start()
        self.update()

    def showEvent(self, event):
        if self.motion != "Still":
            self.idle.start()

    def hideEvent(self, event):
        self.idle.stop()

    def land(self, origin, target):
        start = self.pos() + self.tip if self.isVisible() else origin
        self.bounds = (QApplication.screenAt(target) or self.screen()).geometry()
        self.flight.stop()
        self.path = QPainterPath(QPointF(start))
        mid = (QPointF(start) + QPointF(target)) / 2
        self.path.quadTo(mid + QPointF(18, -32), QPointF(target))
        self.advance(0)
        self.show()
        desktop.pin(self)
        # macOS places a newly shown window below the menu bar. Put it back.
        self.advance(0)
        if self.motion == "Still":
            self.advance(1)
        else:
            self.flight.start()

    def advance(self, t):
        # Reach the target in 144 ms. The companion stays until the task ends.
        point = self.path.pointAtPercent(1 - max(0, 1 - t / 0.30) ** 2)
        # Keep the panel inside the display even when the pill sits in a corner.
        # Move the drawing within it so the wing tip still lands on the exact pixel.
        bounds = self.bounds
        pos = point.toPoint() - self.rect().center()
        pos.setX(max(bounds.left(), min(pos.x(), bounds.right() - self.width() + 1)))
        pos.setY(max(bounds.top(), min(pos.y(), bounds.bottom() - self.height() + 1)))
        self.tip = point.toPoint() - pos
        self.move(pos)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.translate(self.tip)
        draw_cursor(
            p,
            self.style_name,
            self.color,
            self.motion,
            monotonic() / 3.2 % 1,
            left=self.tip.x() > 52,
            below=self.tip.y() < 43,
        )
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
        self.marks = deque(maxlen=4)
        self.persistent = False
        self.scroll_monitor = None
        self.follow = QTimer(self, singleShot=True, interval=55)
        self.follow.timeout.connect(self.follow_controls)
        self.origin = QPointF()
        self.stroke = QVariantAnimation(self, duration=760)
        self.stroke.setStartValue(0.0)
        self.stroke.setEndValue(1.0)
        self.stroke.valueChanged.connect(lambda _: self.update())
        self.hover = QVariantAnimation(self, duration=2300)
        self.hover.setStartValue(0.0)
        self.hover.setEndValue(1.0)
        self.hover.valueChanged.connect(self.pulse)
        self.stroke.finished.connect(self.hover.start)
        self.hotspot = QRectF()

    def pulse(self):
        self.update(self.hotspot.adjusted(-48, -48, 48, 48).toAlignedRect())

    def hideEvent(self, event):
        self.stroke.stop()
        self.hover.stop()
        self.expiry.stop()
        self.stop_tracking()
        self.marks.clear()
        super().hideEvent(event)

    def stop_tracking(self):
        self.follow.stop()
        if self.scroll_monitor is not None:
            from AppKit import NSEvent

            NSEvent.removeMonitor_(self.scroll_monitor)
            self.scroll_monitor = None

    def track_control(self, action):
        if sys.platform != "darwin" or QApplication.platformName() != "cocoa":
            return None
        from AppKit import NSEvent, NSEventMaskScrollWheel

        def scrolled(event):
            if not self.follow.isActive():
                self.follow.start()

        if self.scroll_monitor is None:
            self.scroll_monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                NSEventMaskScrollWheel, scrolled
            )
        target = self.point(action.x, action.y)
        if action.kind in ("box", "highlight", "underline"):
            target = (target + self.point(action.x2, action.y2)) / 2
        elif action.kind == "arrow":
            target = self.point(action.x2, action.y2)
        if desktop.permissions()[0]:
            return desktop.MacAnchor(self.mapToGlobal(target).toTuple())
        return None

    def follow_controls(self):
        if self.persistent or not self.isVisible():
            return
        visible = deque(maxlen=self.marks.maxlen)
        for action, anchor, _ in self.marks:
            offset = anchor.offset() if anchor else None
            if offset is not None:
                visible.append((action, anchor, QPointF(*offset)))
        self.marks = visible
        if self.marks:
            self.update()
        else:
            self.hide()

    def mark(self, action, persistent=False, *, origin=None, screen=None):
        self.setGeometry((screen or QApplication.primaryScreen()).geometry())
        self.expiry.stop()
        self.stroke.stop()
        self.hover.stop()
        # Never mix an approval with explanatory drawings.
        if persistent or self.persistent:
            self.stop_tracking()
            self.marks.clear()
        self.persistent = persistent
        if self.marks and not self.hotspot.isEmpty():
            self.origin = self.hotspot.center()
        elif origin is not None:
            self.origin = QPointF(self.mapFromGlobal(origin))
        else:
            self.origin = QPointF(self.width() / 2, 32)
        self.hotspot = QRectF()
        anchor = None if persistent else self.track_control(action)
        self.marks.append((action, anchor, QPointF()))
        self.show()
        self.raise_()
        desktop.pin(self, hide_from_capture=False)
        if not persistent:
            self.stroke.start()
            self.expiry.start(12000)
        self.update()

    def point(self, x, y):
        return QPointF(x * (self.width() - 1) / 1000, y * (self.height() - 1) / 1000)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        font = QApplication.font()
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        labels = []
        colors = ("#ff7995", "#54e2ce", "#c4a7ff", "#ffd477")
        for index, (action, anchor, offset) in enumerate(self.marks):
            latest = index == len(self.marks) - 1
            color = QColor("#ffc16e" if self.persistent else colors[index])
            phase = 1.0
            if latest and self.stroke.state() == QVariantAnimation.Running:
                phase = self.stroke.currentValue()
            progress = 1 - min(1, (1 - phase) / 0.68) ** 2
            p.save()
            p.translate(offset)
            bounds = self.draw_mark(p, action, color, progress).translated(offset)
            p.restore()
            if self.rect().contains(bounds.center().toPoint()):
                if latest:
                    self.hotspot = bounds
                labels.append(self.callout(p, action, bounds, color, phase, labels, latest))
        p.end()

    def fly(self, p, target, color, phase):
        """Glide leaves the strip in an arc and lands beside the control."""
        path = QPainterPath(self.origin)
        mid = (self.origin + target) / 2
        bend = min(140, (target - self.origin).manhattanLength() * 0.20)
        mid.setX(mid.x() + (bend if mid.x() < self.width() / 2 else -bend))
        mid.setY(max(30, mid.y() - bend * 0.55))
        path.quadTo(mid, target)
        t = phase * phase * (3 - 2 * phase)
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for i in range(1, 8):
            p.setOpacity((1 - i / 8) * (1 - t))
            pos = path.pointAtPercent(max(0, t - i * 0.024))
            p.drawEllipse(pos, 4 - i * 0.4, 4 - i * 0.4)
        p.translate(path.pointAtPercent(t))
        p.setOpacity(min(1, (1 - phase) * 5))
        tilt = 16 if target.x() > self.origin.x() else -16
        glider(p, QRectF(-22, -22, 44, 44), tilt=tilt * sin(pi * phase))
        p.restore()

    def draw_mark(self, p, action, color, progress):
        start = self.point(action.x, action.y)
        path = QPainterPath()
        p.setPen(Qt.NoPen)
        tint = QColor(color)
        tint.setAlpha(round((84 if action.kind == "highlight" else 28) * progress))
        if action.kind in ("box", "highlight"):
            rect = QRectF(start, self.point(action.x2, action.y2)).normalized()
            path.addRoundedRect(rect, 8, 8)
            p.fillPath(path, tint)
        elif action.kind in ("arrow", "drag", "underline"):
            end = self.point(action.x2, action.y2)
            tip = start + (end - start) * progress
            path.moveTo(start)
            path.lineTo(tip)
            if action.kind != "underline":
                angle = atan2(end.y() - start.y(), end.x() - start.x())
                for delta in (-0.52, 0.52):
                    path.moveTo(tip)
                    path.lineTo(tip - QPointF(15 * cos(angle + delta), 15 * sin(angle + delta)))
        elif action.kind in ("point", "label"):
            half = min(85, max(14, p.fontMetrics().horizontalAdvance(action.text) / 2 + 6))
            return QRectF(start.x() - half, start.y() - 15, 2 * half, 30)
        else:
            radius = 25
            if action.kind == "circle":
                radius = max(
                    radius, min(95, p.fontMetrics().horizontalAdvance(action.text) / 2 + 22)
                )
            circle = QRectF(start.x() - radius, start.y() - 25, radius * 2, 50)
            path.arcMoveTo(circle, 105)
            path.arcTo(circle, 105, -360 * progress)
        p.setBrush(Qt.NoBrush)
        shadow = QColor(41, 23, 49, 170)
        for ink, width in [(shadow, 5), (color, 3)]:
            pen = QPen(ink, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            if action.kind in ("box", "highlight") and progress < 1:
                length = path.length() / width
                pen.setDashPattern([max(0.01, length * progress), length + 1])
            p.setPen(pen)
            p.drawPath(path)
        if action.kind in ("drag", "arrow"):
            return QRectF(start.x() - 3, start.y() - 3, 6, 6)
        return path.boundingRect()

    def callout(self, p, action, bounds, color, phase, labels, latest):
        title = p.fontMetrics().elidedText(
            action.describe(), Qt.ElideRight, min(330, self.width() - 70)
        )
        width = p.fontMetrics().horizontalAdvance(title) + (50 if latest else 24)
        x, y = bounds.center().toTuple()
        gap = 40
        candidates = [
            QRectF(x - width / 2, bounds.bottom() + gap, width, 32),
            QRectF(x - width / 2, bounds.top() - gap - 32, width, 32),
            QRectF(bounds.right() + gap, y + 12, width, 32),
            QRectF(bounds.left() - gap - width, y + 12, width, 32),
        ]
        safe = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        for rect in candidates:
            rect.moveLeft(max(8, min(rect.left(), safe.right() - width)))
            rect.moveTop(max(8, min(rect.top(), safe.bottom() - rect.height())))
            if not rect.intersects(bounds) and not any(rect.intersects(other) for other in labels):
                break

        def nearest(box, point):
            return QPointF(
                max(box.left(), min(box.right(), point.x())),
                max(box.top(), min(box.bottom(), point.y())),
            )

        end = nearest(bounds, rect.center())
        begin = nearest(rect.adjusted(8, 8, -8, -8), end)
        if phase < 0.60:
            self.fly(p, end, color, phase / 0.60)
        reveal = max(0, min(1, (phase - 0.42) / 0.40))
        p.save()
        p.setOpacity(reveal)
        bob = 0
        if latest and self.hover.state() == QVariantAnimation.Running:
            t = self.hover.currentValue()
            bob = sin(t * 3 * pi) ** 2 * (1 - t)
            if action.kind in ("point", "label", "circle"):
                spread = 13 * bob
                halo = QColor(color)
                halo.setAlphaF(bob * 0.8)
                p.setPen(QPen(halo, 2.5))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(bounds.adjusted(-spread, -spread, spread, spread))
        tip = end + (begin - end) * ((1 - reveal) * 0.6 + bob * 0.17)
        p.setPen(QPen(color, 2))
        p.drawLine(begin, tip)
        if latest or action.kind in ("point", "label"):
            p.save()
            p.translate(tip)
            p.rotate(atan2(begin.y() - end.y(), begin.x() - end.x()) * 180 / pi)
            pointer = QPainterPath(QPointF())
            pointer.lineTo(23, -10)
            pointer.lineTo(18, 0)
            pointer.lineTo(23, 10)
            pointer.closeSubpath()
            p.setPen(QPen(QColor("#33273f"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(color)
            p.drawPath(pointer)
            p.restore()
        p.setPen(QPen(color, 1.5))
        p.setBrush(QColor("#272033"))
        p.drawRoundedRect(rect, 12, 12)
        if latest:
            glider(p, QRectF(rect.left() + 8, rect.top() + 5, 23, 22), tilt=-9)
        p.setPen(QColor(INK))
        p.drawText(rect.adjusted(36 if latest else 12, 0, -10, 0), Qt.AlignVCenter, title)
        p.restore()
        return rect
