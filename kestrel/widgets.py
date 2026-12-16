"""Native desktop controls. All text from models and users is rendered as plain text."""

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QApplication,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QLabel,
    QLineEdit,
    QScrollArea,
    QWidget,
    QButtonGroup,
)
from .art import Surface, brand, icon
from .actions import POINTER, MARKS

STYLE = """
QWidget { color:#f5f4fc; font-size:14px; }
QToolTip { color:white; background:#272631; padding:5px; border:1px solid #494854; }
QLabel#title {font-weight:650;font-size:18px;letter-spacing:-0.4px;}
QLabel#small, QLabel#hint {font-size:12px;color:#a8a7b7;}
QLabel#hint {font-size:13px;}
QLabel#heading {font-size:16px;font-weight:600;}
QLabel#error {color:#ffb9a9;}
QLabel#good {color:#aee8cb;font-size:12px;}
QLabel#purple {color:#c6b5ff;font-size:13px;}
QPushButton {border:0;background:transparent;padding:0;border-radius:9px;color:#d0cede;font-weight:500;font-size:13px;}
QPushButton:hover {background:#383743;color:#fff;}
QPushButton:pressed {background:#474453;}
QPushButton:focus {border:1px solid #897dc4;}
QPushButton:disabled {color:#838190;}
QPushButton[role="primary"] {background:#cfbeff;color:#1b152e;font-weight:600;border-radius:12px;}
QPushButton[role="primary"]:hover {background:#dfd4ff;}
QPushButton[role="primary"]:pressed {background:#ad99ec;}
QPushButton[role="soft"] {background:#302f3c;padding:0 11px;}
QPushButton[role="soft"]:hover {background:#41404e;}
QPushButton[role="danger"] {background:#582f3e;color:#ffcad4;}
QPushButton[role="danger"]:hover {background:#673949;}
QPushButton[role="mode"] {color:#aaa9b9;}
QPushButton[role="mode"]:checked {background:#373442;color:#faf8ff;}
QPushButton[role="voice"] {background:#443a5b;border-radius:12px;}
QPushButton[role="voice"]:hover {background:#58497b;}
QFrame#field {background:#121217;border:1px solid #41404e;border-radius:16px;}
QFrame#switch {background:#0e0e13;border:1px solid #2a2a35;border-radius:12px;}
QFrame#line {background:#353441;}
QLineEdit {border:1px solid #3b3a48;background:#111117;border-radius:10px;padding:8px;selection-background-color:#625680;}
QLineEdit:focus {border-color:#9682d1;}
QLineEdit#prompt {background:transparent;border:0;font-size:16px;padding:0;}
QScrollArea,QScrollArea>QWidget>QWidget {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:6px;}
QScrollBar::handle:vertical {background:#474553;border-radius:3px;min-height:20px;}
QScrollBar::add-line,QScrollBar::sub-line {height:0px;}
QCheckBox {spacing:9px;font-size:13px;}
QCheckBox::indicator {width:16px;height:16px;background:#16151d;border:1px solid #494753;border-radius:5px;}
QCheckBox::indicator:checked {background:#cab8ff;border:3px solid #615284;width:12px;height:12px;}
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


def button(title, call, symbol=None, role="", width=32, height=32, tip="", color="#cac9d5"):
    btn = QPushButton(title)
    btn.setProperty("role", role)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setAccessibleName(tip or title)
    if width:
        btn.setFixedWidth(width)
    btn.setFixedHeight(height)
    if symbol:
        btn.setIcon(icon(symbol, color))
        btn.setIconSize(QSize(18, 18))
    if tip:
        btn.setToolTip(tip)
    btn.clicked.connect(call)
    return btn


def line():
    divider = QFrame(objectName="line")
    divider.setFixedHeight(1)
    return divider


def scroll(content, height):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setFixedHeight(height)
    area.setWidget(content)
    return area


class Panel(Surface):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle("Kestrel")
        self.setFixedWidth(510)
        main = stack(self, 19, 15, 12)
        logo = label()
        logo.setPixmap(brand(96).scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.pixmap().setDevicePixelRatio(2)
        logo.setFixedSize(30, 30)
        logo.setScaledContents(True)
        self.indicator = label("", "good")
        main.addLayout(
            row(
                logo,
                label("Kestrel", "title"),
                self.indicator,
                None,
                button("", controller.echo, "echo", tip="Echo routines"),
                button("", controller.history, "history", tip="This session"),
                button("", controller.preferences, "settings", tip="Settings"),
                button("", controller.minimize, "minus", tip="Minimize"),
                button("", controller.quit, "close", tip="Quit Kestrel"),
                spacing=5,
            )
        )
        main.addSpacing(27)
        self.result = label(wrap=True)
        self.result.setContentsMargins(4, 2, 4, 2)
        self.answer = scroll(self.result, 60)
        self.answer.hide()
        main.addWidget(self.answer)
        field = QFrame(objectName="field")
        self.edit = QLineEdit(objectName="prompt")
        self.edit.setPlaceholderText("Ask Kestrel to do something…")
        self.edit.setMaxLength(1800)
        self.edit.returnPressed.connect(controller.submit)
        self.mic = button("", controller.microphone, "mic", "", 38, 38, "Start listening")
        self.send = button(
            "", controller.submit, "send", "primary", 38, 38, "Run request", color="#221938"
        )
        composer = row(self.edit, self.mic, self.send)
        composer.setContentsMargins(16, 8, 8, 8)
        field.setLayout(composer)
        main.addWidget(field)
        switch = QFrame(objectName="switch")
        self.group = QButtonGroup(self)
        self.act = button(" Act", controller.mode, "act", "mode", 70, 30, "Control the desktop")
        self.guide = button(
            " Guide", controller.mode, "guide", "mode", 84, 30, "Show steps without acting"
        )
        for btn in (self.act, self.guide):
            btn.setCheckable(True)
            self.group.addButton(btn)
        self.act.setChecked(True)
        modes = row(self.act, self.guide, spacing=1)
        modes.setContentsMargins(3, 3, 3, 3)
        switch.setLayout(modes)
        self.status = button(
            "Checking Ollama…", controller.preferences, width=0, tip="Model settings"
        )
        self.save = button(" Echo", controller.echo, "save", width=78, tip="Save last run")
        self.save.hide()
        main.addLayout(
            row(
                switch,
                self.save,
                None,
                self.status,
                button("", controller.examples, "help", tip="Commands and hotkeys"),
            )
        )
        self.drawer = None
        self.resize_to_fit()
        self.center()

    def center(self):
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.center() - self.rect().center())

    def resize_to_fit(self):
        self.layout().activate()
        self.setFixedHeight(self.layout().sizeHint().height())
        bounds = QApplication.primaryScreen().availableGeometry()
        self.move(
            max(bounds.left(), min(self.x(), bounds.right() - self.width())),
            max(bounds.top(), min(self.y(), bounds.bottom() - self.height())),
        )

    def say(self, message="", error=False):
        self.result.setText(message)
        self.result.setStyleSheet("color:#ffbeaf" if error else "color:#e8e5f4")
        self.answer.setVisible(bool(message))
        self.answer.setFixedHeight(min(116, max(26, self.result.heightForWidth(450) + 6)))
        self.answer.verticalScrollBar().setValue(0)
        self.resize_to_fit()

    def close_drawer(self):
        if self.drawer:
            self.layout().removeWidget(self.drawer)
            self.drawer.hide()
            self.drawer.deleteLater()
            self.drawer = None
            self.resize_to_fit()

    def open_drawer(self, title, body, height):
        self.close_drawer()
        self.say()
        self.drawer = QWidget()
        layout = stack(self.drawer)
        layout.addWidget(line())
        layout.addLayout(
            row(
                label(title, "heading"),
                None,
                button("", self.close_drawer, "close", tip="Close panel"),
            )
        )
        room = QApplication.primaryScreen().availableGeometry().height() - self.height() - 88
        layout.addWidget(scroll(body, min(height, room)))
        self.layout().addWidget(self.drawer)
        self.drawer.show()
        self.resize_to_fit()

    def closeEvent(self, event):
        self.controller.quit()


class HUD(Surface):
    def __init__(self, controller):
        super().__init__(True, Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedWidth(400)
        layout = stack(self, 12, 10, 8)
        self.title = label("", "purple")
        self.title.setFixedWidth(220)
        self.steer = button("Steer", controller.steer, role="soft", width=66)
        self.cancel = button("Stop", controller.cancel, "stop", "danger", 74, color="#ffcad4")
        layout.addLayout(row(self.title, None, self.steer, self.cancel))
        self.detail = label(wrap=True)
        self.review = scroll(self.detail, 60)
        layout.addWidget(self.review)
        self.accept = button("Approve once", controller.approve, role="primary", width=0, height=36)
        layout.addWidget(self.accept)

    def present(self, event, live):
        review = event.kind in ("approve", "next")
        title = (
            "Check this step"
            if event.kind == "approve"
            else "Follow along"
            if review
            else event.message
        )
        self.title.setText(("●   " if live else "") + title)
        self.review.setVisible(review)
        self.accept.setVisible(review)
        self.accept.setText("Next step" if event.kind == "next" else "Approve once")
        self.detail.setText(event.message)
        self.review.setFixedHeight(min(140, max(29, self.detail.heightForWidth(360) + 6)))
        self.review.verticalScrollBar().setValue(0)
        self.layout().activate()
        self.setFixedHeight(self.layout().sizeHint().height())
        bounds = QApplication.primaryScreen().availableGeometry()
        target = event.action
        top = target and target.kind in (*POINTER, *MARKS) and target.y > 640
        self.move(
            bounds.center().x() - self.width() // 2,
            bounds.top() + 18 if top else bounds.bottom() - self.height() - 18,
        )
        self.show()
        self.raise_()
