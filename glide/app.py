"""Glide desktop entry point. Widgets and focus changes stay on Qt's main thread."""

from dataclasses import asdict, replace
from functools import partial
import json
import os
import sys
from threading import Event, Thread
from time import monotonic, perf_counter

import numpy as np
from PySide6.QtCore import QMetaObject, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QMenu,
    QSystemTrayIcon,
    QWidget,
)

from . import desktop, health, providers, voice
from .actions import POINTER, Problem
from .art import Overlay, brand, code
from .call import Call, tunnel_ready
from .echo import DATA, load_library, save_library, write_local
from .engine import Run, Settings
from .live import Session
from .mcp import Job
from .providers import PROVIDERS
from .widgets import Bar, Window, STYLE, button, group, label, row, row_widget, stack

CONFIG = DATA / "preferences.json"
PAGES = ("home", "model", "voice", "control", "echo", "call", "history")
STOP_WORDS = ("stop", "cancel", "stop glide")
QUIET = 45  # seconds a live voice session stays open with nobody talking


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
        settings = replace(settings, **saved)
        if (
            settings.provider in PROVIDERS
            and settings.speed in (0, 0.12, 0.38)
            and settings.confirm in ("risky", "all")
            and all(type(v) is str for v in (settings.rules, settings.base, settings.hosts))
            and type(settings.guide) is bool
            and type(settings.wake) is bool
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
    voice_update = Signal(object, str, bool)
    volume = Signal(object, float)
    report = Signal(str, bool)
    transfer = Signal(object, str, bool, bool)
    remote = Signal(str, str)
    agent = Signal(object)
    spoken = Signal(object, str, object)
    checked = Signal(object)

    def __init__(self, served=False):
        super().__init__()
        self.settings = read_settings()
        self.agent.connect(self.serve)
        self.spoken.connect(self.on_live)
        self.checked.connect(self.surveyed)
        self.stream = None
        self.calls = []  # live tool calls waiting for the one before them
        self.heard_at = 0.0
        self.first = ""
        self.paused = False
        self.checks = None
        self.session = []
        self.draft = ""
        self.recording = None
        self.task = self.pending = self.listener = None
        self.mic = self.recognizer = self.installing = None
        self.awake = self.once = False
        self.ollama = None
        self.call = None
        self.on_call = False
        self.step = 0
        self.target = desktop.foreground()
        self.device = None
        self.bar = Bar(self)
        self.window = Window(self)
        # Settings changed on another tab must not leave Home showing how things were.
        self.window.tabs.currentChanged.connect(lambda index: index or self.survey())
        self.overlay = Overlay()
        self.notice.connect(self.handle)
        self.done.connect(self.finish)
        self.show_bar.connect(self.toggle)
        self.stop_all.connect(self.stop)
        self.talk.connect(self.microphone)
        self.voice_update.connect(self.speech)
        self.volume.connect(self.level)
        self.report.connect(self.reported)
        self.transfer.connect(self.progress)
        self.remote.connect(self.phoned)
        self.bar.changed.connect(self.mirror)
        self.focus_timer = QTimer(self, interval=110)
        self.focus_timer.timeout.connect(self.track)
        self.focus_timer.start()
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(QIcon(brand(64)))
            menu = QMenu()
            menu.addAction("Open Glide", self.summon)
            menu.addAction("Glide Home…", self.preferences)
            menu.addSeparator()
            menu.addAction("Quit Glide", self.quit)
            self.tray.setContextMenu(menu)
            self.tray.setToolTip("Glide")
            self.tray.show()
        self.bar.show()
        desktop.pin(self.bar)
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
            self.summon()
            self.bar.say("Choose a model to get started.", approve="")
            self.preferences()
        elif not all(desktop.permissions()):
            self.summon()
            self.bar.say("Glide needs Screen Recording and Accessibility. Open Settings to allow.")
        if self.settings.wake and voice.available():
            self.listen()

    # ---- pill -----------------------------------------------------------------------------

    def track(self):
        self.target = desktop.foreground() or self.target
        if self.call and self.call.live() != self.on_call:
            self.on_call = not self.on_call
            if self.tray:
                self.tray.setToolTip("Glide   ·   phone connected" if self.on_call else "Glide")
            if self.on_call and not self.task and self.bar.bubble.isHidden():
                self.bar.say("Your phone is connected to Glide.")
            self.rebuild()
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
        if task and not task.device.writing and self.pending is None:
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
        self.bar.expand()
        self.bar.show()
        self.bar.raise_()
        self.bar.activateWindow()
        self.bar.edit.setFocus()
        # Open the connection now so the first look does not pay for it.
        background(providers.warm, replace(self.settings))

    def cancel(self):
        self.overlay.hide()
        if self.task:
            self.task.stop.set()
            if self.task.job:
                self.task.job.settle("Stopped by the user or by a newer request.", True)
            self.task = None
            self.bar.say("Stopped.")
            # Stopping a live step also drops the ones queued behind it.
            calls, self.calls = self.calls, []
            for call in calls if self.stream else ():
                background(self.stream.answer, call[0], "Stopped by the user.", True)
        self.pending = None
        self.refresh()

    def stop(self):
        self.cancel()
        if self.stream:
            self.end_live()
        if self.settings.wake:
            self.awake = self.once = False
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
        self.rebuild()

    def unpause(self):
        self.paused = False
        self.bar.show()
        if self.settings.wake and voice.available():
            self.listen()
        self.rebuild()

    def refresh(self):
        self.bar.working(
            bool(self.task), bool(self.stream or (self.mic and (self.awake or self.once)))
        )
        self.placeholder()

    def placeholder(self, text=""):
        self.bar.edit.setPlaceholderText(
            text
            or (
                "Listening…"
                if self.stream or (self.mic and (self.awake or self.once))
                else "Show me how to…"
                if self.settings.guide
                else "Control computer"
            )
        )
        self.mirror()

    def submit(self):
        prompt = self.bar.edit.text().strip()
        if not prompt:
            self.bar.edit.setFocus()
            return
        self.bar.edit.clear()
        self.ask(prompt)

    def ask(self, prompt):
        if self.pending and self.pending.kind == "input":
            self.pending.value = prompt
            self.approve()
            return
        if self.stream and prompt.casefold() not in STOP_WORDS:
            # Typed words join the conversation the live model is already in.
            self.heard_at = monotonic()
            self.placeholder(prompt)
            if self.stream.ready:
                background(self.stream.text, prompt)
            else:
                self.first = f"{self.first} {prompt}".strip()  # sent once connected
            return
        self.start(prompt)

    # ---- running a request ----------------------------------------------------------------

    def serve(self, job):
        """A coding agent or the live model asked for something. Runs on the main thread."""
        self.window.hide()
        before = self.task
        self.start(job.prompt, script=job.script)
        if self.task and self.task is not before:
            self.task.job = job
        else:
            job.settle(self.bar.text.text() or "Could not start.", True)

    def start(self, prompt, routine=None, script=None):
        started = monotonic()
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
            self.session.append(
                (self.task.prompt, "User changed direction", seen_by(self.task.settings))
            )
        self.cancel()
        self.bar.say()
        self.target = desktop.foreground() or self.target
        if self.device is None:
            try:
                self.device = desktop.Desktop()
            except Exception:
                self.bar.say("Could not reach the mouse and keyboard. Check OS permissions.", True)
                return
        # Only the orb stays up during a run, so the bar never covers what Glide must click.
        self.bar.expand(False)
        desktop.restore(self.target)
        task = Run(
            self.device,
            replace(self.settings),
            lambda e: self.notice.emit(task, e),
            # Earlier requests are only repeated to the provider that already saw them.
            [{"request": q, "reply": a} for q, a, p in self.session if p == seen_by(self.settings)][
                -3:
            ],
            self.recording is not None,
        )
        task.prompt = prompt
        task.target = self.target
        task.started = started
        self.task = task
        self.refresh()
        self.placeholder(prompt)
        QTimer.singleShot(
            80 if sys.platform in ("darwin", "win32") else 0,
            partial(self.launch, task, routine, script),
        )

    def launch(self, task, routine, script=None):
        if self.task is not task:
            return
        if task.target and not task.settings.guide and desktop.foreground() != task.target:
            self.finish(task, "Couldn’t focus the last app. Click it, then ask again.", True)
            return
        task.target = desktop.foreground()
        background(self.run, task, routine, script)

    def run(self, task, routine, script=None):
        try:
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
        if event.kind == "clear":
            self.overlay.hide()
        elif event.kind == "mark":
            self.overlay.mark(event.action)
            self.bar.raise_()
        elif event.kind in ("status", "acted"):
            self.placeholder(event.message + "…" if event.kind == "status" else event.message)
        elif event.kind == "say":
            self.placeholder(event.message)
        elif event.kind == "input":
            self.pending = event
            self.bar.say("Echo needs the text for this step. Type it and press Return.")
            self.bar.activateWindow()
            self.bar.edit.setFocus()
            return
        else:
            if event.kind == "approve" and event.action.kind in POINTER:
                self.overlay.mark(event.action, True)
                self.bar.raise_()
            self.pending = event
            self.step += 1
            self.bar.say(
                event.message + ("?" if event.kind == "approve" else ""),
                approve="Next step" if event.kind == "next" else "Approve",
            )
            return
        event.ready.set()

    def approve(self):
        if not self.pending or not self.task:
            return
        event = self.pending
        self.overlay.hide()
        self.bar.say()
        self.bar.expand(False)
        if event.kind != "next":
            desktop.restore(self.task.target)
        QTimer.singleShot(85, partial(self.resume, self.task, event))

    def resume(self, task, event):
        if self.task is not task or event is not self.pending:
            return
        if event.kind != "next" and task.target and desktop.foreground() != task.target:
            self.cancel()
            self.bar.say("The active app changed. Try again.", True)
            return
        self.pending = None
        event.ready.set()

    def finish(self, task, message, error):
        if self.task is not task:
            return
        self.task = self.pending = None
        if task.job:
            task.job.settle(message, error)
        if error:
            self.overlay.hide()
        elif self.recording is not None:
            self.recording.extend(task.steps)
            self.rebuild()
        if not (task.job and task.job.script):
            self.session = (self.session + [(task.prompt, message, seen_by(task.settings))])[-30:]
        seconds = monotonic() - task.started
        took = f"{seconds * 1000:.0f} ms" if seconds < 1 else f"{seconds:.1f} s"
        if task.count:
            took += f"   ·   {task.count} action{'s' if task.count > 1 else ''}"
        self.bar.say(message, error, "" if error else took)
        self.refresh()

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
        background(session.run)
        self.bar.expand()
        self.refresh()
        self.placeholder("Connecting…")

    def end_live(self):
        session, self.stream = self.stream, None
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
            self.bar.orb.level = value
            return
        if kind in ("heard", "said", "act"):
            self.heard_at = monotonic()
        if kind == "ready":
            self.placeholder("Listening…")
            if self.first:
                background(session.text, self.first)
                self.first = ""
        elif kind == "heard":
            self.placeholder(value)
        elif kind == "said" and not self.task or kind == "notice":
            self.bar.say(value)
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
        shown = not bar.bubble.isHidden()
        waiting = bool(self.pending and self.pending.kind != "input")
        self.call.tell(
            busy=bool(self.task),
            status=bar.edit.placeholderText() if self.task else "",
            text=bar.text.text() if shown else "",
            error=shown and bar.text.objectName() == "error",
            meta=bar.meta.text() if shown else "",
            approve=bar.accept.text() if shown and waiting else "",
            step=self.step,
        )

    def phoned(self, kind, text):
        """A paired phone asked for something. Runs on the main thread."""
        if not self.call:
            return
        if kind == "ready":
            self.rebuild()
        elif kind == "ask":
            # Settings would sit in front of the app Glide has to work in.
            self.window.hide()
            self.ask(text)
        elif kind == "approve":
            # Only the step the phone was showing; a newer one has to be seen first.
            if text == str(self.step):
                self.approve()
        elif kind == "stop":
            self.cancel()

    def dial(self, anywhere):
        self.hang()
        try:
            self.call = Call(self.remote.emit, anywhere)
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
                    "Call Glide from your phone: ask by voice or text, watch this screen live, "
                    "and approve risky steps from wherever you are. Nothing to install on the "
                    "phone; it opens as a web page.",
                    "hint",
                    True,
                )
            )

            def choice(title, hint, anywhere, role):
                words = QWidget()
                lines = stack(words, 0, 0, 2)
                lines.addWidget(label(title, ""))
                lines.addWidget(label(hint, "small", True))
                go = button("Turn on", partial(self.dial, anywhere), role=role, width=0, height=32)
                return row(words, go), go

            ready = bool(tunnel_ready())
            far, go = choice(
                "From anywhere",
                "Encrypted, through a Cloudflare tunnel. Voice and text."
                if ready
                else "Needs cloudflared. Install it, then reopen Settings.",
                True,
                "primary" if ready else "soft",
            )
            go.setEnabled(ready)
            near, _ = choice(
                "On this network",
                "Not encrypted, so only for a network you trust. Text only.",
                False,
                "soft",
            )
            layout.addWidget(group(far, near))
        else:
            link = call.invite()
            if link:
                picture = QLabel()
                picture.setPixmap(code(link))
                picture.setAlignment(Qt.AlignCenter)
                state = (
                    label("A phone is connected", "good")
                    if self.on_call
                    else label("Scan with your phone's camera", "hint")
                )
                state.setAlignment(Qt.AlignCenter)
                layout.addWidget(group(picture, state))
            else:
                layout.addWidget(group(label(call.problem or "Getting an address…", "hint", True)))
            paired = len(call.known)
            layout.addWidget(
                group(
                    row(
                        label(
                            "No phone paired yet"
                            if not paired
                            else f"{paired} phone{'s' if paired > 1 else ''} paired",
                            "",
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
                    "Each code pairs one phone, then changes. A paired phone can see this screen "
                    "and ask Glide to act on it, so pair only your own. "
                    + (
                        "The screen travels through Cloudflare's network to reach your phone. "
                        if call.anywhere
                        else ""
                    )
                    + "Calls stop when Glide quits, and this computer must be awake and unlocked.",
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
        if opening or self.checks is None:
            self.survey()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def pages(self):
        self.window.fill(
            [
                ("Home", self.home_page()),
                ("Model", self.model_page()),
                ("Voice", self.voice_page()),
                ("Control", self.control_page()),
                ("Echo", self.echo_page()),
                ("Call", self.call_page()),
                ("History", self.history_page()),
            ]
        )
        if self.ollama is None:
            background(self.find_local)

    def survey(self, probe=True):
        calling = "phone" if self.on_call else "on" if self.call else "off"
        settings, shortcuts = replace(self.settings), bool(self.listener)
        background(lambda: self.checked.emit(health.survey(settings, shortcuts, calling, probe)))

    def surveyed(self, checks):
        self.checks = checks
        self.rebuild()

    def recheck(self):
        self.checks = None
        self.rebuild()
        self.survey()

    def open_page(self, name):
        self.preferences()
        self.window.tabs.setCurrentIndex(PAGES.index(name))

    def home_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        mark = QLabel()
        mark.setPixmap(brand(44))
        state = (
            "Paused. Glide is not listening or watching."
            if self.paused
            else "On a live voice session."
            if self.stream
            else "Running. Open it from the top of your screen."
        )
        words = QWidget()
        text = stack(words, 0, 0, 2)
        text.addWidget(label("Glide", "title"))
        text.addWidget(label(state, "hint"))
        layout.addWidget(
            group(
                row(
                    mark,
                    words,
                    None,
                    button(
                        "Resume" if self.paused else "Pause",
                        self.unpause if self.paused else self.pause,
                        role="primary" if self.paused else "soft",
                        width=0,
                        height=34,
                    ),
                    button("Quit", self.quit, role="danger", width=0, height=34),
                    spacing=12,
                )
            )
        )
        checks = self.checks
        layout.addWidget(
            row_widget(
                label("Checking…" if checks is None else health.summary(checks), "heading"),
                None,
                button("Check again", self.recheck, role="soft", width=0, height=30),
            )
        )
        rows = []
        for check in checks or ():
            items = [
                label("●", check.state + "-dot"),
                label(check.name, "name"),
                label(check.detail, "hint", True),
            ]
            items[1].setFixedWidth(132)
            if check.fix:
                call = self.access if check.go == "access" else partial(self.open_page, check.go)
                items.append(button(check.fix, call, role="soft", width=0, height=28))
            line = row(*items, spacing=10)
            line.setStretch(2, 1)
            rows.append(line)
        if rows:
            layout.addWidget(group(*rows))
        layout.addWidget(
            label(
                "Each line was tried just now: a real screen capture, a request to your model "
                "provider, the microphone your system reports. Closing this window leaves Glide "
                "running.",
                "small",
                True,
            )
        )
        layout.addStretch()
        return content

    def rebuild(self):
        """Refresh an open Settings window in place, without taking focus from the app in use."""
        if self.window.isVisible():
            self.pages()

    def find_local(self):
        self.ollama = providers.local_models() or ()
        self.report.emit("", False)

    def reported(self, message, error):
        self.rebuild()
        self.window.say(message, error)
        self.refresh()

    def model_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        chosen = self.settings.provider
        pick = row(spacing=6)
        for name, info in PROVIDERS.items():
            pick.addWidget(
                button(
                    info["name"],
                    partial(self.choose, name),
                    role="chosen" if name == chosen else "soft",
                    width=0,
                    height=34,
                )
            )
        layout.addLayout(pick)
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
            rows.append(row(label("Endpoint", "hint"), base, spacing=12))
        if chosen != "ollama":
            secret = QLineEdit(
                placeholderText="Saved in your keychain" if saved else "Paste an API key"
            )
            secret.setEchoMode(QLineEdit.Password)
            save = button(
                "Save", lambda: self.save_key(secret.text()), role="soft", width=0, height=32
            )
            secret.returnPressed.connect(save.click)
            items = [label("API key", "hint"), secret, save]
            if saved:
                items.append(
                    button("Remove", lambda: self.save_key(""), role="danger", width=0, height=32)
                )
            rows.append(row(*items, spacing=8))
        model = QComboBox()
        model.setEditable(True)
        options = list(info["models"])
        if chosen == "ollama" and self.ollama:
            options = sorted(set(options) | set(self.ollama))
        model.addItems(options)
        model.setCurrentText(self.settings.models.get(chosen, ""))
        model.lineEdit().setPlaceholderText("Model name")
        model.currentTextChanged.connect(self.model)
        rows.append(row(label("Model", "hint"), model, spacing=12))
        if chosen == "openrouter":
            hosts = QLineEdit(self.settings.hosts, placeholderText="Any host (default)")
            hosts.setToolTip("Limit requests to these OpenRouter hosts, comma separated.")
            hosts.editingFinished.connect(lambda: self.setting("hosts", hosts.text().strip()))
            rows.append(row(label("Hosts", "hint"), hosts, spacing=12))
        rows.append(
            row(
                label("", "hint"),
                None,
                button("Test speed", self.test, role="soft", width=0, height=32),
            )
        )
        layout.addWidget(group(*rows))
        notes = {
            "openrouter": "One sign-in or key reaches fast vision models from OpenAI, Anthropic, "
            "Google and others. Usage is billed to your OpenRouter credits.",
            "anthropic": "Use an API key from the Claude Console. Anthropic does not let other "
            "apps use a Claude subscription sign-in, so Glide does not offer one.",
            "gemini": "Use an API key from Google AI Studio. The same key runs live voice.",
            "custom": "Any endpoint that speaks the OpenAI chat format with image input: OpenAI, "
            "Groq, LM Studio, vLLM and similar. The key is optional for servers on this computer.",
            "ollama": "Runs on this computer, so nothing leaves it. Install Ollama, then run "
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
                    "While a request runs, screenshots go to this provider. Keys are kept in the "
                    "system keychain, never in Glide’s files.",
                    "small",
                    True,
                )
            )
        layout.addStretch()
        return content

    def choose(self, name):
        if name == "ollama":
            self.ollama = None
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
            self.reported("Key saved in your keychain." if value else "Key removed.", False)
        except Problem as exc:
            self.window.say(str(exc), True)

    def sign_in(self):
        self.window.say("Finish signing in in your browser…")
        self.signing = Event()

        def work(stop):
            try:
                providers.sign_in(stop)
                self.report.emit("Connected to OpenRouter.", False)
            except Problem as exc:
                self.report.emit(str(exc), True)
            except Exception:
                self.report.emit("Sign-in failed. Check your connection.", True)

        background(work, self.signing)

    def test(self):
        self.window.say("Asking the model…")
        settings = replace(self.settings, guide=False)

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
        wake = QCheckBox("Listen for “Hey Glide”")
        wake.setChecked(self.settings.wake)
        wake.setEnabled(installed)
        wake.toggled.connect(self.wake)
        layout.addWidget(
            group(
                row(
                    label("English voice pack", ""),
                    None,
                    label("Installed", "good") if installed else label("74 MB", "hint"),
                    button(
                        "Repair" if installed else "Download",
                        self.download,
                        role="soft" if installed else "primary",
                        width=0,
                        height=32,
                    ),
                ),
                wake,
            )
        )
        saved = bool(providers.key("gemini"))
        live = QCheckBox("Use Gemini Live when I talk")
        live.setChecked(self.settings.live and saved)
        live.setEnabled(saved)
        live.toggled.connect(partial(self.setting, "live"))
        secret = QLineEdit(
            placeholderText="Saved in your keychain" if saved else "Paste a Gemini API key"
        )
        secret.setEchoMode(QLineEdit.Password)
        save = button(
            "Save", lambda: self.save_key(secret.text(), "gemini"), role="soft", width=0, height=32
        )
        secret.returnPressed.connect(save.click)
        items = [label("API key", "hint"), secret, save]
        if saved:
            items.append(
                button(
                    "Remove",
                    lambda: self.save_key("", "gemini"),
                    role="danger",
                    width=0,
                    height=32,
                )
            )
        model = QLineEdit(self.settings.live_model, placeholderText="gemini-live-1")
        model.editingFinished.connect(lambda: self.setting("live_model", model.text().strip()))
        layout.addWidget(
            group(
                label("Live voice", "heading"),
                live,
                row(*items, spacing=8),
                row(label("Model", "hint"), model, spacing=12),
            )
        )
        layout.addWidget(
            label(
                "Live voice keeps one connection open to Google, which hears you and sees your "
                "screen as you talk, so Glide answers out loud within a second and hands what "
                "you ask for to the model on the Model tab. Talk over it to interrupt. While it is on, your microphone audio and "
                "screenshots go to Google; it ends when you tap the microphone again, press Esc "
                f"twice, or after {QUIET} seconds of quiet. Get a key at aistudio.google.com.",
                "hint",
                True,
            )
        )
        layout.addWidget(
            label(
                "Without live voice, speech is recognised on this computer and no audio is sent "
                "anywhere. With the "
                "wake phrase on, the microphone stays open and only words after “Hey Glide” are "
                "used. Without it, tap the right Option key or the microphone to talk.",
                "hint",
                True,
            )
        )
        layout.addStretch()
        return content

    def wake(self, value):
        self.setting("wake", value)
        self.awake = self.once = False
        if value:
            self.listen()
        else:
            self.end_voice()

    def control_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        speed = row(label("Pointer", ""), None)
        for text, value in [("Instant", 0), ("Swift", 0.12), ("Gentle", 0.38)]:
            speed.addWidget(
                button(
                    text,
                    partial(self.option, "speed", value),
                    role="chosen" if value == self.settings.speed else "soft",
                    width=0,
                    height=32,
                )
            )
        confirm = row(label("Ask before", ""), None)
        for text, value in [("Risky steps", "risky"), ("Every step", "all")]:
            confirm.addWidget(
                button(
                    text,
                    partial(self.option, "confirm", value),
                    role="chosen" if value == self.settings.confirm else "soft",
                    width=0,
                    height=32,
                )
            )
        guide = QCheckBox("Guide me instead: point and explain, never click or type")
        guide.setChecked(self.settings.guide)
        guide.toggled.connect(partial(self.setting, "guide"))
        layout.addWidget(group(speed, confirm, guide))
        layout.addWidget(
            label(
                "Risky steps are clicks on things like Send, Pay, Delete or Install. Glide never "
                "types passwords or payment details; it hands those to you.",
                "hint",
                True,
            )
        )
        rules = QLineEdit(self.settings.rules, maxLength=500)
        rules.setPlaceholderText("For example: always use Safari, reply in British English")
        rules.editingFinished.connect(lambda: self.setting("rules", rules.text().strip()))
        layout.addWidget(group(label("Standing instructions", ""), rules))
        keys = [
            ("Control + Option + Space", "Open or minimise Glide"),
            ("Tap right Option", "Start or stop talking"),
            ("Esc twice", "Stop everything"),
            ("Move the mouse or type", "Take over from Glide"),
        ]
        if sys.platform != "darwin":
            keys = [(k.replace("Option", "Alt"), v) for k, v in keys]
        layout.addWidget(group(*[row(label(k, ""), None, label(v, "hint")) for k, v in keys]))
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

    def option(self, name, value):
        self.setting(name, value)
        self.preferences()

    def access(self):
        desktop.permissions(True)
        self.window.say("After changing Mac permissions, quit and reopen Glide.")

    def echo_page(self):
        content = QWidget()
        layout = stack(content, 4, 8, 12)
        layout.addWidget(
            label(
                "Teach Glide a routine once and replay it by name. Echo finds each target again "
                "after windows move, and asks for new text every time instead of saving yours.",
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
                    role="soft",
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
            self.window.say("Teaching. Ask Glide to do each step, then come back here to save.")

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
            layout.addWidget(label("Requests and replies appear here until you quit.", "hint"))
        else:
            layout.addLayout(row(None, button("Clear", self.reset, "trash", "soft", 0, 32)))
        for prompt, answer, _ in reversed(self.session):
            layout.addWidget(group(label(prompt, "", True), label(answer, "hint", True)))
        layout.addStretch()
        return content

    def reset(self):
        self.session.clear()
        self.preferences()

    # ---- voice ----------------------------------------------------------------------------

    def download(self):
        if self.installing:
            return
        self.window.say("Starting download…")
        self.installing = Event()
        background(self.fetch, self.installing)

    def fetch(self, stop):
        try:
            voice.install(lambda m: self.transfer.emit(stop, m, False, False), stop)
            self.transfer.emit(stop, "Voice pack installed.", True, False)
        except Exception:
            self.transfer.emit(
                stop, "Download failed. Check your connection and storage.", True, True
            )

    def progress(self, stop, text, done, error):
        if self.installing is not stop:
            return
        if done:
            self.installing = None
            self.rebuild()
        self.window.say(text, error)

    def microphone(self):
        """The mic button and the right Option tap: talk until toggled off."""
        if self.paused:
            self.unpause()
        if self.stream:
            self.end_live()
            return
        if self.settings.live and providers.key("gemini"):
            self.go_live()
            return
        if self.mic and (self.awake or self.once):
            self.awake = self.once = False
            if not self.settings.wake:
                self.end_voice()
            self.refresh()
            return
        if not voice.available():
            self.open_page("voice")
            self.window.say("Download the voice pack to talk to Glide.")
            return
        self.awake = True
        self.bar.expand()
        self.listen()

    def listen(self):
        if not self.mic:
            self.mic = Event()
            background(self.audio, self.mic)
        self.refresh()

    def audio(self, stop):
        def emit(text, final):
            self.voice_update.emit(stop, text, final)

        try:
            if self.recognizer is None:
                self.recognizer = voice.load()
            if not stop.is_set():
                voice.listen(self.recognizer, emit, lambda v: self.volume.emit(stop, v), stop)
        except Exception:
            emit("", True)

    def end_voice(self):
        if self.mic:
            self.mic.set()
            self.mic = None
        self.awake = self.once = False
        self.refresh()

    def level(self, stop, value):
        if stop is self.mic and (self.awake or self.once):
            self.bar.orb.level = value

    def speech(self, stop, text, final):
        if stop is not self.mic:
            return
        if not text:
            self.end_voice()
            self.bar.say("Check microphone access and the voice pack.", True)
            return
        if not (self.awake or self.once):
            # Wake mode: ignore everything that does not start with the phrase.
            command = voice.wake(text)
            if command is None:
                return
            self.bar.expand()
            self.placeholder(command or "Listening…")
            if not final:
                return
            if self.settings.live and providers.key("gemini"):
                # The wake phrase is heard on this computer; only what follows goes to Google.
                self.go_live(command)
                return
            if not command:
                self.once = True
                self.refresh()
                return
            text = command
        if text in STOP_WORDS and (final or self.task):
            self.stop()
        elif final:
            self.once = False
            if self.pending and self.pending.kind == "input":
                self.pending.value = text
                self.approve()
            else:
                self.start(text)
        else:
            self.placeholder(text)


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
    # Glide draws itself light; without this macOS dark mode gives its windows a dark title bar.
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    font = QFont()
    font.setFamilies([".AppleSystemUIFont", "Inter", "Helvetica Neue", "Segoe UI", "DejaVu Sans"])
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
