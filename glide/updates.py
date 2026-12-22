"""Load the native updater only in the installed macOS desktop app."""

import ctypes
from pathlib import Path
import sys


def wait_reason(controller):
    if controller.bar.edit.text().strip():
        return "Send or clear your draft in the Glide bar to continue."
    if controller.task or controller.pending:
        return "Waiting for your current task to finish."
    if controller.on_call or (controller.call and controller.call.live()):
        return "Waiting for your call to end."
    if controller.recording is not None:
        return "Finish recording your Echo to continue."
    if controller.installing:
        return "Waiting for your download to finish."
    if controller.mic_test:
        return "Finish your microphone test to continue."
    if controller.listening:
        return "Waiting for Milo to stop listening."
    return None


def idle(controller):
    return wait_reason(controller) is None


def start(controller):
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return None

    import objc
    from Foundation import NSObject

    class GlideActivityMonitor(NSObject):
        def glideWaitReason(self):
            return wait_reason(controller)

    library = Path(sys.executable).parents[1] / "Frameworks/GlideUpdates.dylib"
    try:
        ctypes.CDLL(str(library))
        updater = objc.lookUpClass("GlideUpdates")
        return updater.alloc().initWithActivity_(GlideActivityMonitor.alloc().init())
    except (OSError, objc.nosuchclass_error):
        # An incomplete bundle should still open so the user can recover by reinstalling.
        return None
