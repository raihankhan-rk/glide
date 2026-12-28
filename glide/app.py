"""Glide desktop entry point. Widgets and focus changes stay on Qt's main thread."""

from dataclasses import asdict, fields, replace
from functools import partial
import json
import re
import os
import sys
from threading import Event, Thread
from time import monotonic, perf_counter

import numpy as np
from PySide6.QtCore import QMetaObject, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QIcon, QFont
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QMenu,
    QSystemTrayIcon,
    QWidget,
)

from . import desktop, health, providers, updates, voice
from .speech import Mouth
from .actions import POINTER, Problem, consequence, launch_command
from .art import (
    CURSOR_COLORS,
    CURSOR_MOTIONS,
    CURSOR_STYLES,
    ActionCursor,
    Orb,
    Overlay,
    Sky,
    brand,
    code,
    icon,
)
from .call import Call, tunnel_ready
from .conversation import (
    CHAT_PREFIX,
    DESKTOP,
    QUESTION,
    Turn,
    acknowledgement,
    history_for,
    text_only,
    voice_follow_up,
)
from .echo import DATA, load_library, save_library, write_local
from .engine import INTERRUPTED, Run, Settings
from .live import Session
from .mcp import Job
from .mic_test import MicTest
from .providers import PROVIDERS
from .widgets import (
    Bar,
    StatusCopy,
    Window,
    STYLE,
    TALK_KEYS,
    TYPE_KEYS,
    ModelPicker,
    Switch,
    button,
    choices,
    group,
    label,
    line,
    row,
    row_widget,
    stack,
)

CONFIG = DATA / "preferences.json"
STOP_WORDS = voice.STOP_WORDS
QUIET = 45  # seconds to accept follow-ups after a voice request


def field(name):
    item = label(name, "hint")
    item.setFixedWidth(70)
    return item


def background(fn, *args):
    Thread(target=fn, args=args, daemon=True).start()


def seen_by(settings):
    """Where a request's text went: the provider, and for a custom one, which endpoint."""
    return (settings.provider, settings.base.rstrip("/") if settings.provider == "custom" else "")


def read_settings():
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf8"))
        settings = Settings()
        settings.models.update(
            {k: v for k, v in saved.pop("models", {}).items() if k in PROVIDERS and type(v) is str}
        )
        # A setting another version added must not reset all the others.
        known = {item.name for item in fields(Settings)}
        settings = replace(settings, **{k: v for k, v in saved.items() if k in known})
        for field_name, options in (
            ("cursor_style", CURSOR_STYLES),
            ("cursor_color", CURSOR_COLORS),
            ("cursor_motion", CURSOR_MOTIONS),
        ):
            option = getattr(settings, field_name)
            if not isinstance(option, str) or option not in options:
                setattr(settings, field_name, next(iter(options)))
        if (
            settings.provider in PROVIDERS
            and settings.speed in (0, 0.12, 0.38)
            and settings.confirm in ("risky", "all")
            and all(type(v) is str for v in (settings.rules, settings.base, settings.hosts))
            and type(settings.guide) is bool
            and type(settings.wake) is bool
            and type(settings.parakeet) is bool
            and type(settings.speak) is bool
            and type(settings.live) is bool
            and type(settings.live_model) is str
        ):
            return settings
    except (TypeError, ValueError, AttributeError, OSError):
        pass
    return Settings()


