"""Desktop adapters. Coordinates are normalized independently of Retina backing scale."""

import math
import os
import re
import sys
import threading
import time
from time import perf_counter

from collections import deque
from contextlib import contextmanager

import cv2
import mss
import numpy as np

from .actions import Action, APPS, POINTER, Problem
from .navigation import installed_app, web_url


def open_app(name):
    app, _, browser = name.partition(" in ")
    target = APPS.get(app.lower()) or web_url(app)
    if not target and not app.startswith("app "):
        raise Problem("The selected app is unavailable.")
    if sys.platform == "darwin":
        from AppKit import NSWorkspace

        workspace = NSWorkspace.sharedWorkspace()
        if app.startswith("app "):
            path = installed_app(app[4:])
        elif target.startswith(("https://", "http://")):
            from Foundation import NSURL

            url = NSURL.URLWithString_(target)
            if url is None:
                raise Problem("Check the web address.")
            if browser:
                open_in_browser(workspace, url, browser)
            elif not workspace.openURL_(url):
                raise Problem("Could not open the site in your browser.")
            return
        else:
            path = workspace.absolutePathForAppBundleWithIdentifier_(target)
        if not path or not workspace.launchApplication_(path):
            raise Problem("The selected app is unavailable.")
    elif target and target.startswith(("https://", "http://")):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        if not QDesktopServices.openUrl(QUrl(target)):
            raise Problem("Could not open the site in your browser.")
    elif sys.platform == "win32":
        import subprocess
        from pathlib import Path

        subprocess.Popen([str(Path(os.environ["SystemRoot"]) / "System32" / target)])


def open_in_browser(workspace, url, browser):
    """Launch Services accepts the URL and browser together, even on cold start."""
    from AppKit import NSWorkspaceOpenConfiguration

    application = workspace.URLForApplicationWithBundleIdentifier_(APPS[browser])
    if not application:
        raise Problem(f"Could not find {browser.title()} on this Mac.")
    finished = threading.Event()
    opened = False

    def completed(app, error):
        nonlocal opened
        opened = app is not None and error is None
        finished.set()

    workspace.openURLs_withApplicationAtURL_configuration_completionHandler_(
        [url], application, NSWorkspaceOpenConfiguration.configuration(), completed
    )
    if not finished.wait(8) or not opened:
        raise Problem(f"Could not confirm the site opened in {browser.title()}.")


class BrowserNotReady(Problem):
    """Launch Services can finish before the browser presents a window."""


def check_browser(browser, display_rect):
    """Keep the capture, click and approval overlay on the browser's display."""
    if sys.platform != "darwin" or browser is None:
        return
    front = foreground()
    if not front or (browser and front.bundleIdentifier() != APPS[browser]):
        raise BrowserNotReady(
            f"Bring {browser.title() or 'your browser'} to the front and try again."
        )
    if display_rect:
        left, top, width, height = display_rect
        _, bounds = front_window_info(front)
        if not bounds:
            raise BrowserNotReady("Wait for the browser window to appear and try again.")
        if not (
            left <= bounds["X"] + bounds["Width"] / 2 < left + width
            and top <= bounds["Y"] + bounds["Height"] / 2 < top + height
        ):
            raise Problem("Move the pointer to the display with the inbox and try again.")
        # Normalized screen coordinates, shared by Vision and the planner.
        return (
            (bounds["X"] - left) * 1000 / width,
            (bounds["Y"] - top) * 1000 / height,
            (bounds["X"] + bounds["Width"] - left) * 1000 / width,
            (bounds["Y"] + bounds["Height"] - top) * 1000 / height,
        )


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


def front_window(target):
    """Identify the visible window under review, even across two Spaces of one app."""
    return front_window_info(target)[0]


