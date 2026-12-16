"""Desktop adapters. Coordinates are normalized independently of Retina backing scale."""

import math
import os
import re
import sys
import time

import cv2
import mss
import numpy as np

from .actions import Action, APPS, POINTER, Problem


def open_app(name):
    target = APPS[name.lower()]
    if sys.platform == "darwin":
        from AppKit import NSWorkspace

        workspace = NSWorkspace.sharedWorkspace()
        path = workspace.absolutePathForAppBundleWithIdentifier_(target)
        if not path or not workspace.launchApplication_(path):
            raise Problem("The selected app is unavailable.")
    elif sys.platform == "win32":
        import subprocess
        from pathlib import Path

        subprocess.Popen([str(Path(os.environ["SystemRoot"]) / "System32" / target)])


def foreground():
    if sys.platform == "darwin":
        from AppKit import NSWorkspace

        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        if app and app.processIdentifier() != os.getpid():
            return app
    elif sys.platform == "win32":
        from ctypes import byref, windll, wintypes

        user = windll.user32
        user.GetForegroundWindow.restype = wintypes.HWND
        hwnd = user.GetForegroundWindow()
        pid = wintypes.DWORD()
        if (
            hwnd
            and user.GetWindowThreadProcessId(wintypes.HWND(hwnd), byref(pid))
            and pid.value != os.getpid()
        ):
            return hwnd
    return None


def restore(target):
    if not target:
        return
    if sys.platform == "darwin":
        from AppKit import NSApplicationActivateIgnoringOtherApps

        target.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
    elif sys.platform == "win32":
        from ctypes import windll, wintypes

        windll.user32.SetForegroundWindow(wintypes.HWND(target))


def permissions(request=False):
    if sys.platform != "darwin":
        return True, True
    import Quartz
    import ApplicationServices as ax

    control = ax.AXIsProcessTrustedWithOptions({ax.kAXTrustedCheckOptionPrompt: request})
    screen = Quartz.CGPreflightScreenCaptureAccess()
    if request and not screen:
        screen = Quartz.CGRequestScreenCaptureAccess()
    return bool(control), bool(screen)


HUES = {
    "red": 0,
    "orange": 15,
    "yellow": 30,
    "green": 60,
    "cyan": 90,
    "blue": 112,
    "purple": 140,
    "pink": 165,
}


def color_command(frame, prompt):
    """Find one saturated button or dot without waiting for inference."""
    match = re.fullmatch(
        r"(circle|click|point to|show me) (?:the )?(\w+) (button|dot)", prompt.lower().rstrip(".!")
    )
    if not match or match[2] not in HUES:
        return None
    h, w = frame.shape[:2]
    if w > 1200:
        frame = cv2.resize(frame, (1200, round(h * 1200 / w)), interpolation=cv2.INTER_AREA)
        h, w = frame.shape[:2]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue = HUES[match[2]]
    mask = cv2.inRange(hsv, (max(0, hue - 10), 105, 85), (min(179, hue + 10), 255, 255))
    if hue == 0:
        mask |= cv2.inRange(hsv, (170, 105, 85), (179, 255, 255))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    targets = []
    for contour in contours:
        x, y, width, height = cv2.boundingRect(contour)
        if height < 10 or height > h * 0.25 or width > w * 0.55:
            continue
        ratio = width / height
        if match[3] == "dot" and not 0.8 <= ratio <= 1.25:
            continue
        if match[3] == "button" and not 1.25 <= ratio <= 9:
            continue
        if cv2.contourArea(contour) / (width * height) > 0.63:
            targets.append((round((x + width / 2) * 1000 / w), round((y + height / 2) * 1000 / h)))
    if len(targets) == 1:
        kind = "click" if match[1] == "click" else "circle"
        return Action(kind, match[2] + " " + match[3], *targets[0])
    if targets:
        raise Problem("Several targets match. Point at one and say “click here” or “circle here”.")
    return None


def label_command(frame, prompt):
    """Skip the vision LM for one exact, unambiguous text line on macOS."""
    match = re.fullmatch(
        r"(click|double click|right click|circle|show me|point to) (.{1,60})", prompt, re.I
    )
    if sys.platform != "darwin" or not match:
        return None
    import Vision
    from Foundation import NSData

    encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes()
    data = NSData.dataWithBytes_length_(encoded, len(encoded))
    handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(data, {})
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelFast)
    request.setUsesLanguageCorrection_(False)
    success, _ = handler.performRequests_error_([request], None)
    if not success:
        return None
    targets = []
    for item in request.results():
        candidates = item.topCandidates_(1)
        if candidates and candidates[0].string().casefold() == match[2].casefold():
            box = item.boundingBox()
            x = round(1000 * (box.origin.x + box.size.width / 2))
            y = round(1000 * (1 - box.origin.y - box.size.height / 2))
            targets.append((x, y))
    if len(targets) == 1:
        kind = match[1].lower().replace(" ", "_")
        if kind in ("point_to", "show_me"):
            kind = "circle"
        return Action(kind, match[2], *targets[0])
    if targets:
        raise Problem("More than one label matches. Point to one and say “click here”.")
    return None


