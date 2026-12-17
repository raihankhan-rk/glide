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
    QStackedWidget,
    QWidget,
)
from .art import Orb, brand, card, icon, BLUE, RED

STYLE = """
QWidget {color:#182037; font-size:14px;}
QWidget#window, QWidget#page {background:#ffffff;}
QFrame#rail {background:#f4f6fb;border-right:1px solid #e6e9f1;}
QLabel#brand {font-size:20px;font-weight:700;}
QLabel#section {font-size:26px;font-weight:700;}
QLabel#warning {color:#9a4c04;font-weight:600;font-size:13px;}
QLabel#caption {color:#315ce6;font-weight:600;font-size:13px;}
QLabel#keycap {border-radius:6px;background:white;border:1px solid #dfe4ef;padding:3px 6px;font-size:12px;}
QFrame#hero {border:1px solid #dee6fb;border-radius:16px;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #ecf7ff,stop:0.7 #eef2ff,stop:1 #f4f0ff);}
QToolTip { color:#1d1d1f; background:#ffffff; padding:5px; border:1px solid #d6deec; }
QLabel#small, QLabel#hint {font-size:12px;color:#58657c;}
QLabel#hint {font-size:13px;}
QLabel#heading {font-size:14px;font-weight:600;color:#37425b;}
QLabel#title {font-size:19px;font-weight:600;}
QLabel#name {font-weight:600;font-size:13px;}
QLabel#error {color:#c9302c;}
QLabel#good {color:#12774f;font-size:13px;}
QLabel#bubble {font-size:15px;}
QLabel#meta {font-size:12px;color:#647089;}
QPushButton {border:0;background:transparent;padding:0;border-radius:9px;color:#303d56;font-weight:500;font-size:13px;}
QPushButton:hover {background:#ececf0;}
QPushButton:pressed {background:#dedee3;}
QPushButton:focus {border:1px solid #9cc2fb;}
QPushButton:disabled {color:#aeaeb2;}
QPushButton[role="nav"] {text-align:left;padding-left:12px;font-size:14px;color:#44516b;}
QPushButton[role="nav"]:checked {background:#e1e9ff;color:#244dc6;font-weight:600;}
QPushButton[role="nav"]:hover:!checked {background:#e9edf6;}
QPushButton[role="primary"] {background:#315ce6;color:#ffffff;font-weight:600;border-radius:10px;padding:0 14px;}
QPushButton[role="primary"]:hover {background:#244cc9;}
QPushButton[role="primary"]:pressed {background:#2468d6;}
QPushButton[role="round"] {background:#315ce6;border-radius:15px;}
QPushButton[role="round"]:hover {background:#244cc9;}
QPushButton[role="active"] {background:#e4edff;border-radius:15px;}
QPushButton[role="halt"] {background:#fde8e8;border-radius:15px;}
QPushButton[role="halt"]:hover {background:#fbd5d5;}
QPushButton[role="soft"] {background:#ffffff;border:1px solid #d6deec;padding:0 12px;}
QPushButton[role="soft"]:hover {background:#edf2ff;border-color:#a5b9fa;}
QPushButton[role="soft"]:disabled {color:#828ca2;background:#f3f5f9;}
QPushButton[role="soft"]:focus, QPushButton[role="chosen"]:focus {border-color:#315ce6;}
QPushButton[role="chosen"] {background:#e7f0fe;border:1px solid #9cc2fb;color:#1558c0;padding:0 12px;font-weight:600;}
QPushButton[role="danger"] {background:#fde8e8;color:#b42318;padding:0 12px;}
QPushButton[role="danger"]:hover {background:#fbd5d5;}
QFrame#line {background:#e3e3e8;}
QFrame#group {background:#f9faff;border:1px solid #e6eaf3;border-radius:14px;}
QLineEdit, QComboBox {border:1px solid #d6deec;background:#ffffff;border-radius:9px;padding:7px 9px;selection-background-color:#b8d4fd;selection-color:#1d1d1f;}
QLineEdit:focus, QComboBox:focus {border-color:#315ce6;}
QComboBox::drop-down {border:0;width:22px;}
QComboBox QAbstractItemView {background:#ffffff;border:1px solid #d6deec;selection-background-color:#e7f0fe;selection-color:#1d1d1f;}
QLineEdit#prompt {background:transparent;border:0;font-size:15px;padding:0;}
QScrollArea,QScrollArea>QWidget {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:7px;}
QScrollBar::handle:vertical {background:#c7c7cc;border-radius:3px;min-height:24px;}
QScrollBar::add-line,QScrollBar::sub-line {height:0px;}
QCheckBox {spacing:9px;font-size:14px;}
QCheckBox:disabled {color:#69748a;}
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


def button(title, call, symbol=None, role="", width=30, height=30, tip="", color="#58657c"):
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
    HEIGHT = 50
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
        self.orb = Orb(30)
        self.orb.setParent(self)
        self.orb.setCursor(Qt.PointingHandCursor)
        self.orb.setToolTip("Open Glide")
        self.orb.mousePressEvent = self.mousePressEvent
        self.orb.mouseMoveEvent = self.mouseMoveEvent
        self.orb.mouseReleaseEvent = self.mouseReleaseEvent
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
            self.more,
            self.shut,
            line_vertical(),
            self.mic,
            self.send,
            self.halt,
            spacing=4,
        )
        tools.setContentsMargins(0, 0, 0, 0)
        self.tools.setLayout(tools)
        self.bubble = QWidget(self)
        body = stack(self.bubble, 18, 15, 8)
        self.caption = label("", "caption")
        self.text = label("", "bubble", True)
        self.meta = label("", "meta")
        self.accept = button("Approve", controller.approve, role="primary", width=0, height=32)
        self.reject = button("Stop", controller.cancel, role="soft", width=0, height=32)
        self.dismiss = button("", self.say, "close", "", 24, 24, "Dismiss")
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setWidget(self.text)
        body.addLayout(row(self.caption, None, self.meta, self.dismiss, spacing=8))
        body.addWidget(self.area)
        self.actions = row_widget(None, self.reject, self.accept, spacing=8)
        self.actions.setFixedHeight(32)
        body.addWidget(self.actions)
        self.bubble.hide()
        self.motion = QVariantAnimation(self, duration=175)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.slide)
        self.arrange()

    def focus_prompt(self):
        if self.tools.isVisible():
            self.edit.setFocus()
        else:
            self.focus_requested = True

    def capsule(self):
        full = self.WIDTH - 2 * self.MARGIN
        chip = 32 if self.orb.busy else self.CHIP
        width = chip + (full - chip) * self.open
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
            self.tools.setGeometry(pill.adjusted(49, 0, -10, 0))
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
            box = QRect(self.MARGIN, self.MARGIN + pill.height() + 8, width, tall)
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
        self.send.setVisible(not busy)
        self.halt.setVisible(busy and not self.actions_shown)
        self.orb.animate(busy, listening)
        self.orb.setToolTip("Stop task" if busy else "Open Glide")
        self.arrange()
        restyle(self.mic, "active" if listening else "")
        self.mic.setIcon(icon("mic", BLUE if listening else "#58657c"))

    def paintEvent(self, event):
        p = QPainter(self)
        card(p, self.capsule(), self.capsule().height() / 2)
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
        rail.setFixedWidth(174)
        nav = stack(rail, 14, 24, 5)
        mark = label()
        mark.setPixmap(brand(40))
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
                nav.addSpacing(7)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.tabs.addWidget(area)
            item = button(
                name, lambda checked, i=index: self.tabs.setCurrentIndex(i), symbol, "nav", 0, 38
            )
            item.setText("  " + name)
            item.setCheckable(True)
            item.setAutoExclusive(True)
            self.buttons.append(item)
            nav.addWidget(item)
        nav.addStretch()
        nav.addWidget(button("Quit Glide", controller.quit, "power", "nav", 0, 36))
        panel = QWidget()
        body = stack(panel, 28, 24, 10)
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