def front_window_info(target):
    if sys.platform != "darwin" or not target:
        return None, None
    import Quartz as q

    pid = target.processIdentifier()
    windows = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly, 0)
    for window in windows or ():
        if window[q.kCGWindowLayer] == 0 and window[q.kCGWindowOwnerPID] == pid:
            return window[q.kCGWindowNumber], window[q.kCGWindowBounds]
    return None, None


def restore(target):
    if not target:
        return
    if sys.platform == "darwin":
        from AppKit import (
            NSApplication,
            NSApplicationActivateIgnoringOtherApps,
            NSRunningApplication,
        )

        # Only hand off focus from Glide. Never pull it away from a newly selected app.
        if foreground() or target.isTerminated():
            return
        app = NSApplication.sharedApplication()
        if hasattr(app, "yieldActivationToApplication_"):
            app.yieldActivationToApplication_(target)
            if target.activateFromApplication_options_(
                NSRunningApplication.currentApplication(), 0
            ):
                return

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


def visible_text(frame):
    """Recognize text locally, in the same coordinate space as the planner."""
    if sys.platform != "darwin":
        return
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
    for item in request.results():
        candidates = item.topCandidates_(1)
        if candidates:
            box = item.boundingBox()
            x = round(1000 * (box.origin.x + box.size.width / 2))
            y = round(1000 * (1 - box.origin.y - box.size.height / 2))
            yield str(candidates[0].string()), x, y


def label_command(frame, prompt):
    """Skip the vision LM for one exact, unambiguous text line on macOS."""
    match = re.fullmatch(
        r"(click|double click|right click|circle|show me|point to) (.{1,60})", prompt, re.I
    )
    if not match:
        return None
    targets = [
        (x, y) for text, x, y in visible_text(frame) if text.casefold() == match[2].casefold()
    ]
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


_local = threading.local()


def select_display(left, top, width, height):
    """Bind the worker's captures and pointer coordinates to the same Mac display."""
    source, _ = screen()
    for monitor in source.monitors[1:]:
        if tuple(monitor[k] for k in ("left", "top", "width", "height")) == (
            left,
            top,
            width,
            height,
        ):
            _local.monitor = monitor
            return
    raise Problem("Display layout changed. Move the pointer to the target screen and retry.")


def screen():
    """One capture handle per thread; opening a new one costs more than the grab itself."""
    if not hasattr(_local, "source"):
        _local.source = mss.mss()
        _local.monitor = primary(_local.source)
    return _local.source, _local.monitor


def release():
    """Close this thread's capture handle; each one holds a display connection."""
    source = _local.__dict__.pop("source", None)
    if source:
        source.close()


def mac_agent_frame(monitor):
    """Composite the same desktop without Glide's marks, leaving phone capture alone."""
    import Quartz as q
    from AppKit import NSStatusWindowLevel

    windows = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly, 0)
    pid = os.getpid()
    visible = []
    has_marks = False
    for window in windows:
        if not window[q.kCGWindowSharingState]:
            continue
        if window[q.kCGWindowOwnerPID] == pid and window[q.kCGWindowLayer] == NSStatusWindowLevel:
            has_marks = True
        else:
            visible.append(window[q.kCGWindowNumber])
    if not has_marks:
        return None
    # Match MSS's nominal resolution and remove any padding at the end of each row.
    rect = q.CGRectMake(monitor["left"], monitor["top"], monitor["width"], monitor["height"])
    options = (
        q.kCGWindowImageBoundsIgnoreFraming
        | q.kCGWindowImageShouldBeOpaque
        | q.kCGWindowImageNominalResolution
    )
    image = q.CGWindowListCreateImageFromArray(rect, visible, options)
    if image is None or q.CGImageGetBitsPerPixel(image) != 32:
        raise Problem("Could not capture the desktop without Glide's guide marks.")
    data = q.CGDataProviderCopyData(q.CGImageGetDataProvider(image))
    rows = np.frombuffer(data, np.uint8).reshape(-1, q.CGImageGetBytesPerRow(image))
    pixels = rows[:, : q.CGImageGetWidth(image) * 4].reshape(len(rows), -1, 4)
    return cv2.cvtColor(pixels, cv2.COLOR_BGRA2BGR)


