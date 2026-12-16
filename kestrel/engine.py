"""One cancellable task at a time. UI synchronization happens through the notify callback."""

from dataclasses import dataclass, field
from threading import Event, Lock

import cv2

from . import desktop, planner
from .actions import Action, MARKS, POINTER, Problem, reflex
from .echo import Step, canvas, patch

# A steered run must wait for an interrupted drag or chord to release its inputs.
_input_lock = Lock()


@dataclass
class Settings:
    model: str = planner.MODELS[0]
    speed: float = 0.12
    guide: bool = False
    automatic: bool = False
    rules: str = ""


@dataclass
class Notice:
    kind: str
    message: str = ""
    action: Action | None = None
    ready: Event = field(default_factory=Event)
    value: str = ""


def stable(before, after, action):
    if before.shape != after.shape:
        return False
    if action.kind in POINTER:
        a, b = canvas(before), canvas(after)
        points = [(action.x, action.y)]
        if action.kind == "drag":
            points.append((action.x2, action.y2))
        for point in points:
            if cv2.absdiff(patch(a, *point)[0], patch(b, *point)[0]).mean() > 15:
                return False
    else:
        size = (160, 100)
        if cv2.absdiff(cv2.resize(before, size), cv2.resize(after, size)).mean() > 9:
            return False
    return True


class Run:
    def __init__(self, device, settings, notify, history=None):
        self.device = device
        self.settings = settings
        self.notify = notify
        self.history = list(history or [])
        self.stop = Event()
        self.steps = []
        self.busy = False
        self.watch = None
        self.target = None
        self.prompt = ""

    def signal(self, kind, message="", action=None):
        self.check()
        event = Notice(kind, message, action)
        self.notify(event)
        while not event.ready.wait(0.03):
            self.check()
        self.check()
        return event.value

    def check(self):
        if self.stop.is_set():
            raise Problem("Stopped.")

    def see(self):
        self.signal("clear")
        if self.stop.wait(0.034):
            self.check()
        return desktop.capture()

    def operate(self, action, frame, *, direct=False, replay=False):
        self.check()
        if action.kind in ("ask", "done"):
            return action.text or "Done"
        if action.kind == "wait":
            self.stop.wait(0.45)
            self.check()
            return None
        if self.settings.guide or action.kind in MARKS:
            if action.kind in (*POINTER, *MARKS):
                self.signal("mark", action.describe(), action)
            if replay:
                self.signal("next", action.describe(), action)
                return None
            return action.describe()
        scroll_origin = self.device.mouse.position if action.kind == "scroll" else None
        if replay and action.kind == "type":
            action = Action("type", self.signal("input", "What should I type?"))
        elif replay or action.review(self.settings.automatic, direct):
            self.signal("approve", action.describe(), action)
        if frame is not None:
            fresh = self.see()
            if not stable(frame, fresh, action):
                raise Problem("The screen changed. Try again on the new view.")
        else:
            self.signal("clear")
        self.check()
        self.busy = True
        try:
            with _input_lock:
                self.check()
                if scroll_origin and not direct:
                    self.device.move(scroll_origin, self.settings.speed, self.stop)
                self.device.act(action, self.settings.speed, self.stop)
        finally:
            self.busy = False
        self.check()
        self.steps.append(Step.learn(action, frame))
        self.signal("acted", action.kind.replace("_", " ").title())
        return None

    def execute(self, prompt, routine=None):
        if routine:
            for i, step in enumerate(routine):
                self.signal("status", f"Echo   ·   {i + 1} of {len(routine)}")
                frame = self.see() if step.anchors else None
                self.operate(step.resolve(frame), frame, replay=True)
                self.stop.wait(0.18)
            self.check()
            return "Walkthrough finished" if self.settings.guide else "Echo finished"
        command = prompt.lower().rstrip(".!")
        if command in ("click here", "double click here", "right click here", "circle here"):
            action = self.device.here(command.removesuffix(" here").replace(" ", "_"))
        else:
            action = reflex(prompt)
        if action:
            frame = self.see() if action.kind in POINTER else None
            reply = self.operate(action, frame, direct=True)
            return reply or action.kind.replace("_", " ").capitalize() + " complete"
        recent = []
        for i in range(16):
            frame = self.see()
            self.signal("status", f"Looking   ·   {i + 1} / 16")
            if not i:
                action = desktop.color_command(frame, prompt) or desktop.label_command(
                    frame, prompt
                )
                if action:
                    return self.operate(action, frame) or action.describe()
            action = planner.plan(frame, prompt, self.history + recent, self.settings, self.stop)
            self.check()
            if len(recent) >= 2 and recent[-2:] == [action.data(), action.data()]:
                raise Problem("This step keeps repeating. Give me a different direction.")
            reply = self.operate(action, frame)
            if reply:
                return reply
            if (
                action.kind in POINTER
                and command.startswith(("click ", "double click ", "right click ", "move to "))
                and " then " not in command
                and " and " not in command
            ):
                return action.describe()
            recent.append(action.data())
            self.stop.wait(0.6 if action.kind == "open" else 0.16)
        raise Problem("Reached 16 steps. Check progress before continuing.")
