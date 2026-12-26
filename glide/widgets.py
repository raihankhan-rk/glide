"""Desktop controls. All text from models and users is rendered as plain text."""

import sys
from time import monotonic

from PySide6.QtCore import (
    Qt,
    QEasingCurve,
    QPoint,
    QRect,
    QRectF,
    QSize,
    QVariantAnimation,
    Signal,
    QTimer,
)
from PySide6.QtGui import QColor, QPainter, QRegion, QPainterPath, QLinearGradient, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QLabel,
    QLineEdit,
    QScrollArea,
    QStackedWidget,
    QWidget,
)
from .art import (
    Orb,
    Waveform,
    card,
    icon,
    ACCENT,
    INK,
    MUTED,
    RED,
    CURSOR_COLORS,
    CURSOR_STYLES,
    CURSOR_MOTIONS,
    draw_cursor,
)

TALK_KEYS = "⌃ ⌥ Space" if sys.platform == "darwin" else "Ctrl + Alt + Space"
TYPE_KEYS = "⌃ ⌥ ⇧ Space" if sys.platform == "darwin" else "Ctrl + Alt + Shift + Space"

STYLE = """
QWidget {color:#f9f5f4; font-size:14px;}
QWidget#window, QWidget#page {background:#18171c;}
QFrame#rail {background:#201e25;border-right:1px solid #35333d;}
QLabel#brand {font-size:21px;font-weight:700;}
QLabel#section {font-size:25px;font-weight:700;}
QLabel#category {font-size:12px;color:#a7a1b2;font-weight:600;padding-left:12px;}
QLabel#warning {color:#ffbd99;font-weight:600;font-size:13px;}
QLabel#caption {color:#d4befc;font-weight:600;font-size:13px;}
QLabel#keycap {border-radius:6px;background:#2f2b37;border:1px solid #35333d;padding:3px 7px;font-size:12px;}
QMenu {background:#232129;color:#f9f5f4;}
QMenu::item:selected {background:#463854;}
QToolTip {color:#f9f5f4;background:#2c2933;padding:6px;border:1px solid #35333d;}
QLabel#small, QLabel#hint {font-size:12px;color:#bcb6c5;}
QLabel#hint {font-size:13px;}
QLabel#heading {font-size:15px;font-weight:600;color:#f7f3fc;}
QLabel#title {font-size:20px;font-weight:600;}
QLabel#name {font-weight:600;font-size:13px;}
QLabel#error {color:#ff989c;}
QLabel#good {color:#95dcbe;font-size:13px;}
QLabel#bubble, QLabel#error {background:transparent;}
QLabel#bubble {font-size:15px;}
QLabel#meta {font-size:12px;color:#bcb6c5;}
QPushButton {border:0;background:transparent;padding:0;border-radius:9px;color:#e3dfed;font-weight:500;font-size:13px;}
QPushButton:hover {background:#35313f;}
QPushButton:pressed {background:#423a4d;}
QPushButton:focus {border:1px solid #d4befc;}
QPushButton:disabled {color:#898491;}
QPushButton[role="nav"] {text-align:left;padding-left:12px;font-size:14px;color:#c7c1d2;}
QPushButton[role="nav"]:checked {background:#40364e;color:#f5eaff;font-weight:600;border:1px solid #51455e;}
QPushButton[role="nav"]:hover:!checked {background:#2a2731;}
QPushButton[role="primary"], QPushButton[role="round"] {background:#ffbd99;color:#30212c;font-weight:600;border-radius:10px;padding:0 14px;}
QPushButton[role="primary"]:hover, QPushButton[role="round"]:hover {background:#ffcfb6;}
QPushButton[role="primary"]:pressed {background:#e5ac91;}
QPushButton[role="round"] {border-radius:15px;padding:0;}
QPushButton[role="active"] {background:#453854;border-radius:15px;}
QPushButton[role="endVoice"] {background:#494452;border-radius:13px;}
QPushButton[role="endVoice"]:hover {background:#ad434e;}
QLabel#voiceStatus {color:#ffffff;font-size:13px;font-weight:600;}
QLabel#recording {background:#85e5b7;border-radius:4px;}
QLabel#voiceStatus[active="true"] {color:#a3efcc;}
QLabel#progress {color:#ffbd99;font-size:12px;font-weight:600;}
QPushButton[role="quick"] {background:#41384c;border-radius:14px;}
QPushButton[role="quick"]:hover {background:#605174;}
QPushButton[role="type"] {background:#d4befc;border-radius:12px;color:#30212c;font-weight:600;padding:0 14px;}
QLabel#transcript {color:#e2d8ff;font-size:13px;}
QPushButton[role="halt"] {background:#4c282e;border-radius:13px;}
QPushButton[role="halt"]:hover {background:#67343d;}
QPushButton[role="soft"] {background:#2c2933;border:1px solid #484450;padding:0 12px;}
QPushButton[role="soft"]:hover {background:#3b3546;border-color:#8d75ae;}
QPushButton[role="soft"]:disabled {color:#a6a2b0;background:#29262d;}
QPushButton[role="soft"]:focus {border-color:#d4befc;}
QFrame#choices {background:#18171c;border-radius:10px;}
QFrame#choices QPushButton {padding:0 11px;border-radius:8px;border:1px solid transparent;}
QFrame#choices QPushButton:hover {background:#2e2a37;}
QFrame#choices QPushButton:checked {background:#463854;border-color:#635079;color:#f0e4ff;}
QFrame#choices QPushButton:focus {border-color:#c9abef;}
QPushButton[role="danger"] {background:#4c282e;color:#ff989c;padding:0 12px;}
QPushButton[role="danger"]:hover {background:#67343d;}
QFrame#line {background:#37353d;}
QFrame#group {background:#212026;border:1px solid #35333d;border-radius:15px;}
QLineEdit, QComboBox {placeholder-text-color:#a9a1b7;border:1px solid #43404b;background:#19181e;border-radius:8px;padding:8px 10px;selection-background-color:#504068;selection-color:#f9f5f4;}
QLineEdit:focus, QComboBox:focus {border-color:#b69bda;background:#201e25;}
QComboBox::drop-down {border:0;width:22px;}
QComboBox QAbstractItemView {background:#2c2933;border:1px solid #35333d;selection-background-color:#453950;selection-color:#f9f5f4;}
QLineEdit#prompt {background:transparent;border:0;font-size:16px;padding:0;}
QScrollArea,QScrollArea>QWidget {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:7px;}
QScrollBar::handle:vertical {background:#544e61;border-radius:3px;min-height:24px;}
QScrollBar::add-line,QScrollBar::sub-line {height:0px;}
QCheckBox {spacing:9px;font-size:14px;}
QCheckBox:disabled {color:#a49faf;}
"""