def capture(*, exclude_marks=False):
    if not permissions()[1]:
        raise Problem("Enable Screen Recording for Glide, then relaunch.")
    source, monitor = screen()
    if exclude_marks and sys.platform == "darwin":
        frame = mac_agent_frame(monitor)
        if frame is not None:
            return frame
    return cv2.cvtColor(np.asarray(source.grab(monitor)), cv2.COLOR_BGRA2BGR)


def native(widget):
    import objc
    from PySide6.QtGui import QGuiApplication

    # Only the Cocoa backend returns an NSView pointer. Offscreen IDs are integers.
    if QGuiApplication.platformName() != "cocoa":
        return None
    return objc.objc_object(c_void_p=int(widget.winId())).window()


def unseen(widget):
    """Keep a window out of Glide's own screenshots, and so out of a calling phone's view."""
    # GLIDE_SHOW_IN_CAPTURE=1 keeps Glide visible in screenshots and screen recordings of it.
    if sys.platform != "darwin" or os.environ.get("GLIDE_SHOW_IN_CAPTURE"):
        return
    import AppKit

    window = native(widget)
    if window is not None:
        window.setSharingType_(AppKit.NSWindowSharingNone)


def pin(widget, hide_from_capture=True):
    """Keep the non-activating panels with the active app across Spaces and Stage Manager."""
    if sys.platform != "darwin":
        return
    import AppKit

    window = native(widget)
    if window is None:
        return
    window.setHidesOnDeactivate_(False)
    window.setLevel_(AppKit.NSStatusWindowLevel)
    # For a Qt panel in another app's full-screen Space, register the auxiliary
    # behavior before setting nonactivating. Stationary can strand it on the desktop.
    behavior = (
        AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
        | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
    )
    if window.collectionBehavior() != behavior:
        window.setCollectionBehavior_(behavior)
    style = window.styleMask()
    if not style & AppKit.NSWindowStyleMaskNonactivatingPanel:
        window.setStyleMask_(style | AppKit.NSWindowStyleMaskNonactivatingPanel)
    if hide_from_capture:
        unseen(widget)
    if widget.isVisible():
        window.orderFrontRegardless()


def watch_spaces(callback):
    """Full-screen transitions can switch Spaces without changing the foreground app."""
    if sys.platform != "darwin":
        return
    from AppKit import NSWorkspace, NSWorkspaceActiveSpaceDidChangeNotification
    from Foundation import NSOperationQueue
    from PySide6.QtWidgets import QApplication

    if QApplication.platformName() != "cocoa":
        return
    center = NSWorkspace.sharedWorkspace().notificationCenter()
    token = center.addObserverForName_object_queue_usingBlock_(
        NSWorkspaceActiveSpaceDidChangeNotification,
        None,
        NSOperationQueue.mainQueue(),
        lambda notification: callback(),
    )
    QApplication.instance().aboutToQuit.connect(lambda: center.removeObserver_(token))


# Accessibility roles worth naming to the planner, with the short word it reads.
CONTROL_ROLES = {
    "AXButton": "button",
    "AXCheckBox": "checkbox",
    "AXRadioButton": "radio",
    "AXTextField": "field",
    "AXTextArea": "text area",
    "AXComboBox": "combo box",
    "AXPopUpButton": "pop-up",
    "AXMenuButton": "menu button",
    "AXLink": "link",
    "AXSlider": "slider",
    "AXDisclosureTriangle": "disclosure",
    "AXIncrementor": "stepper",
    "AXTab": "tab",
    "AXRadioGroup": "tabs",
}


