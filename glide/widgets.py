"""Native light controls. All text from models and users is rendered as plain text."""

from PySide6.QtCore import Qt, QEasingCurve, QRect, QRectF, QSize, QVariantAnimation, Signal
from PySide6.QtGui import QPainter, QRegion
from PySide6.QtWidgets import (
    QApplication,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QLabel,
    QLineEdit,
    QScrollArea,
    QTabWidget,
    QWidget,
)
from .art import Orb, card, icon, BLUE, RED

STYLE = """
QWidget { color:#1d1d1f; font-size:14px; }
QWidget#window, QWidget#page { background:#f5f5f7; }
QToolTip { color:#1d1d1f; background:#ffffff; padding:5px; border:1px solid #d2d2d7; }
QLabel#small, QLabel#hint {font-size:12px;color:#6e6e73;}
QLabel#hint {font-size:13px;}
QLabel#heading {font-size:13px;font-weight:600;color:#6e6e73;}
QLabel#title {font-size:21px;font-weight:600;}
QLabel#name {font-weight:500;}
QLabel#good-dot {color:#1a8f4c;font-size:15px;}
QLabel#bad-dot {color:#c9302c;font-size:15px;}
QLabel#off-dot {color:#c7c7cc;font-size:15px;}
QLabel#error {color:#c9302c;}
QLabel#good {color:#1a8f4c;font-size:13px;}
QLabel#bubble {font-size:14px;color:#1d1d1f;}
QLabel#meta {font-size:12px;color:#8e8e93;}
QPushButton {border:0;background:transparent;padding:0;border-radius:9px;color:#3a3a3c;font-weight:500;font-size:13px;}
QPushButton:hover {background:#ececf0;}
QPushButton:pressed {background:#dedee3;}
QPushButton:focus {border:1px solid #9cc2fb;}
QPushButton:disabled {color:#aeaeb2;}
QPushButton[role="primary"] {background:#2f7cf6;color:#ffffff;font-weight:600;border-radius:10px;padding:0 14px;}
QPushButton[role="primary"]:hover {background:#4a8ef8;}
QPushButton[role="primary"]:pressed {background:#2468d6;}
QPushButton[role="round"] {background:#2f7cf6;border-radius:15px;}
QPushButton[role="round"]:hover {background:#4a8ef8;}
QPushButton[role="halt"] {background:#fde8e8;border-radius:15px;}
QPushButton[role="halt"]:hover {background:#fbd5d5;}
QPushButton[role="soft"] {background:#ffffff;border:1px solid #d9d9de;padding:0 12px;}
QPushButton[role="soft"]:hover {background:#f0f0f3;}
QPushButton[role="chosen"] {background:#e7f0fe;border:1px solid #9cc2fb;color:#1558c0;padding:0 12px;font-weight:600;}
QPushButton[role="danger"] {background:#fde8e8;color:#b42318;padding:0 12px;}
QPushButton[role="danger"]:hover {background:#fbd5d5;}
QFrame#line {background:#e3e3e8;}
QFrame#group {background:#ffffff;border:1px solid #e3e3e8;border-radius:12px;}
QLineEdit, QComboBox {border:1px solid #d2d2d7;background:#ffffff;border-radius:9px;padding:7px 9px;selection-background-color:#b8d4fd;selection-color:#1d1d1f;}
QLineEdit:focus, QComboBox:focus {border-color:#2f7cf6;}
QComboBox::drop-down {border:0;width:22px;}
QComboBox QAbstractItemView {background:#ffffff;border:1px solid #d2d2d7;selection-background-color:#e7f0fe;selection-color:#1d1d1f;}
QLineEdit#prompt {background:transparent;border:0;font-size:15px;padding:0;}
QScrollArea,QScrollArea>QWidget>QWidget {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:7px;}
QScrollBar::handle:vertical {background:#c7c7cc;border-radius:3px;min-height:24px;}
QScrollBar::add-line,QScrollBar::sub-line {height:0px;}
QCheckBox {spacing:9px;font-size:14px;}
QCheckBox::indicator {width:16px;height:16px;background:#ffffff;border:1px solid #c7c7cc;border-radius:5px;}
QCheckBox::indicator:checked {background:#2f7cf6;border:1px solid #2f7cf6;}
QTabWidget::pane {border:0;}
QTabBar {background:transparent;}
QTabBar::tab {background:transparent;color:#6e6e73;padding:7px 14px;margin:8px 2px 6px 2px;border-radius:8px;font-weight:500;}
QTabBar::tab:selected {background:#ffffff;color:#1d1d1f;border:1px solid #e3e3e8;}
QTabBar::tab:hover:!selected {background:#ececf0;}
"""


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


def button(title, call, symbol=None, role="", width=30, height=30, tip="", color="#6e6e73"):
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
    layout = stack(frame, 14, 12, 10)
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