def primary(source):
    return next((m for m in source.monitors[1:] if m["top"] == m["left"] == 0), source.monitors[1])


def capture():
    if not permissions()[1]:
        raise Problem("Enable Screen Recording for Kestrel, then relaunch.")
    with mss.mss() as source:
        frame = np.asarray(source.grab(primary(source)))
    return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)


class Desktop:
    def __init__(self):
        from pynput import keyboard, mouse

        self.mouse = mouse.Controller()
        self.keyboard = keyboard.Controller()
        self.keys = keyboard.Key
        self.buttons = mouse.Button
        self.writing = False

    def here(self, kind):
        with mss.mss() as source:
            m = primary(source)
        x, y = self.mouse.position
        return Action(
            kind,
            "",
            round(1000 * (x - m["left"]) / (m["width"] - 1)),
            round(1000 * (y - m["top"]) / (m["height"] - 1)),
        )

    def move(self, point, duration, stop, dragging=False):
        start = self.mouse.position
        steps = max(1, round(duration * 90))
        for step in range(1, steps + 1):
            if stop.is_set():
                return
            ratio = 0.5 - math.cos(math.pi * step / steps) / 2
            dest = tuple(round(a + (b - a) * ratio) for a, b in zip(start, point))
            if dragging and sys.platform == "darwin":
                import Quartz

                event = Quartz.CGEventCreateMouseEvent(
                    None, Quartz.kCGEventLeftMouseDragged, dest, Quartz.kCGMouseButtonLeft
                )
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            else:
                self.mouse.position = dest
            if steps > 1:
                stop.wait(duration / steps)
            if math.dist(self.mouse.position, dest) > 14:
                raise Problem("Pointer moved. You have control.")

    def shortcut(self, keys, stop):
        held = []
        try:
            for name in keys.split("+"):
                if stop.is_set():
                    return
                key = getattr(self.keys, "cmd" if name == "win" else name, name)
                self.keyboard.press(key)
                held.append(key)
        finally:
            for key in reversed(held):
                self.keyboard.release(key)

    def act(self, action, speed, stop):
        if stop.is_set():
            return
        if action.kind == "open":
            open_app(action.text)
            return
        if not permissions()[0]:
            raise Problem("Allow Accessibility access for Kestrel, then relaunch.")
        if sys.platform in ("darwin", "win32") and not foreground():
            raise Problem("Select the app to control and try again.")
        if action.kind in POINTER:
            with mss.mss() as source:
                monitor = primary(source)

            def pixel(x, y):
                return (
                    round(x * (monitor["width"] - 1) / 1000) + monitor["left"],
                    round(y * (monitor["height"] - 1) / 1000) + monitor["top"],
                )

            self.move(pixel(action.x, action.y), speed, stop)
            if stop.is_set() or action.kind == "move":
                return
            if action.kind == "drag":
                with self.mouse.pressed(self.buttons.left):
                    self.move(pixel(action.x2, action.y2), max(0.24, speed), stop, True)
            else:
                button = self.buttons.right if action.kind == "right_click" else self.buttons.left
                self.mouse.click(button, 2 if action.kind == "double_click" else 1)
        elif action.kind == "scroll":
            self.mouse.scroll(0, action.amount)
        elif action.kind in ("key", "type"):
            self.writing = True
            try:
                if action.kind == "key":
                    self.shortcut(action.text, stop)
                else:
                    for char in action.text:
                        if stop.is_set():
                            return
                        self.keyboard.type(char)
                stop.wait(0.025)
            finally:
                self.writing = False


def shortcuts(summon, cancel, takeover):
    """Only shortcut state is retained. Ordinary keys can interrupt an active plan."""
    from pynput.keyboard import Key, Listener

    modifiers = {Key.ctrl, Key.ctrl_l, Key.ctrl_r, Key.alt, Key.alt_l, Key.alt_r}
    held = set()
    last_escape = 0

    def press(key):
        nonlocal last_escape
        if key in modifiers:
            held.add(key)
        elif key == Key.esc:
            now = time.monotonic()
            if now - last_escape < 1:
                cancel()
                last_escape = 0
            else:
                last_escape = now
        elif (
            key == Key.space
            and held.intersection({Key.ctrl, Key.ctrl_l, Key.ctrl_r})
            and held.intersection({Key.alt, Key.alt_l, Key.alt_r})
        ):
            summon()
        else:
            takeover()

    listener = Listener(on_press=press, on_release=lambda key: held.discard(key))
    listener.start()
    return listener