class Switch(QCheckBox):
    """Keep the native checkbox's keyboard and accessibility semantics."""

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 54, 26)

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(INK if self.isEnabled() else MUTED))
        words = self.rect().adjusted(0, 0, -50, 0)
        p.drawText(words, Qt.AlignLeft | Qt.AlignVCenter, self.text())
        if not self.isEnabled():
            p.setOpacity(0.52)
        p.setPen(Qt.NoPen)
        track = QRectF(self.width() - 38, (self.height() - 20) / 2, 36, 20)
        if self.hasFocus():
            p.setBrush(QColor("#cdbcf8"))
            p.drawRoundedRect(track.adjusted(-2, -2, 2, 2), 12, 12)
        p.setBrush(QColor(ACCENT if self.isChecked() else "#5d5967"))
        p.drawRoundedRect(track, 10, 10)
        p.setBrush(QColor("#302539") if self.isChecked() else Qt.white)
        p.drawEllipse(
            track.adjusted(18 if self.isChecked() else 2, 2, -2 if self.isChecked() else -18, -2)
        )
        p.end()


class ModelPicker(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        icon("chevron").paint(p, self.width() - 22, (self.height() - 14) // 2, 14, 14)
        p.end()


def choices(options, selected, choose):
    """A single selection among related options."""
    frame = QFrame(objectName="choices")
    items = row(spacing=1)
    items.setContentsMargins(3, 3, 3, 3)
    for value, title in options:
        item = button(title, lambda checked, value=value: choose(value), width=0, height=29)
        item.setCheckable(True)
        item.setAutoExclusive(True)
        item.setChecked(value == selected)
        items.addWidget(item)
    frame.setLayout(items)
    return frame


def row(*items, spacing=6):
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


def row_widget(*items, spacing=6):
    widget = QWidget()
    widget.setLayout(row(*items, spacing=spacing))
    return widget


def stack(parent, sides=0, top=0, gap=10):
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(sides, top, sides, top)
    layout.setSpacing(gap)
    return layout


def label(text="", style="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    widget.setWordWrap(wrap)
    if wrap:
        widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return widget


def button(title, call, symbol=None, role="", width=30, height=30, tip="", color=MUTED):
    btn = QPushButton(title)
    btn.setProperty("role", role)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setAccessibleName(tip or title)
    if width:
        btn.setFixedWidth(width)
    btn.setFixedHeight(height)
    if symbol:
        btn.setIcon(icon(symbol, color))
        btn.setIconSize(QSize(17, 17))
    if tip:
        btn.setToolTip(tip)
    btn.clicked.connect(call)
    return btn


def line():
    divider = QFrame(objectName="line")
    divider.setFixedHeight(1)
    return divider


def group(*rows):
    """A rounded card holding a few settings rows."""
    frame = QFrame(objectName="group")
    layout = stack(frame, 18, 16, 14)
    for item in rows:
        if isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return frame


def restyle(btn, role):
    btn.setProperty("role", role)
    btn.style().unpolish(btn)
    btn.style().polish(btn)


def line_vertical():
    divider = QFrame(objectName="line")
    divider.setFixedSize(1, 18)
    return divider


class StatusCopy(QWidget):
    """A read-only status indicator on each additional Mac display."""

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
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.orb = Orb(28)
        self.status = label("", "caption")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 12, 4)
        layout.addWidget(self.orb)
        layout.addWidget(self.status)

    def sync(self, bar, area):
        text = bar.progress.text() if bar.orb.busy else bar.voice_label.text()
        if bar.actions_shown or bar.bubble.isVisible():
            text = bar.caption.text() if bar.actions_shown else bar.text.text()
        text = self.status.fontMetrics().elidedText(" ".join(text.split()), Qt.ElideRight, 315)
        self.status.setText(text or "Milo")
        self.orb.animate(bar.orb.busy, bar.orb.voice)
        self.adjustSize()
        self.move(area.center().x() - self.width() // 2, area.top() + 6)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor("#272033"))
        painter.setPen(QColor("#58436b"))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 18, 18)
        painter.end()


class Bar(QWidget):
    """The pill under the notch. A small orb at rest; a text bar when called."""

    changed = Signal()
    MARGIN = 14
    WIDTH = 524
    HEIGHT = 58
    CHIP = 40

    def __init__(self, controller):
        super().__init__(
            None,
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Glide")
        self.controller = controller
        self.open = 0.0
        self.side = 0
        self.task_side = None
        self.drag = None
        self.orb = Orb(32)
        self.orb.setParent(self)
        self.orb.setCursor(Qt.PointingHandCursor)
        self.orb.setToolTip(f"Type  ·  {TYPE_KEYS}")
        self.orb.mousePressEvent = self.mousePressEvent
        self.orb.mouseMoveEvent = self.mouseMoveEvent
        self.orb.mouseReleaseEvent = self.mouseReleaseEvent
        self.voice_label = label("", "voiceStatus")
        self.live_dot = label("", "recording")
        self.live_dot.setFixedSize(8, 8)
        self.live_dot.hide()
        self.heard = label("", "transcript")
        self.heard.hide()
        self.heard_timer = QTimer(self, singleShot=True, interval=10000)
        self.reveal = QVariantAnimation(self, duration=190)
        self.reveal.setEasingCurve(QEasingCurve.OutCubic)
        self.reveal.valueChanged.connect(self.resize_transcript)
        self.reveal.finished.connect(self.transcript_resized)
        self.heard_timer.timeout.connect(self.fold_transcript)
        self.end_voice = button(
            "", controller.microphone, "stop", "endVoice", 26, 26, "Stop listening", "#ffffff"
        )
        self.end_voice.setIconSize(QSize(14, 14))
        self.quick_mic = button(
            "", controller.microphone, "wave", "quick", 28, 28, f"Talk  ·  {TALK_KEYS}", ACCENT
        )
        self.quick_mic.setParent(self)
        self.progress = label("Thinking", "progress")
        self.progress.hide()
        self.stop_work = button(
            "", controller.cancel, "stop", "halt", 26, 26, "Stop task  ·  Esc twice", RED
        )
        self.stop_work.hide()
        self.wave = Waveform(self.orb, dark=True)
        self.voice_chip = row_widget(
            self.live_dot,
            self.voice_label,
            self.progress,
            self.heard,
            self.wave,
            self.end_voice,
            self.stop_work,
            spacing=8,
        )
        self.voice_chip.setParent(self)
        self.voice_chip.layout().setContentsMargins(50, 0, 8, 0)
        self.voice_chip.hide()
        self.orb.raise_()
        self.focus_requested = False
        self.tools = QWidget(self)
        self.edit = QLineEdit(objectName="prompt")
        self.edit.setMaxLength(1800)
        self.edit.setAccessibleName("Ask Milo")
        self.edit.returnPressed.connect(controller.submit)
        self.mic = button("", controller.microphone, "mic", "", 30, 30, "Talk")
        self.send = button("", controller.submit, "send", "round", 30, 30, "Run", color="#30212c")
        self.halt = button("", controller.cancel, "stop", "halt", 30, 30, "Stop", color=RED)
        self.halt.hide()
        self.more = button("", controller.preferences, "settings", "", 30, 30, "Settings")
        self.shut = button("", controller.minimize, "minus", "", 30, 30, "Minimize")
        self.input_wave = Waveform(self.orb, dark=True)
        self.input_wave.hide()
        self.input_state = label("", "progress")
        self.input_state.hide()
        tools = row(
            self.edit,
            self.input_state,
            self.input_wave,
            self.mic,
            line_vertical(),
            self.more,
            self.shut,
            self.send,
            self.halt,
            spacing=4,
        )
        tools.setContentsMargins(0, 0, 0, 0)
        self.tools.setLayout(tools)
        self.bubble = QWidget(self)
        body = stack(self.bubble, 18, 14, 8)
        self.caption = label("", "caption")
        self.reply_heard = label("", "transcript", True)
        self.reply_heard.hide()
        self.text = label("", "bubble", True)
        self.meta = label("", "meta")
        self.accept = button("Approve", controller.approve, role="primary", width=0, height=32)
        self.reject = button("Stop", controller.cancel, role="soft", width=0, height=32)
        self.dismiss = button("", self.say, "close", "", 24, 24, "Dismiss")
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setWidget(self.text)
        self.text.setAutoFillBackground(False)
        body.addLayout(row(self.caption, None, self.meta, self.dismiss, spacing=8))
        body.addWidget(self.reply_heard)
        body.addWidget(self.area)
        self.actions = row_widget(None, self.reject, self.accept, spacing=8)
        self.actions.setFixedHeight(32)
        body.addWidget(self.actions)
        self.bubble.hide()
        self.motion = QVariantAnimation(self, duration=240)
        self.motion.setEasingCurve(QEasingCurve.OutQuart)
        self.motion.valueChanged.connect(self.slide)
        self.compact_timer = QTimer(self, singleShot=True, interval=10000)
        self.compact_timer.timeout.connect(self.compact_reply)
        self.arrange()

    def compact_reply(self):
        if not self.underMouse() and not self.edit.hasFocus() and not self.actions_shown:
            self.expand(False)

    def focus_prompt(self):
        if self.tools.isVisible():
            self.edit.setFocus()
        else:
            self.focus_requested = True

    def transcript(self, words):
        """Show the exact request used, without changing the user's draft."""
        self.heard.setText(self.heard.fontMetrics().elidedText(words, Qt.ElideRight, 216))
        self.heard.setToolTip(words)
        self.heard.show()
        if self.text.text():
            # The expanded reply hides the compact chip, and a draft hides the placeholder.
            self.reply_heard.setText(
                self.reply_heard.fontMetrics().elidedText(words, Qt.ElideRight, 795)
            )
            self.reply_heard.show()
            self.reply_heard.setToolTip(words)
        if self.open == 0:
            self.edit.setPlaceholderText(words)
            self.reveal.setStartValue(0)
            self.reveal.setEndValue(
                self.heard.fontMetrics().horizontalAdvance(self.heard.text()) + 2
            )
            self.reveal.start()
        if not self.orb.busy:
            self.heard_timer.start()
        self.arrange()

    def resize_transcript(self, width):
        self.heard.setFixedWidth(width)
        self.arrange()

    def fold_transcript(self):
        if not self.voice_chip.isVisible():
            self.clear_transcript()
            return
        self.reveal.setStartValue(self.heard.width())
        self.reveal.setEndValue(0)
        self.reveal.start()

    def transcript_resized(self):
        if self.reveal.endValue() == 0:
            self.clear_transcript()

    def clear_transcript(self):
        if self.heard.isHidden():
            return
        self.reveal.stop()
        self.heard_timer.stop()
        self.heard.hide()
        self.heard.clear()
        self.heard.setToolTip("")
        self.reply_heard.hide()
        self.reply_heard.clear()
        self.reply_heard.setToolTip("")
        self.controller.placeholder()
        self.arrange()

    def voice_status(self, status):
        if self.voice_label.text() == status:
            return
        if not status and not self.orb.busy:
            self.clear_transcript()
        self.voice_label.setText(status)
        self.voice_label.setProperty("active", status == "Listening")
        self.voice_label.style().unpolish(self.voice_label)
        self.voice_label.style().polish(self.voice_label)
        self.live_dot.setVisible(status == "Listening")
        self.live_dot.setToolTip("Microphone active")
        self.wave.setVisible(status == "Listening")
        self.input_state.setText("Mic on" if status == "Listening" else status)
        self.input_state.setVisible(bool(status))
        self.input_wave.setVisible(status == "Listening")
        self.voice_chip.setToolTip(
            "Check microphone access, mute and input device." if status == "Check mic" else ""
        )
        self.orb.animate(self.orb.busy, status)
        self.edit.setPlaceholderText(status)
        self.arrange()

    def capsule(self):
        full = self.WIDTH - 2 * self.MARGIN
        active = self.orb.voice or self.orb.busy
        chip = 38 if self.orb.busy else 44 if active else self.CHIP
        compact = min(full, self.voice_chip.sizeHint().width()) if active else 86
        width = compact + (full - compact) * self.open
        height = chip + (self.HEIGHT - chip) * self.open
        side = self.position_side()
        left = (
            self.MARGIN
            if side < 0
            else self.WIDTH - self.MARGIN - width
            if side > 0
            else (self.WIDTH - width) / 2
        )
        return QRectF(left, self.MARGIN, width, height)

    def arrange(self):
        pill = self.capsule().toRect()
        compact_voice = bool((self.orb.voice or self.orb.busy) and self.open == 0)
        self.quick_mic.setVisible(not compact_voice and self.open == 0)
        self.quick_mic.move(pill.right() - 34, pill.top() + 6)
        self.voice_chip.setVisible(compact_voice)
        if compact_voice:
            self.voice_chip.setGeometry(pill)
        size = 32 if self.orb.busy else 42
        self.orb.setFixedSize(size, size)
        self.orb.move(
            pill.left() + (pill.height() - self.orb.width()) // 2 + 5,
            pill.top() + (pill.height() - self.orb.height()) // 2,
        )
        shown = self.open > 0.86
        self.tools.setVisible(shown)
        if shown:
            if self.focus_requested:
                self.edit.setFocus()
                self.focus_requested = False
            self.tools.setGeometry(pill.adjusted(61, 0, -12, 0))
        height = self.MARGIN * 2 + pill.height()
        region = QRegion(pill.adjusted(-self.MARGIN, -self.MARGIN, self.MARGIN, self.MARGIN))
        replying = bool(self.text.text()) and self.open > 0
        self.bubble.setVisible(self.open >= 0.99 and replying)
        if replying:
            width = self.WIDTH - 2 * self.MARGIN
            lines = min(190, max(22, self.text.heightForWidth(width - 44) + 4))
            self.area.setFixedHeight(lines)
            tall = (
                lines
                + 30
                + 8
                + (self.caption.sizeHint().height() + 40 if self.actions_shown else 24)
            )
            if not self.reply_heard.isHidden():
                tall += self.reply_heard.heightForWidth(width - 36) + 8
            box = QRect(self.MARGIN, self.MARGIN + pill.height(), width, tall)
            self.bubble.setGeometry(box)
            height += round(tall * self.open)
            region += QRegion(box.adjusted(-self.MARGIN, -4, self.MARGIN, self.MARGIN))
        self.setFixedSize(self.WIDTH, height)
        # Everything outside the two cards stays click-through for the apps underneath.
        self.setMask(region)
        self.place()
        self.update()

    def position_side(self):
        overlay = self.controller.overlay
        if (
            self.bubble.isVisible()
            and overlay.isVisible()
            and not overlay.persistent
            and overlay.marks
        ):
            mark = overlay.marks[-1][0]
            if mark.y <= 300:
                return -1 if mark.x > 500 else 1
        return self.side if self.task_side is None else self.task_side

    def uncover(self, action):
        screen = self.controller.display.geometry()
        points = [(action.x, action.y)]
        if action.kind == "drag":
            points.append((action.x2, action.y2))
        for x, y in points:
            target = QPoint(
                screen.left() + round(x * (screen.width() - 1) / 1000),
                screen.top() + round(y * (screen.height() - 1) / 1000),
            )
            if self.mask().contains(self.mapFromGlobal(target)):
                self.task_side = -1 if x > 500 else 1
                self.arrange()
                return True
        return False

    def place(self):
        area = self.controller.display.availableGeometry()
        side = self.position_side()
        x = (
            area.left() + 4
            if side < 0
            else area.right() - self.WIDTH - 3
            if side > 0
            else area.center().x() - self.WIDTH // 2
        )
        self.move(x, area.top() - self.MARGIN + 6)

    def slide(self, value):
        self.open = value
        self.arrange()

    def collapse_for_task(self):
        # A local action may arrive before the closing animation's first frame.
        self.motion.stop()
        self.focus_requested = False
        self.slide(0.0)

    def expand(self, yes=True):
        self.compact_timer.stop()
        if not yes:
            self.focus_requested = False
        self.motion.stop()
        if self.open == float(yes):
            return
        self.motion.setStartValue(self.open)
        self.motion.setEndValue(1.0 if yes else 0.0)
        self.motion.start()

    actions_shown = False
    approve_label = ""

    def say(self, message="", error=False, meta="", approve="", *, compact=False):
        """Show a bubble under the pill: a reply, an error, or a step waiting for approval."""
        self.compact_timer.stop()
        self.clear_transcript()
        message = message if isinstance(message, str) else ""
        self.approve_label = approve
        review = approve == "Approve"
        self.caption.setText(
            "Waiting for you"
            if review
            else "Walkthrough"
            if approve
            else "Needs attention"
            if error
            else "Milo"
        )
        self.caption.setObjectName("warning" if approve == "Approve" or error else "caption")
        self.caption.style().unpolish(self.caption)
        self.caption.style().polish(self.caption)
        self.text.setText(message)
        self.area.verticalScrollBar().setValue(0)
        self.text.setObjectName("error" if error else "bubble")
        self.text.style().unpolish(self.text)
        self.text.style().polish(self.text)
        self.meta.setText(meta)
        self.accept.setText("Allow" if review else approve)
        self.accept.setAccessibleName("Allow" if review else approve)
        self.reject.setText("Deny" if review else "Stop")
        self.reject.setAccessibleName("Deny" if review else "Stop")
        self.accept.setVisible(bool(approve))
        self.reject.setVisible(bool(approve))
        self.dismiss.setVisible(not approve)
        self.actions_shown = bool(approve)
        self.halt.setVisible(self.orb.busy and not approve)
        self.actions.setVisible(bool(approve))
        self.meta.setVisible(bool(meta))
        if compact:
            self.collapse_for_task()
        elif message:
            # Also reverses a collapse that is still animating.
            self.expand()
            if not approve and not error and self.controller.overlay.isVisible():
                self.compact_timer.start()
        self.arrange()
        self.changed.emit()

    def working(self, busy, listening=False):
        if not busy:
            self.task_side = None
        self.progress.setVisible(busy)
        self.voice_label.setVisible(not busy)
        self.stop_work.setVisible(busy)
        self.end_voice.setVisible(not busy)
        self.voice_chip.layout().setContentsMargins(42 if busy else 50, 0, 8, 0)
        if busy and not self.orb.busy:
            self.progress.setText("Thinking")
        self.send.setVisible(not busy)
        self.halt.setVisible(busy and not self.actions_shown)
        self.orb.animate(busy, self.voice_label.text())
        self.orb.setToolTip("Stop task  ·  Esc twice" if busy else f"Type  ·  {TYPE_KEYS}")
        self.arrange()
        restyle(self.mic, "active" if listening else "")
        self.mic.setToolTip(("Stop listening" if listening else "Talk") + "  ·  " + TALK_KEYS)
        self.mic.setAccessibleName(self.mic.toolTip())
        self.mic.setIcon(icon("wave" if listening else "mic", ACCENT if listening else MUTED))

    def task_status(self, status):
        self.progress.setText(self.progress.fontMetrics().elidedText(status, Qt.ElideRight, 94))
        self.progress.setToolTip(status)
        self.arrange()

    def paintEvent(self, event):
        p = QPainter(self)
        pill = self.capsule()
        surface = pill.adjusted(0, 0, 0, max(0, self.height() - self.MARGIN * 2 - pill.height()))
        card(p, surface, min(surface.height() / 2, 22))
        if self.bubble.isVisible():
            p.fillRect(
                self.bubble.x() + 18,
                self.bubble.y(),
                self.bubble.width() - 36,
                1,
                QColor("#433c4d"),
            )
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag = (event.globalPosition().x(), False)

    def mouseMoveEvent(self, event):
        if self.drag and abs(event.globalPosition().x() - self.drag[0]) > 60:
            area = self.controller.display.availableGeometry()
            third = (event.globalPosition().x() - area.left()) / area.width()
            side = -1 if third < 0.33 else 1 if third > 0.67 else 0
            self.drag = (self.drag[0], True)
            if side != self.side:
                self.side = side
                self.arrange()

    def mouseReleaseEvent(self, event):
        moved = self.drag and self.drag[1]
        self.drag = None
        if event.button() == Qt.LeftButton and not moved and self.open < 0.5:
            if self.orb.busy:
                self.controller.cancel()
            else:
                self.controller.summon()


class CursorPreview(QWidget):
    """An enlarged view of the live desktop artwork over a pixel landscape."""

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.setFixedHeight(198)
        self.timer = QTimer(self, interval=50)
        self.timer.timeout.connect(self.update)

    def showEvent(self, event):
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 18, 18)
        p.setClipPath(path)
        sky = QLinearGradient(0, 0, 0, self.height())
        sky.setColorAt(0, QColor("#201f3d"))
        sky.setColorAt(0.64, QColor("#584986"))
        sky.setColorAt(1, QColor("#eb9a93"))
        p.fillRect(self.rect(), sky)
        for i in range(49):
            x, y = (83 * i + 19) % self.width(), (29 * i + 13) % 140
            p.fillRect(x, y, 2, 2, QColor("#90faeaff"))
            if i % 9 == 0:
                p.fillRect(x - 3, y, 8, 2, QColor("#b0faeaff"))
                p.fillRect(x, y - 3, 2, 8, QColor("#b0faeaff"))
        hills = (7, 8, 10, 11, 9, 7, 5, 6, 4, 3, 4, 3, 2, 3, 4, 6, 7, 6, 8, 7, 10, 11, 9, 7)
        foreground = (6, 5, 4, 3, 4, 5, 4, 3, 2, 1, 2, 2, 1, 1, 2, 1, 2, 3, 4, 5, 4, 5, 6, 7)
        for ink, ridge in [("#544171", hills), ("#342c54", foreground)]:
            for i, level in enumerate(ridge):
                x = i * self.width() // len(ridge)
                p.fillRect(
                    x,
                    self.height() - level * 6,
                    self.width() // len(ridge) + 1,
                    level * 6,
                    QColor(ink),
                )
        p.translate(self.width() // 2 - 62, self.height() // 2 + 56)
        p.scale(3, 3)
        draw_cursor(
            p,
            self.settings.cursor_style,
            self.settings.cursor_color,
            self.settings.cursor_motion,
            monotonic() / 3.2 % 1,
        )
        p.end()


class CursorChoice(QPushButton):
    def __init__(self, name, settings):
        super().__init__()
        self.name = name
        self.settings = settings
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.PointingHandCursor)
        if name in CURSOR_COLORS:
            self.setFixedSize(38, 38)
        else:
            self.setFixedHeight(94)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        selected = self.isChecked()
        ring = "#fef3e2" if self.hasFocus() else ACCENT if selected else "#494351"
        p.setPen(QPen(QColor(ring), 2 if selected else 1))
        if self.name in CURSOR_COLORS:
            if selected or self.hasFocus() or self.underMouse():
                p.drawEllipse(box)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(CURSOR_COLORS[self.name]))
            p.drawEllipse(box.adjusted(4, 4, -4, -4))
            if selected:
                icon("check", "#241f30").paint(p, 11, 11, 16, 16)
        else:
            p.setBrush(
                QColor("#393049" if selected else "#2d2a34" if self.underMouse() else "#232129")
            )
            p.drawRoundedRect(box, 13, 13)
            p.save()
            p.translate(self.width() // 2 - 21, 56)
            draw_cursor(p, self.name, self.settings.cursor_color, "Still", 0)
            p.restore()
            p.setPen(QColor(INK if selected else MUTED))
            p.drawText(box.adjusted(0, 56, 0, 0), Qt.AlignCenter, self.name)
        p.end()


def cursor_page(controller):
    content = QWidget()
    layout = stack(content, 4, 8, 12)
    settings = controller.settings
    preview = CursorPreview(settings)
    styles = [CursorChoice(name, settings) for name in CURSOR_STYLES]
    colors = [CursorChoice(name, settings) for name in CURSOR_COLORS]
    color_name = label(settings.cursor_color, "hint")

    def change(field, value):
        controller.setting(field, value)
        color_name.setText(settings.cursor_color)
        controller.action_cursor.configure(
            settings.cursor_style, settings.cursor_color, settings.cursor_motion
        )
        for item in styles:
            item.update()
        preview.update()

    for field, buttons in (("cursor_style", styles), ("cursor_color", colors)):
        for item in buttons:
            item.setChecked(item.name == getattr(settings, field))
            item.clicked.connect(lambda _, key=field, value=item.name: change(key, value))
    layout.addWidget(preview)
    layout.addWidget(label("Style", "heading"))
    layout.addWidget(row_widget(*styles, spacing=8))
    motions = choices(
        [(name, name) for name in CURSOR_MOTIONS],
        settings.cursor_motion,
        lambda value: change("cursor_motion", value),
    )
    layout.addWidget(
        group(
            row(label("Color"), color_name, None, *colors),
            line(),
            row(label("Motion"), None, motions),
        )
    )
    layout.addWidget(
        label(
            "Milo appears while working and steps aside for approvals and guidance.", "hint", True
        )
    )
    layout.addStretch()
    return content


class Window(QWidget):
    """Construct only the selected settings page, including on refresh."""

    def __init__(self, controller):
        super().__init__(None, Qt.Window)
        self.setObjectName("window")
        self.setWindowTitle("Glide")
        self.setMinimumSize(764, 470)
        self.resize(868, 704)
        self.tabs = QStackedWidget()
        self.buttons = []
        rail = QFrame(objectName="rail")
        rail.setFixedWidth(190)
        nav = stack(rail, 14, 24, 5)
        mark = Orb(44)
        nav.addLayout(row(mark, label("Glide", "brand"), None))
        nav.addSpacing(24)
        pages = [
            ("Home", "home", controller.home_page),
            ("Model", "model", controller.model_page),
            ("Voice", "wave", controller.voice_page),
            ("Control", "settings", controller.control_page),
            ("Cursor", "cursor", lambda: cursor_page(controller)),
            ("Echo", "echo", controller.echo_page),
            ("Call", "phone", controller.call_page),
            ("History", "clock", controller.history_page),
        ]
        self.names = [name.lower() for name, _, _ in pages]
        self.builders = [build for _, _, build in pages]
        for index, (name, symbol, _) in enumerate(pages):
            if name in ("Model", "Echo"):
                nav.addSpacing(16)
                nav.addWidget(label("Preferences" if index == 1 else "Tools", "category"))
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.tabs.addWidget(area)
            item = button(
                name,
                lambda checked, i=index: self.tabs.setCurrentIndex(i),
                symbol,
                "nav",
                0,
                38,
                color={
                    "home": "#ffbd99",
                    "model": "#bcb2ee",
                    "wave": "#efabbf",
                    "settings": "#c9c1dc",
                    "cursor": "#78d4fa",
                    "echo": "#ffbd99",
                    "phone": "#95dcbe",
                    "clock": "#b3c6fb",
                }[symbol],
            )
            item.setText("  " + name)
            item.setCheckable(True)
            item.setAutoExclusive(True)
            self.buttons.append(item)
            nav.addWidget(item)
        nav.addStretch()
        nav.addWidget(button("Quit Glide", controller.quit, "power", "nav", 0, 36))
        panel = QWidget()
        body = stack(panel, 28, 22, 10)
        self.title = label("", "section")
        body.addWidget(self.title)
        body.addWidget(self.tabs)
        self.notice = label("", "hint", True)
        self.notice.hide()
        body.addWidget(self.notice)
        self.setLayout(row(rail, panel, spacing=0))
        self.tabs.currentChanged.connect(self.select)

    @property
    def page(self):
        return self.names[self.tabs.currentIndex()]

    def select(self, index):
        self.say()
        self.refresh()

    def refresh(self):
        index = self.tabs.currentIndex()
        for i in range(self.tabs.count()):
            if i != index and self.tabs.widget(i).widget():
                self.tabs.widget(i).takeWidget().deleteLater()
        self.buttons[index].setChecked(True)
        self.title.setText(self.buttons[index].text().strip())
        area = self.tabs.currentWidget()
        page = self.builders[index]()
        page.setObjectName("page")
        old = area.takeWidget()
        if old:
            old.deleteLater()
        area.setWidget(page)

    def say(self, message="", error=False):
        self.notice.setText(message)
        self.notice.setObjectName("error" if error else "hint")
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.notice.setVisible(bool(message))
