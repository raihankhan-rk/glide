"""Kestrel desktop entry point. Widgets and focus changes stay on Qt's main thread."""

from dataclasses import asdict, replace
from functools import partial
import json
import sys
from threading import Event, Thread
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QIcon, QFont
from PySide6.QtWidgets import QApplication, QWidget, QLineEdit, QCheckBox

from . import desktop, planner, voice
from .actions import POINTER, Problem
from .art import Overlay, brand, icon
from .echo import DATA, load_library, save_library, write_local
from .engine import Run, Settings
from .widgets import HUD, Panel, STYLE, button, label, row, stack, line

CONFIG = DATA / "preferences.json"


def background(fn, *args):
    Thread(target=fn, args=args, daemon=True).start()


def read_settings():
    try:
        settings = Settings(**json.loads(CONFIG.read_text(encoding="utf8")))
        planner.check_model(settings.model)
        if (
            settings.speed in (0, 0.12, 0.38)
            and isinstance(settings.rules, str)
            and type(settings.automatic) is bool
            and type(settings.guide) is bool
        ):
            return settings
    except (TypeError, ValueError, Problem, OSError):
        pass
    return Settings()


class Controller(QObject):
    notice = Signal(object, object)
    done = Signal(object, str, bool)
    show_panel = Signal()
    stop_all = Signal()
    voice_update = Signal(object, str, bool)
    volume = Signal(object, float)
    models = Signal(object)
    transfer = Signal(object, str, bool, bool)

    def __init__(self):
        super().__init__()
        self.settings = read_settings()
        self.session = []
        self.last = []
        self.recording = None
        self.task = self.pending = self.listener = None
        self.mic = self.recognizer = self.installing = None
        self.available = None
        self.target = desktop.foreground()
        self.device = None
        self.panel = Panel(self)
        self.panel.guide.setChecked(self.settings.guide)
        self.panel.act.setChecked(not self.settings.guide)
        self.overlay = Overlay()
        self.hud = HUD(self)
        self.notice.connect(self.handle)
        self.done.connect(self.finish)
        self.show_panel.connect(self.summon)
        self.stop_all.connect(self.stop)
        self.voice_update.connect(self.speech)
        self.volume.connect(self.level)
        self.models.connect(self.loaded)
        self.transfer.connect(self.progress)
        self.focus_timer = QTimer(self, interval=110)
        self.focus_timer.timeout.connect(self.track)
        self.focus_timer.start()
        self.panel.show()
        self.placeholder()
        self.panel.edit.setFocus()
        self.refresh()
        if desktop.permissions()[0]:
            self.listener = desktop.shortcuts(
                self.show_panel.emit, self.stop_all.emit, self.takeover
            )
        if not all(desktop.permissions()):
            self.panel.say("Open Settings to grant Mac access before controlling other apps.")

    def refresh(self):
        background(lambda: self.models.emit(planner.installed()))

    def track(self):
        self.target = desktop.foreground() or self.target
        task = self.task
        if task and task.watch is not None and not task.busy:
            from math import dist

            if dist(task.device.mouse.position, task.watch) > 36:
                task.stop.set()

    def takeover(self):
        task = self.task
        if task and not task.device.writing and self.pending is None:
            task.stop.set()

    def loaded(self, models):
        self.available = models
        ready = models is not None and self.settings.model in models
        self.panel.status.setText(
            "Qwen3 VL  ·  " + self.settings.model.split(":")[1].split("-")[0].upper()
            if ready
            else "Set up vision"
        )
        self.panel.indicator.setText(
            "  Recording"
            if self.recording is not None
            else "  Listening"
            if self.mic
            else "  Local"
        )

    def minimize(self):
        self.panel.showMinimized()

    def summon(self):
        self.cancel()
        self.panel.showNormal()
        self.panel.raise_()
        self.panel.activateWindow()
        self.panel.edit.setFocus()

    def steer(self):
        if self.task:
            self.session.append((self.task.prompt, "Interrupted by user"))
        self.summon()
        self.panel.say("Change direction or give the next instruction.")

    def cancel(self):
        self.overlay.hide()
        self.hud.hide()
        if self.task:
            self.task.stop.set()
            self.task = None
            self.panel.showNormal()
            self.panel.say("Stopped.")
        self.pending = None
        self.placeholder()

    def stop(self):
        self.cancel()
        self.end_voice()
        if self.installing:
            self.installing.set()
            self.installing = None
            self.panel.say("Download cancelled.")

    def quit(self):
        self.stop()
        if self.listener:
            self.listener.stop()
        QApplication.quit()

    def store(self):
        try:
            write_local(CONFIG, asdict(self.settings))
        except OSError:
            self.panel.say("Could not save preferences.", True)

    def mode(self):
        self.settings.guide = self.panel.guide.isChecked()
        self.store()
        self.placeholder()

    def placeholder(self):
        self.panel.edit.setPlaceholderText(
            "Listening…"
            if self.mic
            else "Ask for a walkthrough…"
            if self.settings.guide
            else "Ask Kestrel to do something…"
        )

    def submit(self):
        prompt = self.panel.edit.text().strip()
        if not prompt:
            self.panel.edit.setFocus()
            return
        self.panel.edit.clear()
        if self.pending and self.pending.kind == "input":
            self.pending.value = prompt
            self.approve()
            return
        self.start(prompt)

    def start(self, prompt, routine=None):
        started = monotonic()
        if self.installing:
            self.panel.say("Wait for the download or stop it first.")
            return
        if prompt.casefold() in ("stop", "cancel", "stop kestrel"):
            self.cancel()
            return
        if routine is None and prompt.lower().startswith("echo "):
            try:
                library = load_library()
                routine = next(
                    (v for k, v in library.items() if k.casefold() == prompt[5:].casefold()), None
                )
                if not routine:
                    raise Problem("No Echo by that name.")
            except Problem as exc:
                self.panel.say(str(exc), True)
                return
        if self.task:
            self.session.append((self.task.prompt, "User changed direction"))
        self.cancel()
        self.panel.close_drawer()
        self.panel.say()
        self.target = desktop.foreground() or self.target
        if self.device is None:
            try:
                self.device = desktop.Desktop()
            except Exception:
                self.panel.say("Could not initialize desktop controls. Check OS permissions.", True)
                return
        self.panel.hide()
        desktop.restore(self.target)
        task = Run(
            self.device,
            replace(self.settings),
            lambda e: self.notice.emit(task, e),
            [{"request": q, "reply": a} for q, a in self.session[-3:]],
        )
        task.prompt = prompt
        task.target = self.target
        task.started = started
        self.task = task
        QTimer.singleShot(
            80 if sys.platform in ("win32", "darwin") else 30, lambda: self.launch(task, routine)
        )

    def launch(self, task, routine):
        if self.task is not task:
            return
        if task.target and not task.settings.guide and desktop.foreground() != task.target:
            self.finish(
                task, "Couldn’t focus the last app. Select it and use the shortcut again.", True
            )
            return
        task.target = desktop.foreground()
        background(self.run, task, routine)

    def run(self, task, routine):
        try:
            reply = task.execute(task.prompt, routine)
            self.done.emit(task, reply, False)
        except Problem as exc:
            self.done.emit(task, str(exc), True)
        except Exception:
            self.done.emit(
                task, "Desktop unavailable. Check permissions and your active display.", True
            )

    def handle(self, task, event):
        if self.task is not task or task.stop.is_set():
            return
        task.watch = None
        if event.kind == "clear":
            self.overlay.hide()
            self.hud.hide()
            task.target = desktop.foreground() or task.target
        elif event.kind == "mark":
            self.overlay.mark(event.action)
        elif event.kind == "acted":
            task.target = desktop.foreground()
        elif event.kind == "input":
            self.pending = event
            self.hud.hide()
            self.panel.say("Echo   ·   Enter the text for this step, or press Esc twice to stop.")
            self.panel.showNormal()
            self.panel.activateWindow()
            self.panel.edit.setFocus()
            return
        else:
            if event.kind == "status":
                task.watch = task.device.mouse.position
            if event.kind == "approve" and event.action.kind in POINTER:
                self.overlay.mark(event.action, True)
            self.hud.present(event, bool(self.mic))
            if event.kind in ("next", "approve"):
                self.pending = event
                return
        event.ready.set()

    def approve(self):
        if not self.pending or not self.task:
            return
        event = self.pending
        self.hud.hide()
        self.overlay.hide()
        self.panel.hide()
        if event.kind != "next":
            desktop.restore(self.task.target)
        QTimer.singleShot(85, partial(self.resume, self.task, event))

    def resume(self, task, event):
        if self.task is not task or event is not self.pending:
            return
        if event.kind != "next" and task.target and desktop.foreground() != task.target:
            self.cancel()
            self.panel.say("The active app changed. Try again.", True)
            return
        self.pending = None
        event.ready.set()

    def finish(self, task, message, error):
        if self.task is not task:
            return
        self.task = self.pending = None
        self.hud.hide()
        if error:
            self.overlay.hide()
        elif not task.settings.guide and task.steps:
            self.last = task.steps
            self.panel.save.show()
            if self.recording is not None:
                self.recording.extend(task.steps)
        self.session = (self.session + [(task.prompt, message)])[-30:]
        self.panel.showNormal()
        self.panel.say(message, error)
        if self.overlay.isVisible():
            area = QApplication.primaryScreen().availableGeometry()
            place_top = self.overlay.action.y > 500
            self.panel.move(
                area.center().x() - self.panel.width() // 2,
                area.top() + 12 if place_top else area.bottom() - self.panel.height() - 12,
            )
        if not error and not self.mic and self.recording is None:
            duration = monotonic() - task.started
            self.panel.indicator.setText(
                f"  {duration * 1000:.0f} ms" if duration < 1 else f"  {duration:.1f} s"
            )
        self.placeholder()

    def examples(self):
        content = QWidget()
        layout = stack(content)
        for title in [
            "Scroll down",
            "Circle here",
            "New tab",
            "What’s on my screen?",
            "Circle the search field",
            "Show me how to change the font",
            "Type Hello from Kestrel",
        ]:
            layout.addWidget(button(title, partial(self.fill, title), role="soft", width=0))
        layout.addWidget(
            label(
                "Ctrl + Alt / Option + Space opens Kestrel. Double Esc stops a run and the microphone. Move the pointer while planning or type to interrupt.",
                "hint",
                True,
            )
        )
        layout.addWidget(
            label(
                "Try “Echo Morning” to replay a saved Echo. Say “stop” during a voice session to interrupt.",
                "hint",
                True,
            )
        )
        self.panel.open_drawer("Try a command", content, 382)

    def fill(self, title):
        self.panel.close_drawer()
        self.panel.edit.setText(title)
        self.panel.edit.setFocus()

    def history(self):
        content = QWidget()
        layout = stack(content)
        if not self.session:
            layout.addWidget(label("Requests and replies appear here until you quit.", "hint"))
        for prompt, answer in reversed(self.session):
            layout.addWidget(label(prompt, "purple", True))
            layout.addWidget(label(answer, "", True))
            layout.addWidget(line())
        if self.session:
            layout.insertWidget(0, button("Clear session", self.reset, "trash", "soft", 140))
        layout.addStretch()
        self.panel.open_drawer("This session", content, 275 if self.session else 50)

    def reset(self):
        self.session.clear()
        self.recording = None
        self.last = []
        self.panel.save.hide()
        self.loaded(self.available)
        self.panel.close_drawer()
        self.panel.say("Session cleared.")

    def echo(self):
        try:
            library = load_library()
        except Problem as exc:
            self.panel.say(str(exc), True)
            return
        content = QWidget()
        layout = stack(content)
        layout.addWidget(
            label(
                "Teach a sequence of Kestrel commands. Echo finds moved targets and asks for new text each time. Guide walks you through it.",
                "hint",
                True,
            )
        )
        recording = self.recording is not None
        steps = self.recording if recording else self.last
        if steps:
            name = QLineEdit(placeholderText="Name this Echo", maxLength=48)
            save = button(
                f"Save {len(steps)} steps",
                lambda: self.save_echo(name.text(), steps),
                role="primary",
                width=130,
            )
            layout.addLayout(row(name, save))
            layout.addWidget(
                label(
                    "Saving stores small grayscale target crops locally. These can include nearby text.",
                    "hint",
                    True,
                )
            )
        layout.addWidget(
            button(
                "Discard recording" if recording else "Start teaching",
                self.teach,
                "echo",
                "soft",
                180,
            )
        )
        for name, steps in library.items():
            layout.addWidget(line())
            layout.addLayout(
                row(
                    label(name, "", True),
                    None,
                    label(f"{len(steps)} steps", "small"),
                    button("", partial(self.play, name), "play", tip="Run in the selected mode"),
                    button("", partial(self.delete_echo, name), "trash", tip="Delete Echo"),
                )
            )
        layout.addStretch()
        self.panel.open_drawer("Echo", content, 305 if library or steps or self.last else 145)

    def teach(self):
        self.recording = [] if self.recording is None else None
        self.panel.close_drawer()
        self.loaded(self.available)
        if self.recording is not None:
            self.panel.say("Teaching Echo. Run commands in Act, then open Echo to save.")
            self.panel.act.setChecked(True)
            self.mode()

    def play(self, name):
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
            self.loaded(self.available)
            self.echo()
        except (OSError, Problem):
            self.panel.say("Use a unique name and check local storage.", True)

    def delete_echo(self, name):
        try:
            data = load_library()
            data.pop(name, None)
            save_library(data)
            self.echo()
        except (OSError, Problem):
            self.panel.say("Could not remove this Echo.", True)

    def preferences(self):
        content = QWidget()
        layout = stack(content)
        if sys.platform == "darwin":
            layout.addWidget(
                button(
                    "Request Accessibility and Screen Recording", self.access, role="soft", width=0
                )
            )
        layout.addWidget(label("Local vision   /   Ollama", "purple"))
        if self.available is None:
            layout.addLayout(
                row(
                    label("Start Ollama on this computer.", "hint"),
                    None,
                    button("Refresh", self.check_models, role="soft", width=90),
                )
            )
        for idx, model in enumerate(planner.MODELS):
            chosen = model == self.settings.model
            found = model in (self.available or ())
            text = ["2B   ·   Quick", "4B   ·   Balanced", "8B   ·   Detailed"][idx]
            pick = button(
                text,
                partial(self.pick, model),
                "check" if chosen else None,
                "soft" if chosen else "",
                width=170,
            )
            fetch = button(
                ["1.9 GB", "3.3 GB", "6.1 GB"][idx],
                partial(self.download, model),
                "download",
                "soft",
                100,
            )
            layout.addLayout(row(pick, None, label("Installed", "good") if found else fetch))
        layout.addLayout(
            row(
                label("English voice", "hint"),
                None,
                button(
                    "Repair" if voice.available() else "74 MB",
                    partial(self.download, "voice"),
                    "download",
                    "soft",
                    100,
                ),
            )
        )
        layout.addWidget(line())
        speed = row(label("Pointer", "hint"), None)
        for text, value in [("Instant", 0), ("Swift", 0.12), ("Gentle", 0.38)]:
            speed.addWidget(
                button(
                    text,
                    partial(self.speed, value),
                    role="soft" if value == self.settings.speed else "",
                    width=80,
                )
            )
        layout.addLayout(speed)
        auto = QCheckBox("Auto-run simple clicks, moves and scrolling")
        auto.setChecked(self.settings.automatic)
        auto.toggled.connect(self.automatic)
        layout.addWidget(auto)
        layout.addWidget(
            label(
                "Auto uses model labels and can misjudge clicks. Type, key, drag and Echo steps still pause for review.",
                "small",
                True,
            )
        )
        rules = QLineEdit(placeholderText="Custom instructions for local vision", maxLength=500)
        rules.setText(self.settings.rules)
        rules.editingFinished.connect(lambda: self.rules(rules.text()))
        layout.addWidget(rules)
        layout.addWidget(label("Settings save on this device. No API key required.", "small"))
        layout.addStretch()
        self.panel.open_drawer("Settings", content, 430)

    def speed(self, value):
        self.settings.speed = value
        self.store()
        self.preferences()

    def automatic(self, value):
        self.settings.automatic = value
        self.store()

    def rules(self, text):
        self.settings.rules = text.strip()
        self.store()

    def pick(self, model):
        self.settings.model = model
        self.store()
        self.loaded(self.available)
        self.preferences()

    def access(self):
        desktop.permissions(True)
        self.panel.close_drawer()
        self.panel.say("After changing Mac permissions, quit and reopen Kestrel.")

    def check_models(self):
        self.panel.close_drawer()
        self.refresh()

    def download(self, model):
        if self.installing:
            return
        self.panel.close_drawer()
        self.panel.say("Starting local model download…")
        self.installing = Event()
        background(self.fetch, model, self.installing)

    def fetch(self, model, stop):
        def update(message):
            self.transfer.emit(stop, message, False, False)

        try:
            if model == "voice":
                voice.install(update, stop)
            else:
                planner.download(model, update, stop)
            self.transfer.emit(stop, model, True, False)
        except Exception:
            self.transfer.emit(
                stop, "Download failed. Check connectivity, storage and Ollama.", True, True
            )

    def progress(self, stop, text, done, error):
        if self.installing is not stop:
            return
        if done:
            self.installing = None
            if not error:
                if text in planner.MODELS:
                    self.settings.model = text
                    self.store()
                    self.refresh()
                text = "Installed. Ready to use."
        self.panel.say(text, error)

    def microphone(self):
        if self.mic:
            self.end_voice()
            return
        if not voice.available():
            self.preferences()
            self.panel.say("Install English voice in Settings to use the microphone.")
            return
        self.mic = Event()
        self.panel.mic.setIcon(icon("stop", "#ffbfd4"))
        self.panel.mic.setToolTip("Stop listening")
        self.panel.timer.start()
        self.loaded(self.available)
        self.placeholder()
        background(self.audio, self.mic)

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
            self.panel.timer.stop()
            self.panel.volume = 0
            self.panel.mic.setIcon(icon("mic"))
            self.panel.mic.setToolTip("Start listening")
            self.loaded(self.available)
            self.placeholder()

    def level(self, stop, value):
        if stop is self.mic:
            self.panel.volume = value

    def speech(self, stop, text, final):
        if stop is not self.mic:
            return
        if not text:
            self.end_voice()
            self.panel.say("Check microphone access and the voice installation.", True)
        elif text in ("stop", "cancel", "stop kestrel"):
            self.stop()
        elif final:
            if self.pending and self.pending.kind == "input":
                self.pending.value = text
                self.approve()
            else:
                self.start(text)
        elif self.task:
            self.hud.title.setText("●   " + text)
        else:
            self.panel.edit.setPlaceholderText(text)


def main():
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Kestrel")
    app.setWindowIcon(QIcon(brand(128)))
    font = QFont()
    font.setFamilies(["Inter", "Helvetica Neue", "Segoe UI", "DejaVu Sans"])
    app.setFont(font)
    app.setStyleSheet(STYLE)
    controller = Controller()
    app.aboutToQuit.connect(controller.stop)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