class Controller(QObject):
    notice = Signal(object, object)
    done = Signal(object, str, bool)
    show_bar = Signal()
    stop_all = Signal()
    talk = Signal()
    voice_update = Signal(object, object, str, bool)
    test_result = Signal(object, str, object)
    volume = Signal(object, float)
    report = Signal(str, bool)
    connected = Signal(str)
    transfer = Signal(object, str, bool, bool, bool)
    remote = Signal(object, str, str)
    agent = Signal(object)
    spoken = Signal(object, str, object)
    checked = Signal(int, object)

    def __init__(self, served=False):
        super().__init__()
        self.settings = read_settings()
        self.mouth = Mouth()
        self.agent.connect(self.serve)
        self.spoken.connect(self.on_live)
        self.checked.connect(self.surveyed)
        self.stream = None
        self.calls = []  # live tool calls waiting for the one before them
        self.heard_at = 0.0
        self.mic_deadline = 0.0
        # Show audio feedback on a tentative wake phrase without granting it command authority.
        self.wake_preview_until = 0.0
        self.first = ""
        self.paused = False
        self.checks = None
        self.session = []
        self.draft = ""
        self.recording = None
        self.task = self.pending = self.listener = None
        self.mic = self.recognizer = self.installing = None
        self.mic_test = None
        self.reset_voice_turn()
        self.ollama = None
        self.call = None
        self.on_call = False
        self.step = 0
        self.target = desktop.foreground()
        self.device = None
        self.display = QApplication.primaryScreen()
        self.copies = []
        self.overlay = Overlay()
        self.action_cursor = ActionCursor()
        self.bar = Bar(self)
        self.window = Window(self)
        self.survey_id = 0
        # Settings changed on another tab must not leave Home showing how things were.
        self.window.tabs.currentChanged.connect(lambda index: index or self.survey())
        self.notice.connect(self.handle)
        self.done.connect(self.finish)
        self.show_bar.connect(self.toggle)
        self.stop_all.connect(self.stop)
        self.talk.connect(self.microphone)
        self.voice_update.connect(self.speech)
        self.test_result.connect(self.show_test_result)
        self.volume.connect(self.level)
        self.report.connect(self.reported)
        self.connected.connect(self.connection_changed)
        self.transfer.connect(self.progress)
        self.remote.connect(self.phone_event)
        self.bar.changed.connect(self.mirror)
        self.focus_timer = QTimer(self, interval=500)
        self.focus_timer.timeout.connect(self.track)
        self.focus_timer.start()
        self.updater = None if served else updates.start(self)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(QIcon(brand(64)))
            menu = QMenu()
            menu.addAction("Open Glide", self.summon)
            menu.addAction("Glide Home…", self.preferences)
            if self.updater:
                check = menu.addAction("Check for Updates…")
                check.triggered.connect(lambda: self.updater.check())
                menu.aboutToShow.connect(lambda: check.setEnabled(updates.idle(self)))
            menu.addSeparator()
            menu.addAction("Quit Glide", self.quit)
            self.tray.setContextMenu(menu)
            self.tray.setToolTip("Glide")
            self.tray.show()
        self.present_bar()
        QApplication.instance().primaryScreenChanged.connect(self.display_changed)
        if QApplication.platformName() == "cocoa":
            QApplication.instance().screenRemoved.connect(self.display_changed)
            desktop.watch_spaces(self.space_changed)
        # Call Glide captures guide marks and approval targets with the desktop.
        desktop.pin(self.overlay, hide_from_capture=False)
        # Settings shows the pairing code, which a phone already on a call must not read.
        desktop.unseen(self.window)
        self.placeholder()
        if desktop.permissions()[0]:
            self.listener = desktop.shortcuts(
                self.show_bar.emit, self.stop_all.emit, self.takeover, self.talk.emit
            )
        if served:
            pass  # a coding agent is the model; nothing has to be chosen first
        elif not providers.ready(self.settings):
            self.preferences()
        elif not all(desktop.permissions()):
            self.summon()
            self.bar.say("Glide needs Screen Recording and Accessibility. Open Settings to allow.")
        if self.settings.wake and voice.available():
            self.listen()

    # ---- pill -----------------------------------------------------------------------------

    def present_bar(self):
        if self.paused:
            return
        self.bar.show()
        self.bar.place()
        desktop.pin(self.bar)
        self.sync_displays(repin=True)

    def choose_display(self, *, primary=False):
        if QApplication.platformName() != "cocoa":
            return
        screen = QApplication.primaryScreen()
        if not primary and not (self.on_call or self.stream):
            screen = QApplication.screenAt(QCursor.pos()) or screen
        if self.display != screen:
            self.display = screen
            self.overlay.hide()
            self.present_bar()

    def sync_displays(self, repin=False):
        if QApplication.platformName() != "cocoa":
            return
        others = [s for s in QApplication.screens() if s != self.display and not self.paused]
        while len(self.copies) > len(others):
            copy = self.copies.pop()
            copy.hide()
            copy.deleteLater()
        for index, screen in enumerate(others):
            if index == len(self.copies):
                self.copies.append(StatusCopy())
            copy = self.copies[index]
            copy.sync(self.bar, screen.availableGeometry())
            if repin or not copy.isVisible():
                copy.show()
                desktop.pin(copy)

    def space_changed(self):
        if self.paused:
            return
        self.check_review_window()
        if self.action_cursor.isVisible():
            desktop.pin(self.action_cursor)
        self.present_bar()
        # macOS may finish ordering full-screen windows after the Space notification.
        QTimer.singleShot(350, self.present_bar)

    def display_changed(self, screen):
        if screen:
            self.display = QApplication.primaryScreen()
            if self.task:
                self.cancel()
            self.overlay.hide()
            self.present_bar()

    def track(self):
        if self.updater:
            self.updater.resumeIfIdle()
        front = desktop.foreground()
        self.check_review_window()
        if not self.paused and not self.task and not self.bar.open and not self.overlay.isVisible():
            self.choose_display()
        self.sync_displays()
        if front and front != self.target:
            if not self.task:
                self.overlay.hide()
                # Keep the answer and any draft available when the user reopens the pill.
                if not self.pending and self.bar.text.objectName() != "error":
                    self.bar.expand(False)
            self.present_bar()
        self.target = front or self.target
        self.expire_follow_ups()
        if self.wake_preview_until and monotonic() >= self.wake_preview_until:
            self.wake_preview_until = 0.0
            self.refresh()
        if self.mic_deadline and monotonic() >= self.mic_deadline:
            self.mic_deadline = 0.0
            self.bar.voice_status("Check mic")
            if self.mic_test:
                self.mic_test.status.setText("Check microphone")
        if self.call and self.call.live() != self.on_call:
            self.on_call = not self.on_call
            if self.tray:
                self.tray.setToolTip("Glide   ·   phone connected" if self.on_call else "Glide")
            if self.on_call and not self.task and self.bar.bubble.isHidden():
                self.bar.say("Your phone is connected to Glide.")
            self.rebuild("call")
            if self.window.isVisible() and self.window.tabs.currentIndex() == 0:
                self.survey()
        # A forgotten live session would keep sending the microphone and screen to Google.
        quiet = not self.task or self.pending is not None
        if self.stream and quiet and monotonic() - self.heard_at > QUIET:
            self.end_live()
            # Another task's approval may still be showing; leave its bubble alone.
            if self.pending is None:
                self.bar.say(f"Live voice ended after {QUIET} seconds of quiet.")
        task = self.task
        if task and task.watch is not None and not task.busy:
            from math import dist

            if dist(task.device.mouse.position, task.watch) > 36:
                task.stop.set()

    def takeover(self):
        task = self.task
        if task and not task.chat and not task.device.writing and self.pending is None:
            task.stop.set()

    def toggle(self):
        # macOS keeps calling the pill the active window after another app takes over.
        active = QApplication.applicationState() == Qt.ApplicationActive
        if self.bar.open > 0.5 and not self.task and active and self.bar.isActiveWindow():
            self.minimize()
        else:
            self.summon()

    def minimize(self):
        self.cancel()
        self.bar.say()
        self.bar.expand(False)
        desktop.restore(self.target)

    def summon(self):
        if self.paused:
            self.unpause()
        if not self.task:
            self.choose_display()
        self.target = desktop.foreground() or self.target
        self.bar.expand()
        self.bar.show()
        self.bar.raise_()
        self.bar.activateWindow()
        self.bar.focus_prompt()
        # Open the connection now so the first look does not pay for it.
        background(providers.warm, replace(self.settings))

    def cancel(self, *, replacing=False):
        self.follow_ups.clear()
        self.action_cursor.hide()
        self.overlay.hide()
        if self.task:
            self.task.stop.set()
            if not replacing and getattr(self.task, "watching", False):
                # Recorded so "keep going" can pick a stopped watch back up.
                stopped = Turn(self.task.prompt, INTERRUPTED, seen_by(self.task.settings))
                self.session = (self.session + [stopped])[-30:]
            if self.task.job:
                self.task.job.settle("Stopped by the user or by a newer request.", True)
            self.task = None
            if replacing or self.follow_until or self.stream:
                self.bar.say()
                self.bar.collapse_for_task()
            else:
                self.bar.say("Stopped.")
            # Stopping a live step also drops the ones queued behind it.
            calls, self.calls = self.calls, []
            for call in calls if self.stream else ():
                background(self.stream.answer, call[0], "Stopped by the user.", True)
        self.pending = None
        self.refresh()

    def stop(self):
        self.mouth.hush()
        self.wake_preview_until = 0.0
        self.cancel()
        if self.mic_test:
            self.mic_test.reject()
        if self.stream:
            self.end_live()
        if self.settings.wake:
            self.reset_voice_turn()
            self.refresh()
        else:
            self.end_voice()
        if self.installing:
            self.installing.set()
            self.installing = None
            self.window.say("Download cancelled.")

    def quit(self):
        self.paused = True  # nothing may start listening again on the way out
        self.stop()
        self.end_voice()
        if self.listener:
            self.listener.stop()
        self.hang()
        QApplication.quit()

    def store(self):
        try:
            write_local(CONFIG, asdict(self.settings))
        except OSError:
            self.window.say("Could not save preferences.", True)

    def pause(self):
        """Glide stays open but stops listening and gets out of the way."""
        self.paused = True
        self.stop()
        self.end_voice()
        self.bar.hide()
        self.sync_displays()
        self.rebuild()

    def unpause(self):
        self.paused = False
        self.present_bar()
        if self.settings.wake and voice.available():
            self.listen()
        self.rebuild()

    @property
    def listening(self):
        return bool(
            self.stream
            or (self.mic and (self.awake or self.follow_until or self.wake_preview_until))
        )

    def refresh(self):
        # Keep takeover detection responsive, but avoid polling the OS nine times a
        # second just to remember the last application when nothing is happening.
        interval = 110 if self.task or self.stream else 500
        if self.focus_timer.interval() != interval:
            self.focus_timer.setInterval(interval)
        if not self.mic or self.awake or self.follow_until:
            self.wake_preview_until = 0.0
        listening = self.listening
        if listening != bool(self.bar.voice_label.text()):
            self.rebuild("home")
        if not listening:
            self.mic_deadline = 0.0
            self.bar.voice_status("")
        elif not self.bar.voice_label.text():
            self.bar.voice_status("Connecting…" if self.stream else "Starting…")
            if not self.stream:
                self.mic_deadline = monotonic() + 3
        self.bar.working(bool(self.task), listening)
        self.placeholder()

    def placeholder(self, text=""):
        self.bar.edit.setPlaceholderText(
            text
            or (self.bar.voice_label.text() if self.bar.open == 0 else "")
            or ("Show me how to…" if self.settings.guide else "Ask Milo…")
        )
        self.mirror()

    def submit(self):
        prompt = self.bar.edit.text().strip()
        if not prompt:
            self.bar.edit.setFocus()
            return
        self.bar.edit.clear()
        self.ask(prompt)

    def ask(self, prompt, *, spoken=False):
        if self.pending and self.pending.kind == "input":
            self.pending.value = prompt
            self.approve()
            return
        if self.stream and CHAT_PREFIX.match(prompt):
            # Live continuously shares the screen and takes a fresh look on typed input.
            self.end_live()
        if self.stream and prompt.casefold() not in STOP_WORDS:
            # Typed words join the conversation the live model is already in.
            self.heard_at = monotonic()
            self.placeholder(prompt)
            if self.stream.ready:
                background(self.stream.text, prompt)
            else:
                self.first = f"{self.first} {prompt}".strip()  # sent once connected
            return
        self.start(prompt, spoken=spoken)

    # ---- running a request ----------------------------------------------------------------

    def serve(self, job):
        """A coding agent or the live model asked for something. Runs on the main thread."""
        self.window.hide()
        before = self.task
        self.start(job.prompt, script=job.script, primary=True)
        if self.task and self.task is not before:
            self.task.job = job
        else:
            job.settle(self.bar.text.text() or "Could not start.", True)

    def start(self, prompt, routine=None, script=None, *, spoken=False, primary=False):
        started = monotonic()
        self.preopened = None
        self.mouth.hush()
        if prompt.casefold() in STOP_WORDS:
            self.cancel()
            return
        if routine is None and not script and prompt.lower().startswith("echo "):
            try:
                library = load_library()
                routine = next(
                    (v for k, v in library.items() if k.casefold() == prompt[5:].casefold()), None
                )
                if not routine:
                    raise Problem("No Echo by that name.")
            except Problem as exc:
                self.bar.say(str(exc), True)
                return
        if self.task:
            interrupted = Turn(self.task.prompt, INTERRUPTED, seen_by(self.task.settings))
            self.session = (self.session + [interrupted])[-30:]
            self.cancel(replacing=True)
        else:
            self.overlay.hide()
        self.bar.say()
        self.choose_display(primary=primary)
        self.target = desktop.foreground() or self.target
        history = history_for(self.session, seen_by(self.settings))
        chat = not (routine or script) and text_only(prompt, history)
        if not chat and self.device is None:
            try:
                self.device = desktop.Desktop()
            except Exception:
                words = prompt.strip().casefold()
                if routine or script or not QUESTION.match(words) or DESKTOP.search(words):
                    self.bar.say(
                        "Could not reach the mouse and keyboard. Check OS permissions.", True
                    )
                    return
                # A question can still get an answer without the screen.
                chat = True
        # Collapse the editor before the first screen observation.
        self.bar.collapse_for_task()
        self.present_bar()
        task = Run(
            self.device,
            replace(self.settings, models=self.settings.models.copy()),
            lambda e: self.notice.emit(task, e),
            history,
            self.recording is not None,
        )
        task.prompt = prompt
        task.chat = chat
        task.display_rect = (
            self.display.geometry().getRect() if QApplication.platformName() == "cocoa" else None
        )
        task.spoken = spoken
        # An exact app/site launch doesn't use the previous window. A compound
        # request, Echo or agent script can still depend on that window.
        if not chat and (routine or script or not launch_command(prompt, spoken=spoken)):
            task.target = self.target
        task.started = started
        self.task = task
        self.refresh()
        if spoken:
            self.bar.transcript(prompt)
        self.placeholder(prompt)
        # Always defer by at least one event-loop turn. serve() attaches the MCP/Live
        # job and its reference frame after start() returns.
        self.restore_then(task, partial(self.launch, task, routine, script))

    def restore_then(self, task, callback, *, delay=0):
        """Allow asynchronous activation to settle without blocking the Qt thread."""
        target = task.target
        pending = self.pending
        desktop.restore(target)
        started = monotonic()

        def check(retried=False):
            if self.task is not task or self.pending is not pending:
                return
            if task.stop.is_set():
                self.cancel()
                return
            front = desktop.foreground()
            elapsed = monotonic() - started
            if not target or front is not None or elapsed >= 1.2:
                callback(front)
                return
            if not retried and elapsed >= 0.25:
                desktop.restore(target)
                retried = True
            QTimer.singleShot(16, partial(check, retried))

        QTimer.singleShot(delay, check)

    def launch(self, task, routine, script, front):
        if task.target and front != task.target:
            self.finish(task, "Couldn’t focus the last app. Click it, then ask again.", True)
            return
        task.target = front
        self.action_cursor.configure(
            task.settings.cursor_style, task.settings.cursor_color, task.settings.cursor_motion
        )
        self.show_action()
        task.cursor_pending = sys.platform != "darwin"
        task.timing("dispatch", task.started)
        background(self.run, task, routine, script)

    def run(self, task, routine, script=None):
        try:
            if task.display_rect:
                desktop.select_display(*task.display_rect)
            reply = task.execute(task.prompt, routine, script)
            self.done.emit(task, reply, False)
        except Problem as exc:
            self.done.emit(task, str(exc), True)
        except Exception:
            self.done.emit(task, "Desktop unavailable. Check permissions and your display.", True)
        finally:
            desktop.release()

    def handle(self, task, event):
        if self.task is not task or task.stop.is_set():
            return
        task.target = desktop.foreground() or task.target
        if event.kind == "answer":
            if self.bar.text.text():
                self.bar.text.setText(event.message)
                self.bar.arrange()
            else:
                self.bar.say(event.message)
        elif event.kind == "clear":
            self.action_cursor.hide()
            self.overlay.hide()
        elif event.kind == "restore_cursor":
            self.action_cursor.show()
            desktop.pin(self.action_cursor)
        elif event.kind == "uncover":
            if self.bar.uncover(event.action):
                event.value = "moved"
        elif event.kind == "mark":
            self.action_cursor.hide()
            self.bar.uncover(event.action)
            origin = self.bar.orb.mapToGlobal(self.bar.orb.rect().center())
            self.overlay.mark(event.action, origin=origin, screen=self.display)
            self.bar.task_status("Pointing")
            self.bar.raise_()
        elif event.kind in ("status", "acted"):
            if event.action:
                self.show_action(event.action)
            self.bar.task_status(event.message if event.kind == "status" else "Working")
            self.placeholder(event.message + "…" if event.kind == "status" else event.message)
        elif event.kind == "say":
            self.placeholder(event.message)
        elif event.kind == "input":
            self.follow_ups.clear()
            self.action_cursor.hide()
            self.pending = event
            self.bar.say("Echo needs the text for this step. Type it and press Return.")
            self.bar.activateWindow()
            self.bar.focus_prompt()
            return
        else:
            self.action_cursor.hide()
            if event.kind == "approve":
                event.window_id = desktop.front_window(task.target)
            self.pending = event
            self.show_review(event)
            return
        event.ready.set()

    def show_review(self, event):
        self.follow_ups.clear()
        self.step += 1
        message = event.message + ("?" if event.kind == "approve" else "")
        if event.kind == "approve" and event.action.kind == "script":
            # Show the whole script, so Allow means allowing what it actually does.
            message = "Run this AppleScript?\n" + event.action.text.strip()
            if getattr(self.task, "job", None):
                message += "\nIts output goes back to the agent that sent this request."
        if event.kind == "approve":
            message += "\n" + consequence(event.action)
        event.voice_code = ""
        if (
            event.kind == "approve"
            and self.task.spoken
            and not getattr(self.task, "phone", None)
            and self.mic
            and not self.task.job
            and not self.stream
            and not self.on_call
        ):
            # Only speech that starts after the card appears can answer it.
            self.voice_turn = object()
            event.voice_code = "spoken"
            message += "\nSay “allow” or “deny”."
            if self.speaks(self.task):
                self.mouth.speak(event.message + "?")
        if event.kind == "approve" and event.action.kind in POINTER:
            self.overlay.mark(event.action, True, screen=self.display)
            self.bar.raise_()
        self.bar.say(
            message,
            approve="Next step" if event.kind == "next" else "Approve",
        )

    def check_review_window(self):
        """Only offer approval while the original window is in view."""
        event = self.pending
        if not event or event.window_id is None:
            return True
        target = self.task.target
        front = desktop.foreground()
        other_app = front is not None and front != target
        away = other_app or desktop.front_window(target) != event.window_id
        if away == event.waiting_for_window:
            return not away
        event.waiting_for_window = away
        if away:
            self.overlay.hide()
            self.bar.say("Return to the original window to review this step.")
        else:
            self.show_review(event)
        # Discard any approval made against the previous view, including from a phone.
        return False

    def show_action(self, action=None):
        origin = self.bar.orb.mapToGlobal(self.bar.orb.rect().center())
        screen = self.display.geometry()
        if action and action.kind in POINTER:
            x, y = (action.x2, action.y2) if action.kind == "drag" else (action.x, action.y)
            target = screen.topLeft() + QPoint(
                round(x * (screen.width() - 1) / 1000), round(y * (screen.height() - 1) / 1000)
            )
        elif action and action.kind in ("type", "scroll") and screen.contains(QCursor.pos()):
            target = QCursor.pos()
        elif action and action.kind == "key" and self.action_cursor.isVisible():
            return
        else:
            # A launch or shortcut has no screen coordinates. Animate below the strip.
            target = origin + QPoint(34, 56)
        self.action_cursor.land(origin, target)

    def approve(self):
        if not self.pending or not self.task or not self.check_review_window():
            return
        event = self.pending
        event.voice_code = ""
        self.overlay.hide()
        self.bar.say()
        self.bar.collapse_for_task()
        if self.task.spoken:
            self.bar.transcript(self.task.prompt)
        if event.kind == "next":
            QTimer.singleShot(85, partial(self.resume, self.task, event, None))
        else:
            self.restore_then(
                self.task, partial(self.resume, self.task, event, step=self.step), delay=85
            )

    def resume(self, task, event, front, *, step=None):
        if self.task is not task or event is not self.pending:
            return
        if (step is not None and step != self.step) or not self.check_review_window():
            return
        if event.kind != "next" and task.target and front != task.target:
            self.cancel()
            self.bar.say("The active app changed. Try again.", True)
            return
        self.pending = None
        event.ready.set()

    def finish(self, task, message, error):
        if self.task is not task:
            return
        task.timing("total", task.started)
        self.task = self.pending = None
        self.action_cursor.hide()
        if task.job:
            task.job.settle(message, error)
        if error:
            self.overlay.hide()
        elif self.recording is not None:
            self.recording.extend(task.steps)
            self.rebuild("echo")
        if not (task.job and task.job.script):
            turn = Turn(
                task.prompt,
                message,
                seen_by(task.settings),
                # A watch the user stopped can still pick up with "keep going".
                awaiting_reply=(task.awaiting_reply and not error)
                or bool(error and getattr(task, "watching", False)),
                chat=task.chat and not error,
            )
            self.session = (self.session + [turn])[-30:]
        self.rebuild("history")
        if self.follow_until and task.spoken and not getattr(task, "phone", None):
            self.follow_until = monotonic() + QUIET
            if error or task.awaiting_reply:
                self.follow_ups.clear()
            elif self.follow_ups:
                self.start(self.follow_ups.pop(0), spoken=True)
                return
        seconds = monotonic() - task.started
        took = f"{seconds * 1000:.0f} ms" if seconds < 1 else f"{seconds:.1f} s"
        if task.count:
            took += f"   ·   {task.count} action{'s' if task.count > 1 else ''}"
        compact = not (
            error or task.chat or task.awaiting_reply or task.settings.guide
        ) and acknowledgement(message, task.prompt if task.count else "")
        self.bar.say(message, error, "" if error else took, compact=compact)
        if self.speaks(task) and not compact and message != "Stopped.":
            self.mouth.speak(message)
        self.refresh()
        if task.spoken and not self.stream:
            self.bar.transcript(task.prompt)
        if self.call and self.call.active(getattr(task, "phone", None)):
            self.call.tell(reply_id=self.call.version + 1)

    def speaks(self, task):
        # Only answers to local speech are spoken; Gemini Live has its own voice.
        return (
            self.settings.speak
            and task.spoken
            and not getattr(task, "phone", None)
            and not task.job
            and not self.stream
            and not self.on_call
        )

    # ---- live voice -----------------------------------------------------------------------

    def go_live(self, first=""):
        self.end_voice()
        try:
            session = Session(
                providers.key("gemini"),
                self.settings.live_model.strip(),
                self.settings.rules,
                lambda kind, value: self.spoken.emit(session, kind, value),
                os.environ.get("GLIDE_LIVE_URL"),
                # Live models aim badly once they have seen more than one screenshot.
                hands=providers.ready(self.settings)
                and bool(self.settings.models.get(self.settings.provider)),
            )
        except Problem as exc:
            self.bar.say(str(exc), True)
            return
        self.stream, self.first, self.heard_at = session, first, monotonic()
        self.rebuild("home")
        background(session.run)
        self.show_voice()
        self.refresh()

    def end_live(self):
        session, self.stream = self.stream, None
        self.rebuild("home")
        self.calls = []
        if session:
            session.close()
        # Its unfinished step ends with it, including one still waiting for approval.
        if self.task and hasattr(self.task.job, "ident"):
            self.cancel()
        if self.settings.wake and voice.available() and not self.paused:
            self.listen()
        self.refresh()

    def on_live(self, session, kind, value):
        if session is not self.stream:
            return
        if kind == "level":
            self.mic_sample(value)
            return
        if kind in ("heard", "said", "act"):
            self.heard_at = monotonic()
        if kind == "ready":
            if self.bar.voice_label.text() == "Connecting…":
                self.bar.voice_status("Starting…")
                self.mic_deadline = monotonic() + 3
            if self.first:
                background(session.text, self.first)
                self.first = ""
        elif kind == "mic_error":
            self.mic_deadline = 0.0
            self.bar.voice_status("Check mic")
            if not self.pending:
                self.bar.say(value, True)
        elif kind == "heard":
            self.placeholder(value)
        elif kind == "said" and not self.task or kind == "notice":
            self.bar.say(value, compact=kind == "said" and acknowledgement(value))
        elif kind == "act" and self.task and hasattr(self.task.job, "ident"):
            # Calls that arrive together take turns, so none of them cancels another.
            self.calls.append(value)
        elif kind == "next" and self.calls:
            self.on_live(session, "act", self.calls.pop(0))
        elif kind == "act":
            ident, work, frame = value
            if isinstance(work, str):  # a task for Glide's own model
                job = Job(work)
            else:
                job = Job(f"Live   ·   {len(work)} command{'s' if len(work) > 1 else ''}", work)
                job.frame = frame
            job.ident = ident
            self.serve(job)

            def reply():
                job.ready.wait()
                session.answer(ident, job.reply, job.error)
                self.spoken.emit(session, "next", None)

            background(reply)
        elif kind == "cancel":
            # The user spoke over a step the model had just asked for.
            self.calls = [call for call in self.calls if call[0] not in value]
            job = self.task and self.task.job
            if job and getattr(job, "ident", None) in value:
                calls, self.calls = self.calls, []  # the model's other calls still stand
                self.cancel()
                self.calls = calls
        elif kind == "error":
            self.end_live()
            self.bar.expand()
            self.bar.say(value, True)
        elif kind == "closed":
            self.end_live()

    # ---- calls from a phone ---------------------------------------------------------------

    def mirror(self):
        """Keep the phone showing what the pill shows."""
        if not self.call:
            return
        bar = self.bar
        shown = bool(bar.text.text())
        waiting = bool(self.pending and self.pending.kind != "input")
        self.call.tell(
            busy=bool(self.task),
            status=bar.edit.placeholderText() if self.task else "",
            text=bar.text.text() if shown else "",
            error=shown and bar.text.objectName() == "error",
            meta=bar.meta.text() if shown else "",
            approve=bar.approve_label if shown and waiting else "",
            step=self.step,
        )

    def phone_event(self, phone, kind, text):
        # A queued signal from a disconnected phone cannot control the next call.
        if self.call and (kind == "ready" or self.call.active(phone)):
            self.phoned(kind, text)

    def phoned(self, kind, text):
        """A paired phone asked for something. Runs on the main thread."""
        if not self.call:
            return
        if kind == "ready":
            self.rebuild("call")
        elif kind in ("ask", "speech"):
            entering_text = kind == "ask" and self.pending and self.pending.kind == "input"
            if not entering_text and text.casefold() in STOP_WORDS:
                self.cancel()
                return
            if self.pending and self.pending.kind != "input":
                # A conversation near a live microphone must never dismiss a review.
                return
            # Settings would sit in front of the app Glide has to work in.
            self.window.hide()
            before = self.task
            self.ask(text, spoken=kind == "speech")
            if self.task and self.task is not before:
                self.task.phone = self.call.phone
        elif kind == "approve":
            # Only the step the phone was showing; a newer one has to be seen first.
            if text == str(self.step):
                self.approve()
        elif kind == "stop":
            self.cancel()

    def dial(self, anywhere):
        self.hang()
        try:
            self.call = Call(self.remote.emit, anywhere, parakeet=self.settings.parakeet)
        except OSError:
            self.window.say("Could not start listening for calls.", True)
            return
        self.mirror()
        self.preferences()

    def hang(self):
        if self.call:
            self.call.close()
            self.call = None
            self.on_call = False
            if self.tray:
                self.tray.setToolTip("Glide")

    def call_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        call = self.call
        if not call:
            layout.addWidget(
                label(
                    "Scan a code to see this screen, send requests and review steps from your phone’s browser.",
                    "hint",
                    True,
                )
            )

            def choice(title, hint, anywhere, role):
                words = QWidget()
                lines = stack(words, 0, 0, 2)
                lines.addWidget(label(title, "heading"))
                lines.addWidget(label(hint, "small", True))
                go = button("Turn on", partial(self.dial, anywhere), role=role, width=0, height=32)
                choice_row = row(words, go, spacing=16)
                choice_row.setStretch(0, 1)
                return choice_row, go

            ready = bool(tunnel_ready())
            far, go = choice(
                "From anywhere",
                "Talk to Milo or type. Encrypted through a Cloudflare tunnel, even on Wi-Fi."
                if ready
                else "Needs cloudflared. Install it, then reopen Settings.",
                True,
                "primary" if ready else "soft",
            )
            go.setEnabled(ready)
            near, _ = choice(
                "On this network",
                "Text only. Use a trusted network because the connection is unencrypted.",
                False,
                "soft",
            )
            layout.addWidget(group(far, line(), near))
        else:
            link = call.invite()
            if link:
                picture = QLabel()
                picture.setPixmap(code(link))
                picture.setAlignment(Qt.AlignCenter)
                state = label("Scan with your phone's camera", "hint")
                state.setAlignment(Qt.AlignCenter)
                layout.addWidget(group(picture, state))
            elif not call.phone:
                layout.addWidget(group(label(call.problem or "Getting an address…", "hint", True)))
            layout.addWidget(
                group(
                    row(
                        label(
                            "Phone connected"
                            if self.on_call and call.phone
                            else "Phone paired"
                            if call.phone
                            else "No phone paired yet",
                            "good" if call.phone else "",
                        ),
                        None,
                        button("Forget", self.unpair, role="soft", width=0, height=32),
                    ),
                    row(
                        label("Calls are on", ""),
                        None,
                        button("Turn off", self.hang_up, role="danger", width=0, height=32),
                    ),
                )
            )
            layout.addWidget(
                label(
                    "Codes change every minute. One phone can see this screen and approve actions "
                    "for up to an hour. Keep the code private. "
                    + (
                        "The screen travels through Cloudflare's network to reach your phone. "
                        if call.anywhere
                        else ""
                    )
                    + "Keep this computer awake and unlocked. Turn off calls when done.",
                    "hint",
                    True,
                )
            )
        layout.addStretch()
        return content

    def unpair(self):
        if self.call:
            self.call.forget()
        self.preferences()

    def hang_up(self):
        self.hang()
        self.preferences()

    # ---- settings window ------------------------------------------------------------------

    def preferences(self):
        opening = not self.window.isVisible()
        self.pages()
        if self.window.tabs.currentIndex() == 0 and (opening or self.checks is None):
            self.survey()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def pages(self):
        self.window.refresh()

    def survey(self, probe=True):
        calling = "phone" if self.on_call else "on" if self.call else "off"
        settings = replace(self.settings, models=self.settings.models.copy())
        shortcuts = bool(self.listener)
        self.survey_id += 1
        request = self.survey_id
        background(
            lambda: self.checked.emit(request, health.survey(settings, shortcuts, calling, probe))
        )

    def surveyed(self, request, checks):
        if request == self.survey_id:
            self.checks = checks
            self.rebuild("home")

    def recheck(self):
        self.checks = None
        self.rebuild()
        self.survey()

    def open_page(self, name):
        self.window.tabs.setCurrentIndex(self.window.names.index(name))
        if not self.window.isVisible():
            return self.preferences()
        # Already open: bring it forward without rebuilding, so nothing typed is lost.
        self.window.raise_()
        self.window.activateWindow()

    def home_talk(self):
        self.window.hide()
        self.microphone()

    def home_type(self):
        self.window.hide()
        self.summon()

    def home_page(self):
        from .native_home import home_page

        if (native := home_page(self)) is not None:
            return native
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        listening = self.listening
        state = "Paused" if self.paused else "Listening" if listening else "Running"
        hero = Sky()
        text = stack(hero, 16, 12, 6)
        pause = button(
            "Resume" if self.paused else "Pause",
            self.unpause if self.paused else self.pause,
            "play" if self.paused else "pause",
            "soft",
            0,
            28,
        )
        text.addLayout(row(label(state, "hint" if self.paused else "good"), None, pause))
        text.addLayout(row(None, Orb(64), None))
        title = (
            "Glide is paused"
            if self.paused
            else "I’m listening."
            if listening
            else "Hey, I’m Milo."
        )
        text.addLayout(row(None, label(title, "section"), None))
        if self.stream:
            text.addLayout(row(None, label("Audio and screenshots go to Google.", "hint"), None))
        text.addSpacing(6)
        talk = "Stop" if listening else "Talk"
        text.addLayout(
            row(
                None,
                button(
                    f"{talk}   {TALK_KEYS}",
                    self.home_talk,
                    "stop" if listening else "wave",
                    "primary",
                    0,
                    38,
                    color="#ffffff",
                ),
                button(
                    f"Type   {TYPE_KEYS}",
                    self.home_type,
                    "keyboard",
                    "type",
                    0,
                    38,
                    color="#ffffff",
                ),
                None,
                spacing=10,
            )
        )
        layout.addWidget(hero)
        checks = self.checks
        layout.addWidget(
            row_widget(
                label("Checking…" if checks is None else health.summary(checks), "heading"),
                None,
                button("Check again", self.recheck, "refresh", width=108, height=32),
            )
        )
        rows = []
        for check in sorted(checks or (), key=lambda item: item.state != "bad"):
            symbol, color = {
                "good": ("check", "#30d158"),
                "bad": ("alert", "#ff9f0a"),
                "off": ("minus", "#8e8e93"),
            }[check.state]
            status = label()
            status.setPixmap(icon(symbol, color).pixmap(18, 18))
            status.setAccessibleName(
                {"good": "Ready", "bad": "Needs attention", "off": "Off"}[check.state]
            )
            name = label(check.name, "name")
            name.setFixedWidth(
                max(124, name.fontMetrics().horizontalAdvance("Screen Recording") + 4)
            )
            items = [status, name, label(check.detail, "hint", True)]
            if check.fix:
                call = self.access if check.go == "access" else partial(self.open_page, check.go)
                role = "primary" if check.state == "bad" else "soft"
                fix = button(check.fix, call, role=role, width=0, height=28)
                fix.setAccessibleName(f"{check.fix} {check.name}")
                items.append(fix)
            entry = row_widget(*items, spacing=10)
            entry.layout().setStretch(2, 1)
            entry.setMinimumHeight(32)
            if rows:
                rows.append(line())
            rows.append(entry)
        if rows:
            card = group(*rows)
            card.layout().setSpacing(5)
            layout.addWidget(card)
        layout.addWidget(label("Closing this window leaves Glide running.", "small"))
        layout.addStretch()
        return content

    def rebuild(self, page=None):
        """Refresh an open Settings window in place, without taking focus from the app in use."""
        if self.window.isVisible() and (page is None or page == self.window.page):
            self.pages()

    def find_local(self):
        self.ollama = providers.local_models() or ()
        self.report.emit("", False)

    def reported(self, message, error):
        if not message:
            if self.settings.provider == "ollama":
                self.rebuild("model")
            return
        self.window.say(message, error)

    def connection_changed(self, message):
        if self.window.page in ("model", "voice"):
            self.rebuild()
        self.window.say(message)
        self.refresh()

    def key_row(self, saved, owner=""):
        prompt = "Paste a Gemini API key" if owner == "gemini" else "Paste an API key"
        if (owner or self.settings.provider) == "anthropic":
            saved = bool(providers.saved_key("anthropic"))
            if not saved and os.getenv("ANTHROPIC_API_KEY", "").strip():
                prompt = "Using ANTHROPIC_API_KEY"
        secret = QLineEdit(placeholderText="Saved in your keychain" if saved else prompt)
        secret.setEchoMode(QLineEdit.Password)
        secret.setAccessibleName("API key")
        save = button(
            "Save", lambda: self.save_key(secret.text(), owner), role="soft", width=0, height=32
        )
        # Only the explicit Remove button should clear a saved key.
        save.setEnabled(False)
        secret.textChanged.connect(lambda text: save.setEnabled(bool(text.strip())))
        secret.returnPressed.connect(save.click)
        items = [field("API key"), secret, save]
        if saved:
            items.append(
                button(
                    "Remove", lambda: self.save_key("", owner), role="danger", width=0, height=32
                )
            )
        return row(*items, spacing=8)

    def model_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        chosen = self.settings.provider
        if chosen == "ollama" and self.ollama is None:
            self.ollama = ()
            background(self.find_local)
        layout.addWidget(label("Vision provider", "heading"))
        options = [(name, info["name"]) for name, info in PROVIDERS.items()]
        layout.addWidget(choices(options, chosen, self.choose))
        info = PROVIDERS[chosen]
        rows = []
        saved = bool(providers.key(chosen))
        if chosen == "openrouter":
            rows.append(
                row(
                    label("Connected" if saved else "Not connected", "good" if saved else "hint"),
                    None,
                    button(
                        "Sign in with OpenRouter",
                        self.sign_in,
                        role="soft" if saved else "primary",
                        width=0,
                        height=32,
                    ),
                )
            )
        if chosen == "custom":
            base = QLineEdit(self.settings.base, placeholderText="https://api.openai.com/v1")
            base.editingFinished.connect(lambda: self.setting("base", base.text().strip()))
            rows.append(row(field("Endpoint"), base, spacing=8))
        if chosen != "ollama":
            rows.append(self.key_row(saved))
        model = ModelPicker()
        model.setEditable(True)
        model.setMinimumContentsLength(12)
        model.setSizeAdjustPolicy(ModelPicker.AdjustToMinimumContentsLengthWithIcon)
        model.setAccessibleName("Model")
        options = list(info["models"])
        if chosen == "ollama" and self.ollama:
            options = sorted(set(options) | set(self.ollama))
        model.addItems(options)
        model.setCurrentText(self.settings.models.get(chosen, ""))
        model.lineEdit().setPlaceholderText("Model name")
        model.currentTextChanged.connect(self.model)
        model_row = row(field("Model"), model, spacing=8)
        model_row.setStretch(1, 1)
        rows.append(model_row)
        if chosen == "openrouter":
            hosts = QLineEdit(self.settings.hosts, placeholderText="Any host (default)")
            hosts.setToolTip("Limit requests to these OpenRouter hosts, comma separated.")
            hosts.editingFinished.connect(lambda: self.setting("hosts", hosts.text().strip()))
            rows.append(row(field("Hosts"), hosts, spacing=8))
        rows.append(
            row(
                label("Time to first command", "hint"),
                None,
                button("Test speed", self.test, role="soft", width=0, height=32),
            )
        )
        layout.addWidget(group(*rows))
        notes = {
            "openrouter": "Sign in or add a key to use vision models from OpenAI, Anthropic and Google. "
            "Requests use your OpenRouter credits.",
            "anthropic": "A saved Claude Console key takes priority over ANTHROPIC_API_KEY. API usage is billed separately from your subscription.",
            "gemini": "Use an API key from Google AI Studio. The same key runs live voice.",
            "custom": "Any endpoint that speaks the OpenAI chat format with image input: OpenAI, "
            "Groq, LM Studio, vLLM and similar. The key is optional for servers on this computer.",
            "ollama": "Ollama processes screenshots on this computer. Install Ollama, then run "
            "“ollama pull” for the model you pick. Expect seconds per look without a fast GPU."
            + (
                ""
                if self.ollama is None
                else "\nOllama is running."
                if self.ollama
                else "\nOllama is not running."
            ),
        }
        layout.addWidget(label(notes[chosen], "hint", True))
        if chosen != "ollama":
            layout.addWidget(
                label(
                    "This provider receives screenshots during requests. Glide stores keys in your system keychain.",
                    "small",
                    True,
                )
            )
        layout.addStretch()
        return content

    def choose(self, name):
        if name == "ollama":
            # Reselecting Ollama refreshes models pulled since the last discovery.
            self.ollama = None
        elif name == self.settings.provider:
            return
        self.setting("provider", name)
        self.preferences()

    def setting(self, name, value):
        setattr(self.settings, name, value)
        self.store()
        self.refresh()

    def model(self, name):
        self.settings.models[self.settings.provider] = name.strip()
        self.store()

    def save_key(self, value, owner=""):
        try:
            if value and len(value.strip()) < 8:
                raise Problem("That does not look like a key.")
            providers.store_key(owner or self.settings.provider, value.strip())
            if owner == "gemini" and value and not providers.ready(self.settings):
                self.settings.provider = "gemini"  # the same key gives live voice its hands
                self.store()
            self.connection_changed("Key saved in your keychain." if value else "Key removed.")
        except Problem as exc:
            self.window.say(str(exc), True)

    def sign_in(self):
        self.window.say("Finish signing in in your browser…")
        self.signing = Event()

        def work(stop):
            try:
                providers.sign_in(stop)
                self.connected.emit("Connected to OpenRouter.")
            except Problem as exc:
                self.report.emit(str(exc), True)
            except Exception:
                self.report.emit("Sign-in failed. Check your connection.", True)

        background(work, self.signing)

    def test(self):
        self.window.say("Asking the model…")
        settings = replace(self.settings, models=self.settings.models.copy(), guide=False)

        def work():
            frame = np.full((720, 1280, 3), 245, np.uint8)
            started = perf_counter()
            try:
                lines = providers.stream(
                    frame, 'Reply with exactly: done "ready"', [], [], settings, Event()
                )
                first = next(lines, None)
                took = perf_counter() - started
                lines.close()
                if first is None:
                    raise Problem("The model returned nothing.")
                self.report.emit(f"First command after {took * 1000:.0f} ms.", False)
            except Problem as exc:
                self.report.emit(str(exc), True)

        background(work)

    def voice_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        installed = voice.available()
        upgraded = installed and voice.upgraded()
        test = button("Test microphone", self.test_mic, role="soft", width=0, height=30)
        test.setEnabled(installed and not self.paused)
        layout.addLayout(row(label("On this computer", "heading"), None, test))
        wake = Switch("Listen for “Hey Milo”")
        wake.setChecked(self.settings.wake)
        wake.setEnabled(installed)
        wake.toggled.connect(self.wake)
        speak = Switch("Speak replies when I talk")
        speak.setChecked(self.settings.speak)
        speak.setEnabled(installed and sys.platform == "darwin")
        speak.toggled.connect(partial(self.setting, "speak"))
        extra = []
        if upgraded:
            if voice.has_parakeet():
                extra.append(
                    row(
                        label("Speech model"),
                        None,
                        choices(
                            [(False, "Whisper Tiny"), (True, "Parakeet v3")],
                            self.settings.parakeet,
                            self.select_speech,
                        ),
                    )
                )
            else:
                extra.append(
                    row(
                        label("Parakeet v3", ""),
                        None,
                        label("672 MB", "hint"),
                        button(
                            "Download and use",
                            lambda: self.download(True),
                            role="soft",
                            width=0,
                            height=32,
                        ),
                    )
                )
        layout.addWidget(
            group(
                row(
                    label("English voice pack", ""),
                    None,
                    label("Installed", "good")
                    if upgraded
                    else label("+106 MB" if installed else "179 MB", "hint"),
                    button(
                        "Repair" if upgraded else "Upgrade" if installed else "Download",
                        lambda: self.download(self.settings.parakeet and voice.has_parakeet()),
                        role="soft" if upgraded else "primary",
                        width=0,
                        height=32,
                    ),
                ),
                *extra,
                wake,
                speak,
            )
        )
        layout.addLayout(
            row(
                label("Toggle voice", "hint"),
                label(TALK_KEYS, "keycap"),
                None,
                label("Type", "hint"),
                label(TYPE_KEYS, "keycap"),
                spacing=8,
            )
        )
        option = "Option" if sys.platform == "darwin" else "Alt"
        layout.addWidget(
            label(
                f"Tap right {option} to start or stop listening. Wake mode listens locally for “Milo”, “Hey Milo” or “Hey Glide”. Say “Milo, stop” to cut a spoken reply short.",
                "hint",
                True,
            )
        )
        layout.addSpacing(6)
        layout.addWidget(label("Live voice", "heading"))
        saved = bool(providers.key("gemini"))
        live = Switch("Use Gemini Live when I talk")
        live.setChecked(self.settings.live and saved)
        live.setEnabled(saved)
        live.toggled.connect(partial(self.setting, "live"))
        model = QLineEdit(self.settings.live_model, placeholderText="gemini-live-1")
        model.editingFinished.connect(lambda: self.setting("live_model", model.text().strip()))
        layout.addWidget(
            group(
                live,
                self.key_row(saved, "gemini"),
                row(field("Model"), model, spacing=8),
            )
        )
        layout.addWidget(
            label(
                "Gemini Live sends audio and screenshots to Google. Your selected model handles actions. Get a key at aistudio.google.com.",
                "hint",
                True,
            )
        )
        layout.addWidget(
            label(
                f"Talk over Milo to interrupt. Tap the mic or press Esc twice to end the session. It ends automatically after {QUIET} seconds of quiet.",
                "small",
                True,
            )
        )
        layout.addStretch()
        return content

    def wake(self, value):
        self.setting("wake", value)
        self.reset_voice_turn()
        if value:
            self.listen()
        else:
            self.end_voice()

    def control_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        speeds = [(0, "Instant"), (0.12, "Swift"), (0.38, "Gentle")]
        approvals = [("risky", "Risky steps"), ("all", "Every step")]
        speed = row(
            label("Pointer speed"),
            None,
            choices(speeds, self.settings.speed, partial(self.setting, "speed")),
        )
        confirm = row(
            label("Ask before"),
            None,
            choices(approvals, self.settings.confirm, partial(self.setting, "confirm")),
        )
        guide = Switch("Guide me instead of clicking or typing")
        guide.setChecked(self.settings.guide)
        guide.toggled.connect(partial(self.setting, "guide"))
        layout.addWidget(group(speed, confirm, line(), guide))
        layout.addWidget(
            label(
                "Hover over a control on the main display and ask “What does this do?” "
                "Glide can point it out and explain. Turn on Guide me to prevent clicks and typing for every request.",
                "hint",
                True,
            )
        )
        layout.addWidget(
            label(
                "Glide asks before steps it recognizes as risky, like Send, Pay, Delete or Install. "
                "Enter passwords and payment details yourself.",
                "hint",
                True,
            )
        )
        rules = QLineEdit(self.settings.rules, maxLength=500)
        rules.setPlaceholderText("For example: always use Safari, reply in British English")
        rules.editingFinished.connect(lambda: self.setting("rules", rules.text().strip()))
        layout.addWidget(group(label("Standing instructions", ""), rules))
        keys = [
            ("Control + Option + Space", "Talk or stop (also tap right Option)"),
            ("Control + Option + Shift + Space", "Open or minimise text"),
            ("Esc twice", "Stop everything"),
            ("Move the mouse or type", "Take over from Glide"),
        ]
        if sys.platform != "darwin":
            keys = [(k.replace("Option", "Alt"), v.replace("Option", "Alt")) for k, v in keys]
        layout.addWidget(label("Shortcuts", "heading"))
        layout.addWidget(group(*[row(label(v), None, label(k, "keycap")) for k, v in keys]))
        if sys.platform == "darwin":
            layout.addWidget(
                button(
                    "Allow Screen Recording and Accessibility…",
                    self.access,
                    role="soft",
                    width=0,
                    height=34,
                )
            )
        layout.addStretch()
        return content

    def access(self):
        desktop.permissions(True)
        self.window.say("After changing Mac permissions, quit and reopen Glide.")

    def echo_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        layout.addWidget(
            label(
                "Teach Glide a routine, then run it by name. Echo finds targets after windows move "
                "and asks for fresh text each time.",
                "hint",
                True,
            )
        )
        try:
            library = load_library()
        except Problem as exc:
            layout.addWidget(label(str(exc), "error", True))
            library = {}
        recording = self.recording is not None
        rows = [
            row(
                label(
                    f"Recording   ·   {len(self.recording)} steps" if recording else "New Echo", ""
                ),
                None,
                button(
                    "Discard" if recording else "Start teaching",
                    self.teach,
                    role="soft" if recording else "primary",
                    width=0,
                    height=32,
                ),
            )
        ]
        if recording and self.recording:
            name = QLineEdit(self.draft, placeholderText="Name this Echo", maxLength=48)
            name.textChanged.connect(lambda text: setattr(self, "draft", text))
            save = button(
                "Save",
                lambda: self.save_echo(name.text(), self.recording),
                role="primary",
                width=0,
                height=32,
            )
            rows.append(row(name, save, spacing=8))
            rows.append(
                label(
                    "Saving keeps small grey crops of each target, which can include nearby text.",
                    "small",
                    True,
                )
            )
        layout.addWidget(group(*rows))
        if library:
            layout.addWidget(
                group(
                    *[
                        row(
                            label(name, "", True),
                            None,
                            label(f"{len(steps)} steps", "small"),
                            button("", partial(self.play, name), "play", tip="Run"),
                            button("", partial(self.delete_echo, name), "trash", tip="Delete"),
                        )
                        for name, steps in library.items()
                    ]
                )
            )
        layout.addStretch()
        return content

    def teach(self):
        self.recording = [] if self.recording is None else None
        self.draft = ""
        self.preferences()
        if self.recording is not None:
            self.window.say("Teaching. Ask Milo to do each step, then come back here to save.")

    def play(self, name):
        self.window.hide()
        self.start("Echo " + name)

    def save_echo(self, name, steps):
        try:
            data = load_library()
            name = name.strip()
            if not name or name.casefold() in {key.casefold() for key in data}:
                raise Problem("Give this Echo a unique name.")
            data[name] = steps
            save_library(data)
            self.recording = None
            self.preferences()
        except (OSError, Problem):
            self.window.say("Use a unique name and check local storage.", True)

    def delete_echo(self, name):
        try:
            data = load_library()
            data.pop(name, None)
            save_library(data)
            self.preferences()
        except (OSError, Problem):
            self.window.say("Could not remove this Echo.", True)

    def history_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        if not self.session:
            layout.addStretch()
            picture = label()
            picture.setPixmap(icon("clock", "#8e8e93").pixmap(44, 44))
            for item in [
                picture,
                label("No requests yet", "title"),
                label("Requests and replies stay here until you quit Glide.", "hint"),
            ]:
                item.setAlignment(Qt.AlignCenter)
                layout.addWidget(item)
            layout.addStretch()
        else:
            layout.addLayout(row(None, button("Clear", self.reset, "trash", "soft", 0, 32)))
        for turn in reversed(self.session):
            layout.addWidget(
                group(label(turn.request, "heading", True), label(turn.reply, "hint", True))
            )
        layout.addStretch()
        return content

    def reset(self):
        self.session.clear()
        self.preferences()

    # ---- voice ----------------------------------------------------------------------------

    def test_mic(self):
        if self.task or self.stream or self.installing or self.paused:
            self.window.say("Finish the current task or session and resume Glide to test speech.")
            return
        if self.mic_test:
            return
        model = "Parakeet v3" if self.settings.parakeet and voice.has_parakeet() else "Whisper Tiny"
        dialog = MicTest(self.window, model if voice.upgraded() else "Zipformer", self.bar.orb)
        dialog.finished.connect(self.finish_mic_test)
        self.mic_test = dialog
        self.reset_voice_turn()
        self.voice_turn = voice.TestTurn(self.test_result.emit)
        self.awake = True
        self.listen()
        dialog.open()
        desktop.unseen(dialog)

    def show_test_result(self, turn, words, clip):
        if self.mic_test and turn is self.voice_turn:
            self.mic_test.result_for_clip(words, clip)

    def finish_mic_test(self):
        self.mic_test.deleteLater()
        self.mic_test = None
        self.reset_voice_turn()
        if self.settings.wake and not self.paused:
            self.refresh()
        else:
            self.end_voice()

    def select_speech(self, parakeet):
        if self.installing:
            self.rebuild("voice")
            return
        if self.settings.parakeet != parakeet:
            self.settings.parakeet = parakeet
            self.store()
        self.recognizer = None
        if self.call:
            self.call.parakeet = parakeet
        if self.mic:
            self.end_voice()
        if self.settings.wake and not self.paused and not self.stream:
            self.listen()
        self.rebuild("voice")

    def download(self, parakeet=False):
        if self.installing:
            return
        self.window.say("Starting download…")
        self.installing = Event()
        background(self.fetch, self.installing, parakeet)

    def fetch(self, stop, parakeet):
        def update(message):
            self.transfer.emit(stop, message, False, False, parakeet)

        try:
            voice.install(update, stop, parakeet)
            self.transfer.emit(stop, "Voice pack installed.", True, False, parakeet)
        except Exception:
            self.transfer.emit(
                stop, "Download failed. Check your connection and storage.", True, True, parakeet
            )

    def progress(self, stop, text, done, error, parakeet):
        if self.installing is not stop:
            return
        if done:
            self.installing = None
            if not error:
                self.select_speech(parakeet)
        self.window.say(text, error)

    def show_voice(self):
        # Preserve a pending decision or an unfinished typed request.
        self.present_bar()
        if not self.task and not self.bar.edit.text():
            self.bar.say()
            self.bar.expand(False)
            desktop.restore(self.target)

    def reset_voice_turn(self):
        self.voice_turn = object()
        self.awake = False
        self.follow_until = 0.0
        self.follow_ups = []

    def expire_follow_ups(self):
        if self.follow_until and not self.task and monotonic() >= self.follow_until:
            if self.settings.wake:
                self.reset_voice_turn()
                self.refresh()
            else:
                self.end_voice()

    def microphone(self):
        """The mic button and both voice shortcuts toggle the same session."""
        if self.mic_test:
            self.mic_test.reject()
            return
        if self.paused:
            self.unpause()
        if self.stream:
            self.end_live()
            return
        if self.mic and self.listening:
            self.wake_preview_until = 0.0
            self.reset_voice_turn()
            if not self.settings.wake:
                self.end_voice()
            self.refresh()
            return
        self.target = desktop.foreground() or self.target
        if self.settings.live and providers.key("gemini"):
            self.go_live()
            return
        if not voice.available():
            self.open_page("voice")
            self.window.say("Download the voice pack or enable Gemini Live to talk.")
            return
        self.reset_voice_turn()
        self.awake = True
        self.show_voice()
        self.listen()
        if self.settings.provider == "anthropic":
            background(providers.warm, replace(self.settings))

    def listen(self):
        if not self.mic:
            self.mic = Event()
            background(self.audio, self.mic)
        self.refresh()

    def audio(self, stop):
        def emit(turn, text, final):
            self.voice_update.emit(stop, turn, text, final)

        try:
            models = self.recognizer
            if models is None:
                models = voice.load(self.settings.parakeet and voice.has_parakeet())
                if not stop.is_set() and stop is self.mic:
                    self.recognizer = models
            if not stop.is_set():

                def meter(value):
                    if self.listening:
                        self.volume.emit(stop, value)

                voice.listen(models, emit, meter, stop, lambda: self.voice_turn)
        except Exception:
            emit(None, "", True)

    def end_voice(self):
        if self.mic:
            self.mic.set()
            self.mic = None
        self.reset_voice_turn()
        self.refresh()

    def level(self, stop, value):
        if stop is self.mic and self.listening:
            self.mic_sample(value)

    def mic_sample(self, value):
        # A connected service is not proof the microphone is producing samples.
        # Digital zero over a sustained period can also indicate a muted device.
        if value > 0:
            self.mic_deadline = monotonic() + 2
            self.bar.voice_status("Listening")
            if self.mic_test:
                self.mic_test.status.setText("Listening…")
        self.bar.orb.level = value

    preopened = None

    def preopen(self, command):
        """Open the named app while the rest of "open X and ..." is still being spoken."""
        match = PREOPEN.match(command.strip())
        if not match or self.task or self.pending or self.on_call or self.settings.guide:
            return
        if self.settings.confirm == "all":
            return
        action = launch_command(f"open {match[1]}", spoken=True)
        if (
            not action
            or action.kind != "open"
            or action.review(direct=True)
            or action.text == self.preopened
        ):
            return
        self.preopened = action.text
        background(self.open_early, action.text)

    def open_early(self, name):
        try:
            desktop.open_app(name)
        except Exception:
            # The task itself reports a failed launch once the request is final.
            pass

    def speech(self, stop, turn, text, final):
        self.expire_follow_ups()
        if stop is not self.mic or (turn is not None and turn is not self.voice_turn):
            return
        if not text:
            if self.mic_test:
                self.mic_test.reject()
            self.end_voice()
            self.bar.say("Check microphone access and the voice pack.", True)
            return
        if self.mic_test:
            if final:
                self.mic_test.result_for_clip(text, None)
            return
        if self.mouth.busy():
            # The microphone hears Milo's own reply. Only "Milo …" or a bare stop cuts in.
            asked = voice.wake(text)
            if (text if asked is None else asked).casefold().strip(" ,.!?") in STOP_WORDS:
                if final:
                    self.stop()
                else:
                    self.mouth.hush()
                return
            if asked is None or self.mouth.echo(text):
                return
            self.mouth.hush()
        # Only a fresh local microphone turn can approve the displayed step.
        # Never interpret a late or misheard approval as another desktop request.
        command = voice.wake(text)
        answer = voice.approval_reply(command if command is not None else text)
        if answer and self.pending and self.pending.kind == "approve":
            if final and turn is self.voice_turn and self.pending.voice_code and not self.on_call:
                if answer == "allow":
                    self.approve()
                else:
                    self.cancel()
            return
        addressed = command is not None or self.awake or self.follow_until
        words = (command or text).casefold().rstrip(".!?")
        # A short stop after Milo can clip at the speech boundary. Only accept
        # the fragment at the end of an addressed utterance, never mid-word.
        awaiting_reply = bool(self.session and self.session[-1].awaiting_reply)
        clipped_stop = (
            final
            and self.follow_until
            and not awaiting_reply
            and not self.pending
            and (command is not None or self.awake)
            and words in ("st", "sto")
        )
        stop_request = words.removeprefix("please ").removesuffix(" please").strip(" ,")
        if addressed and (stop_request in STOP_WORDS or clipped_stop) and (final or self.task):
            self.stop()
            return
        if self.pending and self.pending.kind != "input":
            return
        if not (self.awake or self.follow_until):
            # Wake mode: ignore everything that does not start with the phrase.
            if not final:
                if command is not None and not self.task:
                    self.preopen(command)
                    self.wake_preview_until = monotonic() + 2.2
                    if not self.bar.voice_label.text():
                        self.refresh()
                    self.bar.voice_status("Listening")
                return
            if self.wake_preview_until:
                self.wake_preview_until = 0.0
                self.refresh()
            if command is None:
                return
            if self.settings.live and providers.key("gemini"):
                # The wake phrase is heard on this computer; only what follows goes to Google.
                self.go_live(command)
                return
        if not final:
            if command is not None or self.awake:
                self.preopen(command if command is not None else text)
            return
        if (
            self.follow_until
            and words in ("yeah", "uh", "um")
            and not self.pending
            and not awaiting_reply
        ):
            return
        if command == "":
            self.show_voice()
            self.voice_turn = object()
            self.awake = True
            self.follow_until = monotonic() + QUIET
            self.refresh()
            return
        if command is not None:
            text = command
        elif not self.awake:
            # Check for a command locally before dispatching unaddressed speech.
            if self.on_call or self.pending or not voice_follow_up(text, awaiting_reply):
                return
            if self.task:
                if self.task.spoken and not getattr(self.task, "phone", None):
                    self.follow_ups.append(text)
                return
        self.awake = False
        self.follow_until = monotonic() + QUIET
        if self.pending:
            self.pending.value = text
            self.approve()
        else:
            self.start(text, spoken=True)


PREOPEN = re.compile(r"(?:please )?(?:open|launch|start) (.{2,40}?),? (?:and|then)\b", re.I)


def main():
    served = sys.argv[1:2] == ["mcp"]
    if served:
        # stdout carries the protocol; anything else printed must not land in it.
        from .mcp import Server, wires

        source, wire = wires()
        sys.stdout = sys.stderr
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Glide")
    app.setWindowIcon(QIcon(brand(128)))
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    if sys.platform != "darwin":
        font = QFont()
        font.setFamilies(["Segoe UI", "Inter", "DejaVu Sans"])
        app.setFont(font)
    app.setStyleSheet(STYLE)
    controller = Controller(served)
    if served:
        server = Server(
            controller.agent.emit,
            controller.stop_all.emit,
            lambda: providers.ready(controller.settings),
            source,
            wire,
        )

        def listen():
            server.serve()
            # The agent closed the connection.
            QMetaObject.invokeMethod(app, "quit", Qt.QueuedConnection)

        background(listen)
    app.aboutToQuit.connect(controller.stop)
    app.aboutToQuit.connect(controller.hang)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
