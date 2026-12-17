"""In-process SwiftUI Home, with the Qt page available when Cocoa or Swift is absent."""

from dataclasses import asdict
from functools import cache
import json
from pathlib import Path
import sys
import weakref

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import QApplication, QWidget

from . import health


@cache
def _bridge():
    import ctypes
    import platform

    if int(platform.mac_ver()[0].split(".")[0] or 0) < 13:
        return None
    path = Path(__file__).resolve()
    if getattr(sys, "frozen", False):
        library = path.with_name("GlideHome.dylib")
    else:
        library = path.parents[1] / "build" / "GlideHome.dylib"
    if not library.is_file():
        return None

    import objc
    from Foundation import NSObject

    try:
        ctypes.CDLL(str(library))
        make_home = objc.lookUpClass("GlideHomeFactory").home_target_
    except (OSError, objc.nosuchclass_error, AttributeError):
        return None

    class GlideHomeActions(NSObject):
        @objc.typedSelector(b"v@:@")
        def glideAction_(self, action):
            page = self.page()
            if page is not None:
                page.requested.emit(str(action))

    return make_home, GlideHomeActions


class HomePage(QWidget):
    requested = Signal(str)

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        # A controller action can replace this page. Let the Swift button finish first.
        self.requested.connect(self.dispatch, Qt.QueuedConnection)

    @Slot(str)
    def dispatch(self, action):
        controller = self.controller
        if controller.window.tabs.currentWidget().widget() is not self:
            return
        if action == "pause":
            controller.pause()
        elif action == "resume":
            controller.unpause()
        elif action == "recheck":
            controller.recheck()
        elif action == "access":
            controller.access()
        elif action == "talk":
            controller.home_talk()
        elif action == "type":
            controller.home_type()
        elif action in controller.window.names:
            controller.open_page(action)

    def showEvent(self, event):
        import objc

        super().showEvent(event)
        # At this point the page belongs to the scroll area's viewport. Earlier winId()
        # calls would create a separate top-level Cocoa window.
        parent = objc.objc_object(c_void_p=int(self.winId()))
        if self.host.superview() != parent:
            self.host.setFrame_(parent.bounds())
            parent.addSubview_(self.host)


def home_page(controller):
    if sys.platform != "darwin" or QApplication.platformName() != "cocoa":
        return None
    bridge = _bridge()
    if bridge is None:
        return None
    make_home, actions = bridge
    checks = controller.checks
    snapshot = {
        "paused": controller.paused,
        "live": bool(controller.stream),
        "listening": bool(
            controller.stream or (controller.mic and (controller.awake or controller.once))
        ),
        "summary": "Checking…" if checks is None else health.summary(checks),
        "checks": None
        if checks is None
        else [asdict(check) for check in sorted(checks, key=lambda check: check.state != "bad")],
    }
    page = HomePage(controller)
    target = actions.alloc().init()
    target.page = weakref.ref(page)
    page.host = make_home(json.dumps(snapshot), target)
    return page if page.host is not None else None
