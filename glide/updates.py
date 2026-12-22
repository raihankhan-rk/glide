"""Load the native updater only in the installed macOS desktop app."""

import ctypes
from pathlib import Path
import sys


def idle(controller):
    return not (
        controller.task
        or controller.pending
        or controller.bar.edit.text().strip()
        or controller.listening
        or controller.on_call
        or (controller.call and controller.call.live())
        or controller.recording is not None
        or controller.installing
        or controller.mic_test
    )


def start(controller):
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return None

    import objc
    from Foundation import NSObject

    class GlideActivityMonitor(NSObject):
        @objc.typedSelector(b"Z@:")
        def glideIsIdle(self):
            return idle(controller)

    library = Path(sys.executable).parents[1] / "Frameworks/GlideUpdates.dylib"
    try:
        ctypes.CDLL(str(library))
        updater = objc.lookUpClass("GlideUpdates")
        return updater.alloc().initWithActivity_(GlideActivityMonitor.alloc().init())
    except (OSError, objc.nosuchclass_error):
        # An incomplete bundle should still open so the user can recover by reinstalling.
        return None