def controls(limit=80, budget=0.2):
    """Labeled controls in the front window, as (role, name, x, y) with 0..1000 centers.

    The screenshot stays the source of truth; this only names what the pixels show.
    Secure fields never report a value. Returns [] off macOS or without Accessibility."""
    if sys.platform != "darwin" or not permissions()[0]:
        return []
    app = foreground()
    if app is None:
        return []
    try:
        return _mac_controls(app.processIdentifier(), limit, budget)
    except Exception:  # noqa: BLE001 - an app's Accessibility tree must never break a look
        return []


def _mac_controls(pid, limit, budget):
    import ApplicationServices as ax

    def get(element, attribute):
        error, value = ax.AXUIElementCopyAttributeValue(element, attribute, None)
        return None if error else value

    _, monitor = screen()
    left, top, width, height = (monitor[k] for k in ("left", "top", "width", "height"))
    root = ax.AXUIElementCreateApplication(pid)
    ax.AXUIElementSetMessagingTimeout(root, 0.05)
    window = get(root, "AXFocusedWindow")
    if window is None:
        return []
    ax.AXUIElementSetMessagingTimeout(window, 0.05)

    def bounds(element):
        position = MacAnchor.geometry(element, ax.kAXPositionAttribute, ax.kAXValueCGPointType)
        size = MacAnchor.geometry(element, ax.kAXSizeAttribute, ax.kAXValueCGSizeType)
        if not position or not size:
            return None
        return position.x, position.y, position.x + size.width, position.y + size.height

    deadline = perf_counter() + budget
    # Only what shows: clip to the window and to every scroll view a control sits in.
    shown = bounds(window) or (left, top, left + width, top + height)
    queue, found, seen, visited = deque([(window, shown)]), [], set(), 0
    while queue and len(found) < limit and visited < 3000 and perf_counter() < deadline:
        element, clip = queue.popleft()
        visited += 1
        role = get(element, "AXRole") or ""
        children = get(element, "AXChildren")
        if children:
            inner = clip
            if role == "AXScrollArea":
                box = bounds(element)
                if box:
                    inner = (
                        max(clip[0], box[0]),
                        max(clip[1], box[1]),
                        min(clip[2], box[2]),
                        min(clip[3], box[3]),
                    )
            if inner[0] < inner[2] and inner[1] < inner[3]:
                queue.extend((child, inner) for child in children)
        kind = CONTROL_ROLES.get(role)
        if not kind or perf_counter() >= deadline:
            continue
        secure = (get(element, "AXSubrole") or "") == "AXSecureTextField"
        name = ""
        for attribute in ("AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp"):
            value = get(element, attribute)
            if isinstance(value, str) and value.strip():
                name = value.strip()
                break
        # Only single-line values: a text area's start can be scrolled out of view.
        if kind in ("field", "combo box", "pop-up") and not secure:
            value = get(element, "AXValue")
            if isinstance(value, str) and value.strip():
                shown = " ".join(value.split())
                name = f"{name} = {shown[:40]}" if name else f"= {shown[:40]}"
        if secure:
            name = f"{name} (password)".strip()
        if not name or perf_counter() >= deadline:
            continue
        position = MacAnchor.geometry(element, ax.kAXPositionAttribute, ax.kAXValueCGPointType)
        size = MacAnchor.geometry(element, ax.kAXSizeAttribute, ax.kAXValueCGSizeType)
        if not position or not size or size.width < 2 or size.height < 2:
            continue
        # A control half scrolled out is still clickable on the part that shows.
        x0, y0 = max(position.x, clip[0], left), max(position.y, clip[1], top)
        x1 = min(position.x + size.width, clip[2], left + width)
        y1 = min(position.y + size.height, clip[3], top + height)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        x = round(1000 * (cx - left) / max(width - 1, 1))
        y = round(1000 * (cy - top) / max(height - 1, 1))
        if get(element, "AXEnabled") is False:
            name += " (off)"
        key = (kind, name[:80], x // 8, y // 8)
        if key in seen:
            continue
        seen.add(key)
        found.append((kind, name[:80], x, y))
    return found


class MacAnchor:
    """Follow a small accessible control using only its on-screen geometry."""

    def __init__(self, point):
        import ApplicationServices as ax

        root = ax.AXUIElementCreateSystemWide()
        ax.AXUIElementSetMessagingTimeout(root, 0.04)
        error, element = ax.AXUIElementCopyElementAtPosition(root, *point, None)
        self.element = None
        if error:
            return
        ax.AXUIElementSetMessagingTimeout(element, 0.04)
        size = self.geometry(element, ax.kAXSizeAttribute, ax.kAXValueCGSizeType)
        # A whole page or enclosing scroll view does not move with its contents.
        if size and 0 < size.width <= 640 and 0 < size.height <= 240:
            self.element = element
            self.start = self.position()

    @staticmethod
    def geometry(element, attribute, kind):
        import ApplicationServices as ax

        error, value = ax.AXUIElementCopyAttributeValue(element, attribute, None)
        if not error and ax.AXValueGetType(value) == kind:
            valid, point = ax.AXValueGetValue(value, kind, None)
            if valid:
                return point
        return None

    def position(self):
        import ApplicationServices as ax

        return self.geometry(self.element, ax.kAXPositionAttribute, ax.kAXValueCGPointType)

    def offset(self):
        if self.element is not None and self.start is not None:
            current = self.position()
            if current:
                return current.x - self.start.x, current.y - self.start.y
        return None


class MacPointer:
    """pynput's macOS pointer posts a move and returns before it lands, so a click or a position
    read straight after uses the old spot. Warping is synchronous."""

    def __init__(self):
        import Quartz

        self.q = Quartz
        self.held = False

    @property
    def position(self):
        point = self.q.CGEventGetLocation(self.q.CGEventCreate(None))
        return point.x, point.y

    @position.setter
    def position(self, point):
        q = self.q
        q.CGWarpMouseCursorPosition(point)
        # A warp pauses the real mouse for a quarter second unless it is re-attached.
        q.CGAssociateMouseAndMouseCursorPosition(True)
        # A warp sends no event; apps need one to update hover and drag state.
        self.post(q.kCGEventLeftMouseDragged if self.held else q.kCGEventMouseMoved, point)

    def post(self, kind, point, button=0, clicks=0):
        event = self.q.CGEventCreateMouseEvent(None, kind, point, button)
        if clicks:
            self.q.CGEventSetIntegerValueField(event, self.q.kCGMouseEventClickState, clicks)
        self.q.CGEventPost(self.q.kCGHIDEventTap, event)

    def click(self, button, count=1):
        q, point = self.q, self.position
        right = button.name == "right"
        down = q.kCGEventRightMouseDown if right else q.kCGEventLeftMouseDown
        up = q.kCGEventRightMouseUp if right else q.kCGEventLeftMouseUp
        for n in range(1, count + 1):
            self.post(down, point, int(right), n)
            self.post(up, point, int(right), n)

    @contextmanager
    def pressed(self, button):
        self.post(self.q.kCGEventLeftMouseDown, self.position, 0, 1)
        self.held = True
        try:
            yield
        finally:
            self.held = False
            self.post(self.q.kCGEventLeftMouseUp, self.position, 0, 1)

    def scroll(self, dx, dy):
        q = self.q
        q.CGEventPost(
            q.kCGHIDEventTap,
            q.CGEventCreateScrollWheelEvent(None, q.kCGScrollEventUnitLine, 2, dy, dx),
        )


class Desktop:
    def __init__(self):
        from pynput import keyboard, mouse

        self.mouse = MacPointer() if sys.platform == "darwin" else mouse.Controller()
        self.keyboard = keyboard.Controller()
        self.keys = keyboard.Key
        self.buttons = mouse.Button
        self.writing = False

    def here(self, kind):
        m = screen()[1]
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
            self.mouse.position = dest
            if steps > 1:
                stop.wait(duration / steps)
            if math.dist(self.mouse.position, dest) > 14:
                raise Problem("Pointer moved. You have control.")

    def chase(self, action, stop, progress, limit=45):
        """Click look-alike targets as they appear, with no model in the loop."""
        source, monitor = screen()

        def grab():
            # Kept as BGRA: slicing the alpha off makes the colour match six times slower.
            return np.asarray(source.grab(monitor))

        frame = grab()
        h, w = frame.shape[:2]
        x, y = round(action.x * (w - 1) / 1000), round(action.y * (h - 1) / 1000)
        sample = np.median(frame[max(y - 2, 0) : y + 3, max(x - 2, 0) : x + 3, :3], axis=(0, 1))
        low = np.append(np.clip(sample - 26, 0, 255), 0).astype(np.uint8)
        high = np.append(np.clip(sample + 26, 0, 255), 255).astype(np.uint8)

        def targets(image):
            mask = cv2.inRange(image, low, high)
            # Keep every matching pixel and the same four-way connectivity, but
            # avoid allocating a full-display label matrix for a small target.
            x, y, width, height = cv2.boundingRect(mask)
            if not width:
                return mask, []
            region = mask[y : y + height, x : x + width]
            count, _, stats, centres = cv2.connectedComponentsWithStats(region, connectivity=4)
            centres += (x, y)
            return mask, [(stats[i, cv2.CC_STAT_AREA], centres[i]) for i in range(1, count)]

        mask, found = targets(frame)
        if not found or cv2.countNonZero(mask) > 0.04 * h * w:
            raise Problem("That target does not stand out enough to chase.")
        smallest = 0.35 * max(area for area, _ in found)
        sx, sy = monitor["width"] / w, monitor["height"] / h
        # Stay inside the window being played so a stray match never hits the Dock.
        app = foreground() if sys.platform == "darwin" else None
        rect = front_window_info(app)[1] if app else None
        inside = rect and (
            rect["X"],
            rect["Y"],
            rect["X"] + rect["Width"],
            rect["Y"] + rect["Height"],
        )
        start_point = (round(x * sx) + monitor["left"], round(y * sy) + monitor["top"])
        if inside and not (
            inside[0] <= start_point[0] < inside[2] and inside[1] <= start_point[1] < inside[3]
        ):
            # The target is in a visible window behind the front one.
            inside = None
        hits, last, clicked = 0, None, 0.0
        start = seen = time.perf_counter()
        while not stop.is_set() and time.perf_counter() - start < limit and hits < 5000:
            if last and math.dist(self.mouse.position, last) > 36:
                raise Problem("You moved the pointer, so I stopped.")
            now = time.perf_counter()
            best = None
            for area, (cx, cy) in targets(grab())[1]:
                point = (round(cx * sx) + monitor["left"], round(cy * sy) + monitor["top"])
                # The app may not have redrawn since the last click; give it a moment.
                stale = last and math.dist(point, last) < 6 and now - clicked < 0.12
                if inside and not (
                    inside[0] <= point[0] < inside[2] and inside[1] <= point[1] < inside[3]
                ):
                    continue
                if area >= smallest and not stale and (best is None or area > best[0]):
                    best = (area, point)
            if best:
                self.mouse.position = last = best[1]
                self.mouse.click(self.buttons.left)
                hits += 1
                clicked = seen = time.perf_counter()
                if hits % 25 == 0:
                    progress(hits)
                    if app and foreground() != app:
                        break
            elif now - seen > 1.5:
                break
            else:
                time.sleep(0.002)
        return hits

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
        if action.kind == "script":
            # Moving the pointer stops a script, as it stops every other step.
            start = self.mouse.position
            moved = threading.Event()
            ran = applescript(action.text, stop=_Either(stop, moved, self.mouse, start))
            if moved.is_set():
                raise Problem("You moved the pointer, so I stopped.")
            return ran
        if stop.is_set():
            return
        if action.kind == "open":
            open_app(action.text)
            return
        if not permissions()[0]:
            raise Problem("Allow Accessibility access for Glide, then relaunch.")
        if sys.platform in ("darwin", "win32") and not foreground():
            raise Problem("Select the app to control and try again.")
        if action.kind in POINTER:
            monitor = screen()[1]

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


def shortcuts(summon, cancel, takeover, talk):
    """Only shortcut state is retained. Ordinary keys can interrupt an active plan.

    Control + Option/Alt + Space or a lone right Option/Alt tap toggles listening.
    Add Shift for the text prompt. Escape twice within a second stops everything.
    """
    from pynput.keyboard import Key, Listener

    control = {Key.ctrl, Key.ctrl_l, Key.ctrl_r}
    option = {Key.alt, Key.alt_l, Key.alt_r, Key.alt_gr}
    shift = {Key.shift, Key.shift_l, Key.shift_r}
    held = set()
    last_escape = 0
    lone = False

    def press(key):
        nonlocal last_escape, lone
        lone = key in (Key.alt_r, Key.alt_gr) and not held
        if key in control | option | shift:
            held.add(key)
        elif key == Key.space and held & control and held & option:
            if key not in held:  # Ignore auto-repeat until the space bar comes up.
                held.add(key)
                if held & shift:
                    summon()
                else:
                    talk()
        elif key == Key.esc:
            now = time.monotonic()
            if now - last_escape < 1:
                cancel()
                last_escape = 0
            else:
                last_escape = now
        else:
            takeover()

    def release(key):
        nonlocal lone
        held.discard(key)
        if lone and key in (Key.alt_r, Key.alt_gr):
            talk()
        lone = False

    listener = Listener(on_press=press, on_release=release)
    listener.start()
    return listener


SCRIPT_SECONDS = 60
SCRIPT_OUTPUT = 1500


# macOS shows its Automation and password prompts from these.
CONSENT = (
    "com.apple.UserNotificationCenter",
    "com.apple.SecurityAgent",
    "com.apple.accessibility.universalAccessAuthWarn",
)


def consent_showing():
    app = foreground() if sys.platform == "darwin" else None
    return bool(app) and app.bundleIdentifier() in CONSENT


class _Either:
    """A stop flag that is also set when the pointer moves away from where it was."""

    def __init__(self, stop, moved, mouse, start):
        self.stop, self.moved, self.mouse, self.start = stop, moved, mouse, start

    def is_set(self):
        here = self.mouse.position
        if not self.moved.is_set() and math.dist(here, self.start) > 36:
            if consent_showing():
                # The user is answering the macOS prompt the script is waiting on.
                self.start = here
            else:
                self.moved.set()
        return self.stop.is_set() or self.moved.is_set()


def applescript(source, timeout=SCRIPT_SECONDS, stop=None):
    """Run an approved AppleScript. Returns (ok, what it printed or the error), trimmed.

    Stop ends the script at once, so nothing keeps changing apps after the task stops."""
    if sys.platform != "darwin":
        return False, "AppleScript runs only on macOS."
    import subprocess

    try:
        # The script goes through stdin, never the command line.
        process = subprocess.Popen(
            ["/usr/bin/osascript", "-"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        return False, f"The script could not start: {exc.strerror or exc}."
    deadline, given = time.monotonic() + timeout, source.encode()
    while True:
        try:
            out, err = process.communicate(given, timeout=0.1)
            break
        except subprocess.TimeoutExpired:
            given = None
            stopped = stop is not None and stop.is_set()
            if stopped or time.monotonic() >= deadline:
                process.kill()
                process.communicate()
                if stopped:
                    return False, "Stopped before the script finished."
                return False, f"The script was still running after {timeout} s and was stopped."
    ok = process.returncode == 0
    text = (out if ok else err).decode(errors="replace").strip()
    text = text or ("(no output)" if ok else "failed")
    text = text if ok else "Error: " + text
    return ok, text if len(text) <= SCRIPT_OUTPUT else text[:SCRIPT_OUTPUT] + " …(cut)"
