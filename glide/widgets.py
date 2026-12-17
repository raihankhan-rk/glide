"""Native light controls. All text from models and users is rendered as plain text."""

from PySide6.QtCore import Qt, QEasingCurve, QRect, QRectF, QSize, QVariantAnimation, Signal, QTimer
from PySide6.QtGui import QColor, QPainter, QRegion
from PySide6.QtWidgets import (
    QApplication,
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
from .art import Orb, Waveform, brand, card, icon, ACCENT, INK, MUTED, RED

STYLE = """
QWidget {color:#292639; font-size:14px;}
QWidget#window, QWidget#page {background:#fcfbfa;}
QFrame#rail {background:qlineargradient(x1:0,y1:0,x2:0.45,y2:1,stop:0 #f1eff9,stop:0.63 #f5f3f8,stop:1 #f7f1f0);border-right:1px solid #e9e6ed;}
QLabel#brand {font-size:21px;font-weight:700;}
QLabel#section {font-size:25px;font-weight:700;}
QLabel#category {font-size:12px;color:#726b84;font-weight:600;padding-left:12px;}
QLabel#warning {color:#974508;font-weight:600;font-size:13px;}
QLabel#caption {color:#654dae;font-weight:600;font-size:13px;}
QLabel#keycap {border-radius:6px;background:#f7f6fa;border:1px solid #e9e6ed;padding:3px 7px;font-size:12px;}
QToolTip {color:#292639;background:white;padding:6px;border:1px solid #e9e6ed;}
QLabel#small, QLabel#hint {font-size:12px;color:#676279;}
QLabel#hint {font-size:13px;}
QLabel#heading {font-size:15px;font-weight:600;color:#383247;}
QLabel#title {font-size:20px;font-weight:600;}
QLabel#name {font-weight:600;font-size:13px;}
QLabel#error {color:#b52c35;}
QLabel#good {color:#12774f;font-size:13px;}
QLabel#bubble, QLabel#error {background:transparent;}
QLabel#bubble {font-size:15px;}
QLabel#meta {font-size:12px;color:#706b81;}
QPushButton {border:0;background:transparent;padding:0;border-radius:9px;color:#413c52;font-weight:500;font-size:13px;}
QPushButton:hover {background:#efecf5;}
QPushButton:pressed {background:#e5dfef;}
QPushButton:focus {border:1px solid #9177cf;}
QPushButton:disabled {color:#96909f;}
QPushButton[role="nav"] {text-align:left;padding-left:12px;font-size:14px;color:#484359;}
QPushButton[role="nav"]:checked {background:white;color:#513995;font-weight:600;border:1px solid #e6e0f1;}
QPushButton[role="nav"]:hover:!checked {background:#eae6f2;}
QPushButton[role="primary"], QPushButton[role="round"] {background:#654dae;color:white;font-weight:600;border-radius:10px;padding:0 14px;}
QPushButton[role="primary"]:hover, QPushButton[role="round"]:hover {background:#533e9b;}
QPushButton[role="primary"]:pressed {background:#47347d;}
QPushButton[role="round"] {border-radius:15px;padding:0;}
QPushButton[role="active"] {background:#e9e1fc;border-radius:15px;}
QPushButton[role="endVoice"] {background:#494452;border-radius:13px;}
QPushButton[role="endVoice"]:hover {background:#b52c35;}
QLabel#voiceStatus {color:#ffffff;font-size:13px;font-weight:600;}
QLabel#transcript {color:#e2d8ff;font-size:13px;}
QPushButton[role="halt"] {background:#fde8e8;border-radius:15px;}
QPushButton[role="halt"]:hover {background:#fbd5d5;}
QPushButton[role="soft"] {background:white;border:1px solid #ddd9e5;padding:0 12px;}
QPushButton[role="soft"]:hover {background:#f7f4ff;border-color:#b1a2d6;}
QPushButton[role="soft"]:disabled {color:#817b8b;background:#f8f7f9;}
QPushButton[role="soft"]:focus {border-color:#654dae;}
QFrame#choices {background:#eeebf2;border-radius:10px;}
QFrame#choices QPushButton {padding:0 11px;border-radius:8px;border:1px solid transparent;}
QFrame#choices QPushButton:hover {background:#f8f7fb;}
QFrame#choices QPushButton:checked {background:white;border-color:#e1dcea;color:#50368d;}
QFrame#choices QPushButton:focus {border-color:#9276d1;}
QPushButton[role="danger"] {background:#fde8e8;color:#b42318;padding:0 12px;}
QPushButton[role="danger"]:hover {background:#fbd5d5;}
QFrame#line {background:#eeebf1;}
QFrame#group {background:white;border:1px solid #e9e6ed;border-radius:15px;}
QLineEdit, QComboBox {border:1px solid #e3e0ea;background:#fcfbfd;border-radius:8px;padding:8px 10px;selection-background-color:#ddd3f7;selection-color:#292639;}
QLineEdit:focus, QComboBox:focus {border-color:#8067bb;background:white;}
QComboBox::drop-down {border:0;width:22px;}
QComboBox QAbstractItemView {background:white;border:1px solid #e9e6ed;selection-background-color:#efebfa;selection-color:#292639;}
QLineEdit#prompt {background:transparent;border:0;font-size:16px;padding:0;}
QScrollArea,QScrollArea>QWidget {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:7px;}
QScrollBar::handle:vertical {background:#ccc8d6;border-radius:3px;min-height:24px;}
QScrollBar::add-line,QScrollBar::sub-line {height:0px;}
QCheckBox {spacing:9px;font-size:14px;}
QCheckBox:disabled {color:#797284;}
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
        p.setBrush(QColor(ACCENT if self.isChecked() else "#c6c2d1"))
        p.drawRoundedRect(track, 10, 10)
        p.setBrush(Qt.white)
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
    """A white rounded card holding a few settings rows."""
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


class Bar(QWidget):
    """The pill under the notch. A small orb at rest; a text bar when called."""

    changed = Signal()
    MARGIN = 14
    WIDTH = 500
    HEIGHT = 54
    CHIP = 36

    def __init__(self, controller):
        super().__init__(
            None,
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("Glide")
        self.controller = controller
        self.open = 0.0
        self.side = 0
        self.drag = None
        self.orb = Orb(32)
        self.orb.setParent(self)
        self.orb.setCursor(Qt.PointingHandCursor)
        self.orb.setToolTip("Open Glide")
        self.orb.mousePressEvent = self.mousePressEvent
        self.orb.mouseMoveEvent = self.mouseMoveEvent
        self.orb.mouseReleaseEvent = self.mouseReleaseEvent
        self.voice_label = label("", "voiceStatus")
        self.heard = label("", "transcript")
        self.heard.hide()
        self.heard_timer = QTimer(self, singleShot=True, interval=3500)
        self.reveal = QVariantAnimation(self, duration=190)
        self.reveal.setEasingCurve(QEasingCurve.OutCubic)
        self.reveal.valueChanged.connect(self.resize_transcript)
        self.reveal.finished.connect(self.transcript_resized)
        self.heard_timer.timeout.connect(self.fold_transcript)
        self.end_voice = button(
            "", controller.microphone, "stop", "endVoice", 26, 26, "Stop listening", "#ffffff"
        )
        self.end_voice.setIconSize(QSize(14, 14))
        self.wave = Waveform(self.orb, dark=True)
        self.voice_chip = row_widget(
            self.voice_label, self.heard, self.wave, self.end_voice, spacing=10
        )
        self.voice_chip.setParent(self)
        self.voice_chip.layout().setContentsMargins(43, 0, 8, 0)
        self.voice_chip.hide()
        self.orb.raise_()
        self.focus_requested = False
        self.tools = QWidget(self)
        self.edit = QLineEdit(objectName="prompt")
        self.edit.setMaxLength(1800)
        self.edit.setAccessibleName("Ask Glide")
        self.edit.returnPressed.connect(controller.submit)
        self.mic = button("", controller.microphone, "mic", "", 30, 30, "Talk")
        self.send = button("", controller.submit, "send", "round", 30, 30, "Run", color="#ffffff")
        self.halt = button("", controller.cancel, "stop", "halt", 30, 30, "Stop", color=RED)
        self.halt.hide()
        self.more = button("", controller.preferences, "settings", "", 30, 30, "Settings")
        self.shut = button("", controller.minimize, "minus", "", 30, 30, "Minimize")
        tools = row(
            self.edit,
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
        self.reply_heard = label("", "hint")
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
        body.addLayout(
            row(self.caption, self.reply_heard, None, self.meta, self.dismiss, spacing=8)
        )
        body.addWidget(self.area)
        self.actions = row_widget(None, self.reject, self.accept, spacing=8)
        self.actions.setFixedHeight(32)
        body.addWidget(self.actions)
        self.bubble.hide()
        self.motion = QVariantAnimation(self, duration=190)
        self.motion.setEasingCurve(QEasingCurve.OutQuart)
        self.motion.valueChanged.connect(self.slide)
        self.arrange()

    def focus_prompt(self):
        if self.tools.isVisible():
            self.edit.setFocus()
        else:
            self.focus_requested = True

    def transcript(self, words):
        """Show the exact request used, without changing the user's draft."""
        # A wake-phrase request finishes with the input open and the mic back on standby.
        if self.voice_label.text() not in ("", "Listening"):
            return
        self.heard.setText(self.heard.fontMetrics().elidedText(words, Qt.ElideRight, 245))
        self.heard.show()
        if self.text.text():
            # The expanded reply hides the compact chip, and a draft hides the placeholder.
            self.reply_heard.setText(
                self.reply_heard.fontMetrics().elidedText(words, Qt.ElideRight, 220)
            )
            self.reply_heard.show()
        else:
            self.edit.setPlaceholderText(words)
            self.reveal.setStartValue(0)
            self.reveal.setEndValue(
                self.heard.fontMetrics().horizontalAdvance(self.heard.text()) + 2
            )
            self.reveal.start()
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
        self.reply_heard.hide()
        self.reply_heard.clear()
        self.controller.placeholder()
        self.arrange()

    def voice_status(self, status):
        if self.voice_label.text() == status:
            return
        self.clear_transcript()
        self.voice_label.setText(status)
        self.wave.setVisible(status == "Listening")
        self.voice_chip.setToolTip(
            "Check microphone access, mute and input device." if status == "Check mic" else ""
        )
        self.orb.animate(self.orb.busy, status)
        self.edit.setPlaceholderText(status)
        self.arrange()

    def capsule(self):
        full = self.WIDTH - 2 * self.MARGIN
        listening = self.orb.voice and not self.orb.busy
        chip = 42 if listening else 32 if self.orb.busy else self.CHIP
        compact = min(full, self.voice_chip.sizeHint().width()) if listening else chip
        width = compact + (full - compact) * self.open
        height = chip + (self.HEIGHT - chip) * self.open
        left = (
            self.MARGIN
            if self.side < 0
            else self.WIDTH - self.MARGIN - width
            if self.side > 0
            else (self.WIDTH - width) / 2
        )
        return QRectF(left, self.MARGIN, width, height)

    def arrange(self):
        pill = self.capsule().toRect()
        compact_voice = bool(self.orb.voice and not self.orb.busy and self.open == 0)
        self.voice_chip.setVisible(compact_voice)
        if compact_voice:
            self.voice_chip.setGeometry(pill)
        size = 38 if compact_voice else 32
        self.orb.setFixedSize(size, size)
        self.orb.move(
            pill.left() + (pill.height() - self.orb.width()) // 2,
            pill.top() + (pill.height() - self.orb.height()) // 2,
        )
        shown = self.open > 0.86
        self.tools.setVisible(shown)
        if shown:
            if self.focus_requested:
                self.edit.setFocus()
                self.focus_requested = False
            self.tools.setGeometry(pill.adjusted(51, 0, -12, 0))
        height = self.MARGIN * 2 + pill.height()
        region = QRegion(pill.adjusted(-self.MARGIN, -self.MARGIN, self.MARGIN, self.MARGIN))
        self.bubble.setVisible(shown and bool(self.text.text()))
        if self.bubble.isVisibleTo(self):
            width = self.WIDTH - 2 * self.MARGIN
            lines = min(190, max(22, self.text.heightForWidth(width - 44) + 4))
            self.area.setFixedHeight(lines)
            tall = (
                lines
                + 30
                + 8
                + (self.caption.sizeHint().height() + 40 if self.actions_shown else 24)
            )
            box = QRect(self.MARGIN, self.MARGIN + pill.height(), width, tall)
            self.bubble.setGeometry(box)
            height += tall
            region += QRegion(box.adjusted(-self.MARGIN, -4, self.MARGIN, self.MARGIN))
        self.setFixedSize(self.WIDTH, height)
        # Everything outside the two cards stays click-through for the apps underneath.
        self.setMask(region)
        self.place()
        self.update()

    def place(self):
        area = QApplication.primaryScreen().availableGeometry()
        x = (
            area.left() + 4
            if self.side < 0
            else area.right() - self.WIDTH - 3
            if self.side > 0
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
        if not yes:
            self.focus_requested = False
        self.motion.stop()
        if self.open == float(yes):
            return
        self.motion.setStartValue(self.open)
        self.motion.setEndValue(1.0 if yes else 0.0)
        self.motion.start()

    actions_shown = False

    def say(self, message="", error=False, meta="", approve=""):
        """Show a bubble under the pill: a reply, an error, or a step waiting for approval."""
        self.clear_transcript()
        message = message if isinstance(message, str) else ""
        self.caption.setText(
            "Review this step"
            if approve == "Approve"
            else "Walkthrough"
            if approve
            else "Needs attention"
            if error
            else "Glide"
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
        self.accept.setText(approve)
        self.accept.setAccessibleName(approve)
        self.accept.setVisible(bool(approve))
        self.reject.setVisible(bool(approve))
        self.dismiss.setVisible(not approve)
        self.actions_shown = bool(approve)
        self.halt.setVisible(self.orb.busy and not approve)
        self.actions.setVisible(bool(approve))
        self.meta.setVisible(bool(meta))
        if message:
            # Also reverses a collapse that is still animating.
            self.expand()
        self.arrange()
        self.changed.emit()

    def working(self, busy, listening=False):
        if busy:
            self.clear_transcript()
        self.send.setVisible(not busy)
        self.halt.setVisible(busy and not self.actions_shown)
        self.orb.animate(busy, self.voice_label.text())
        self.orb.setToolTip("Stop task" if busy else "Open Glide")
        self.arrange()
        restyle(self.mic, "active" if listening else "")
        self.mic.setToolTip("Stop listening" if listening else "Talk")
        self.mic.setAccessibleName(self.mic.toolTip())
        self.mic.setIcon(icon("wave" if listening else "mic", ACCENT if listening else MUTED))

    def paintEvent(self, event):
        p = QPainter(self)
        pill = self.capsule()
        if self.voice_chip.isVisible():
            card(p, QRectF(self.voice_chip.geometry()), 21, dark=True)
        elif self.bubble.isVisible():
            card(p, pill.united(QRectF(self.bubble.geometry())), 22)
            p.fillRect(
                self.bubble.x() + 18,
                self.bubble.y(),
                self.bubble.width() - 36,
                1,
                QColor("#e9e6ed"),
            )
        else:
            card(p, pill, pill.height() / 2)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag = (event.globalPosition().x(), False)

    def mouseMoveEvent(self, event):
        if self.drag and abs(event.globalPosition().x() - self.drag[0]) > 60:
            area = QApplication.primaryScreen().availableGeometry()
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


class Window(QWidget):
    """Light settings shell. Construct only the selected page, including on refresh."""

    def __init__(self, controller):
        super().__init__(None, Qt.Window)
        self.setObjectName("window")
        self.setWindowTitle("Glide")
        self.setMinimumSize(764, 470)
        self.resize(842, 686)
        self.tabs = QStackedWidget()
        self.buttons = []
        rail = QFrame(objectName="rail")
        rail.setFixedWidth(182)
        nav = stack(rail, 14, 24, 5)
        mark = label()
        mark.setPixmap(brand(44))
        nav.addLayout(row(mark, label("Glide", "brand"), None))
        nav.addSpacing(24)
        pages = [
            ("Home", "home", controller.home_page),
            ("Model", "model", controller.model_page),
            ("Voice", "wave", controller.voice_page),
            ("Control", "settings", controller.control_page),
            ("Echo", "echo", controller.echo_page),
            ("Call", "phone", controller.call_page),
            ("History", "clock", controller.history_page),
        ]
        self.names = [name.lower() for name, _, _ in pages]
        self.builders = [build for _, _, build in pages]
        for index, (name, symbol, _) in enumerate(pages):
            if index in (1, 4):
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
                    "home": ACCENT,
                    "model": "#56659f",
                    "wave": "#a94979",
                    "settings": "#746a8d",
                    "echo": "#ba6a43",
                    "phone": "#238173",
                    "clock": "#596b98",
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