class Bar(QWidget):
    """The pill under the notch. A small orb at rest; a text bar when called."""

    changed = Signal()
    MARGIN = 14
    WIDTH = 500
    HEIGHT = 44
    CHIP = 44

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
        self.orb = Orb(28)
        self.orb.setParent(self)
        self.orb.setCursor(Qt.PointingHandCursor)
        self.orb.setToolTip("Glide   ·   Control + Option + Space")
        self.orb.mousePressEvent = self.mousePressEvent
        self.orb.mouseMoveEvent = self.mouseMoveEvent
        self.orb.mouseReleaseEvent = self.mouseReleaseEvent
        self.tools = QWidget(self)
        self.edit = QLineEdit(objectName="prompt")
        self.edit.setMaxLength(1800)
        self.edit.returnPressed.connect(controller.submit)
        self.mic = button(
            "", controller.microphone, "mic", "", 30, 30, "Talk   ·   tap right Option"
        )
        self.send = button("", controller.submit, "send", "round", 30, 30, "Run", color="#ffffff")
        self.halt = button("", controller.cancel, "stop", "halt", 30, 30, "Stop", color=RED)
        self.halt.hide()
        self.more = button("", controller.preferences, "more", "", 30, 30, "Settings")
        self.shut = button("", controller.minimize, "close", "", 30, 30, "Minimize")
        tools = row(self.edit, self.mic, self.send, self.halt, self.more, self.shut, spacing=3)
        tools.setContentsMargins(0, 0, 0, 0)
        self.tools.setLayout(tools)
        self.bubble = QWidget(self)
        body = stack(self.bubble, 16, 12, 9)
        self.text = label("", "bubble", True)
        self.meta = label("", "meta")
        self.accept = button("Approve", controller.approve, role="primary", width=0, height=32)
        self.reject = button("Stop", controller.cancel, role="soft", width=0, height=32)
        self.dismiss = button("", self.say, "close", "", 24, 24, "Dismiss")
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setWidget(self.text)
        top = row(self.area, self.dismiss, spacing=8)
        top.setAlignment(self.dismiss, Qt.AlignTop)
        body.addLayout(top)
        self.actions = row(self.meta, None, self.reject, self.accept, spacing=8)
        body.addLayout(self.actions)
        self.bubble.hide()
        self.motion = QVariantAnimation(self, duration=220)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.slide)
        self.arrange()

    def capsule(self):
        full = self.WIDTH - 2 * self.MARGIN
        width = self.CHIP + (full - self.CHIP) * self.open
        left = (
            self.MARGIN
            if self.side < 0
            else self.WIDTH - self.MARGIN - width
            if self.side > 0
            else (self.WIDTH - width) / 2
        )
        return QRectF(left, self.MARGIN, width, self.HEIGHT)

    def arrange(self):
        pill = self.capsule().toRect()
        self.orb.move(pill.left() + 8, pill.top() + 8)
        shown = self.open > 0.6
        self.tools.setVisible(shown)
        self.tools.setGeometry(pill.adjusted(46, 7, -8, -7))
        height = self.MARGIN * 2 + self.HEIGHT
        region = QRegion(pill.adjusted(-self.MARGIN, -self.MARGIN, self.MARGIN, self.MARGIN))
        if self.bubble.isVisibleTo(self) and shown:
            width = self.WIDTH - 2 * self.MARGIN
            inner = width - 32 - 32
            lines = min(190, max(22, self.text.heightForWidth(inner) + 4))
            self.area.setFixedHeight(lines)
            tall = lines + 24 + (41 if self.actions_shown else 0)
            box = QRect(self.MARGIN, self.MARGIN + self.HEIGHT + 8, width, tall)
            self.bubble.setGeometry(box)
            height += 8 + tall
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

    def expand(self, yes=True):
        self.motion.stop()
        self.motion.setStartValue(self.open)
        self.motion.setEndValue(1.0 if yes else 0.0)
        self.motion.start()

    actions_shown = False

    def say(self, message="", error=False, meta="", approve=""):
        """Show a bubble under the pill: a reply, an error, or a step waiting for approval."""
        message = message if isinstance(message, str) else ""
        self.text.setText(message)
        self.text.setObjectName("error" if error else "bubble")
        self.text.style().unpolish(self.text)
        self.text.style().polish(self.text)
        self.meta.setText(meta)
        self.accept.setText(approve)
        self.accept.setVisible(bool(approve))
        self.reject.setVisible(bool(approve))
        self.dismiss.setVisible(not approve)
        self.actions_shown = bool(approve or meta)
        self.meta.setVisible(self.actions_shown)
        self.bubble.setVisible(bool(message))
        if message:
            # Also reverses a collapse that is still animating.
            self.expand()
        self.arrange()
        self.changed.emit()

    def working(self, busy, listening=False):
        self.send.setVisible(not busy)
        self.halt.setVisible(busy)
        self.orb.animate(busy, listening)
        restyle(self.mic, "chosen" if listening else "")
        self.mic.setIcon(icon("mic", BLUE if listening else "#6e6e73"))

    def paintEvent(self, event):
        p = QPainter(self)
        card(p, self.capsule(), self.HEIGHT / 2)
        if self.bubble.isVisible():
            card(p, QRectF(self.bubble.geometry()), 18)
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
        if not moved and self.open < 0.5:
            self.controller.summon()


class Window(QWidget):
    """Settings, Echo and history: an ordinary light window, opened from the pill."""

    def __init__(self, controller):
        super().__init__(None, Qt.Window)
        self.setObjectName("window")
        self.setWindowTitle("Glide")
        self.resize(600, 680)
        self.controller = controller
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        # The macOS style paints a grey band behind the tabs otherwise.
        self.tabs.tabBar().setDrawBase(False)
        self.notice = label("", "hint", True)
        self.notice.hide()
        layout = stack(self, 16, 8, 8)
        layout.addWidget(self.tabs)
        layout.addWidget(self.notice)
        self.tabs.currentChanged.connect(lambda _: self.say())

    def fill(self, pages):
        current = max(0, self.tabs.currentIndex())
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.widget(0).deleteLater()
            self.tabs.removeTab(0)
        for title, content in pages:
            content.setObjectName("page")
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            area.setWidget(content)
            self.tabs.addTab(area, title)
        self.tabs.setCurrentIndex(current)
        self.tabs.blockSignals(False)

    def say(self, message="", error=False):
        self.notice.setText(message)
        self.notice.setObjectName("error" if error else "hint")
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.notice.setVisible(bool(message))
