"""One cancellable task at a time. Commands run as the model streams them."""

from dataclasses import dataclass, field, replace
from math import dist
import os
import re
import sys
from threading import Event, Lock
from time import monotonic

import cv2

from . import desktop, providers
from .actions import Action, MARKS, POINTER, Problem, reflex
from .echo import Step, canvas, patch

# A steered run must wait for an interrupted drag or chord to release its inputs.
_input_lock = Lock()
QUIET = ("status", "acted", "say")
GUIDANCE = re.compile(
    r"^(?:(?:can|could|would) you )?(?:please )?(?:tell me )?"
    r"(?:what(?:'s|’s| is| are| does| do| should| can| am| would| happens)|"
    r"where(?:'s|’s| is| are| do| should| can| would)|how (?:do I|can I|should I|to)|"
    r"show me (?:how|where|what)|explain|help me understand|point (?:at|to|out)|guide me)\b",
    re.I,
)


class ScreenChanged(Problem):
    """The intended target moved before the first action could run."""

    def __init__(self, approved):
        super().__init__(
            "The screen changed before I could act. I stopped to avoid using the old view."
        )
        self.approved = approved


@dataclass
class Settings:
    provider: str = "openrouter"
    models: dict = field(
        default_factory=lambda: {
            k: (v["models"] or ("",))[0] for k, v in providers.PROVIDERS.items()
        }
    )
    base: str = ""
    hosts: str = ""
    speed: float = 0
    guide: bool = False
    confirm: str = "risky"
    rules: str = ""
    wake: bool = False
    live: bool = False
    live_model: str = "gemini-live-1"
    parakeet: bool = False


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
    def __init__(self, device, settings, notify, history=None, teach=False):
        self.device = device
        self.settings = settings
        self.notify = notify
        self.history = list(history or [])
        self.teach = teach
        self.stop = Event()
        self.steps = []
        self.busy = False
        self.watch = None
        self.target = None
        self.prompt = ""
        self.spoken = False
        self.marked = False
        self.count = 0
        self.job = None
        self.trace = os.environ.get("GLIDE_TIMINGS") == "1"

    def timing(self, stage, start):
        """Fixed stage names and elapsed time only. MCP owns stdout."""
        if self.trace and sys.stderr:
            print(f"glide {stage} {(monotonic() - start) * 1000:.1f} ms", file=sys.stderr)

    def signal(self, kind, message="", action=None):
        """Status updates do not wait for the interface; decisions and drawings do."""
        self.check()
        if kind in ("approve", "next", "input"):
            # The user answers these with the pointer, which must not read as taking over.
            self.watch = None
        event = Notice(kind, message, action)
        start = monotonic()
        self.notify(event)
        if kind in QUIET:
            return ""
        while not event.ready.wait(0.03):
            self.check()
        self.check()
        self.timing(kind, start)
        return event.value

    def check(self):
        if self.stop.is_set():
            raise Problem("Stopped.")

    def see(self):
        if self.marked:
            self.signal("clear")
            self.marked = False
            if self.stop.wait(0.034):
                self.check()
        start = monotonic()
        frame = desktop.capture()
        self.timing("capture", start)
        return frame

    def guard(self):
        """The user's hand on the mouse always wins."""
        if self.watch is not None and dist(self.device.mouse.position, self.watch) > 36:
            self.stop.set()
            raise Problem("You moved the pointer, so I stopped.")

    def verify_target(self, frame, action, *, approved):
        current = self.see()
        start = monotonic()
        unchanged = stable(frame, current, action)
        self.timing("compare", start)
        if not unchanged:
            raise ScreenChanged(approved)

    def operate(self, action, frame, *, direct=False, replay=False):
        self.check()
        if action.kind in ("ask", "done"):
            return action.text or "Done"
        if action.kind == "say":
            self.signal("say", action.text)
            return None
        if action.kind == "wait":
            self.stop.wait(0.4)
            self.check()
            return None
        if self.settings.guide or action.kind in MARKS:
            if action.kind in (*POINTER, *MARKS):
                self.signal("mark", action.describe(), action)
                self.marked = True
            if replay:
                self.signal("next", action.describe(), action)
                return None
            return action.describe() if self.settings.guide else None
        scroll_origin = self.device.mouse.position if action.kind == "scroll" else None
        review = action.review(self.settings.confirm, direct)
        if action.kind in POINTER and (
            action.y <= 160 or (action.kind == "drag" and action.y2 <= 160)
        ):
            # On systems that capture Glide, moving it can reveal a different
            # target. Replan before showing an approval for the old view.
            moved = self.signal("uncover", action=action)
            if moved:
                if self.stop.wait(0.034):
                    self.check()
                if review and frame is not None:
                    self.verify_target(frame, action, approved=False)
        approved = False
        if replay and action.kind == "type":
            action = Action("type", self.signal("input", "What should I type?"))
        elif review:
            self.signal("approve", action.describe(), action)
            approved = True
            self.marked = True
        if self.teach and action.kind in POINTER:
            self.stop.wait(0.15)
            frame = self.see()
        elif frame is not None:
            self.verify_target(frame, action, approved=approved)
        elif self.marked:
            self.see()
        self.check()
        self.guard()
        self.busy = True
        start = monotonic()
        try:
            with _input_lock:
                self.check()
                if scroll_origin and not direct:
                    self.device.move(scroll_origin, self.settings.speed, self.stop)
                if action.kind == "chase":
                    self.count += self.device.chase(
                        action, self.stop, lambda n: self.signal("status", f"{n} clicks")
                    )
                else:
                    self.device.act(action, self.settings.speed, self.stop)
                    self.count += 1
        finally:
            self.timing("input", start)
            self.watch = self.device.mouse.position
            self.busy = False
        self.check()
        if self.teach:
            self.steps.append(Step.learn(action, frame))
        self.signal("acted", action.describe())
        return None

    def execute(self, prompt, routine=None, script=None):
        self.watch = self.device.mouse.position
        if script:
            # Commands from a coding agent: reviewed like a model's, never like the user's own.
            # The first is checked against the screenshot the agent planned on, when it has one.
            frame = self.job.frame if self.job and self.job.frame is not None else self.see()
            shown = 0
            for line in script:
                action = Action.line(line)
                shown += self.settings.guide and action.kind not in MARKS
                self.operate(action, frame)
                if action.kind not in ("wait", "say", *MARKS):
                    frame = None
            if shown:
                return f"Guide mode is on: {shown} of {len(script)} commands were shown, not run."
            return f"Ran {len(script)} command{'s' if len(script) > 1 else ''}"
        if routine:
            for i, step in enumerate(routine):
                self.signal("status", f"Echo   ·   {i + 1} of {len(routine)}")
                frame = self.see() if step.anchors else None
                self.operate(step.resolve(frame), None, replay=True)
                self.stop.wait(0.18)
            self.check()
            return "Walkthrough finished" if self.settings.guide else "Echo finished"
        if GUIDANCE.match(prompt.strip()):
            self.settings = replace(self.settings, guide=True)
        command = prompt.lower().rstrip(".!")
        if command in (
            "click here",
            "double click here",
            "right click here",
            "circle here",
            "point here",
        ):
            self.watch = None
            action = self.device.here(command.removesuffix(" here").replace(" ", "_"))
        else:
            action = reflex(prompt)
        if action:
            # Only the user's own exact words skip review; an agent's are a model's.
            reply = self.operate(action, None, direct=not self.job)
            return reply or action.kind.replace("_", " ").capitalize() + " complete"
        done, previous, strikes = [], [], 0
        repeated = False
        waits = 0
        refreshed = False
        for turn in range(30):
            self.guard()
            front = desktop.foreground()
            frame = self.see()
            pointer = None
            if self.settings.guide:
                self.watch = None
                try:
                    pointer = self.device.here("point")
                except Problem:
                    if re.search(r"\b(this|here|hovering|cursor|pointer)\b", prompt, re.I):
                        raise Problem(
                            "Move the pointer to the main display and ask again."
                        ) from None
            else:
                self.watch = self.device.mouse.position
            self.signal("status", "Looking" if not turn else "Checking")
            if not turn:
                start = monotonic()
                action = desktop.color_command(frame, prompt) or desktop.label_command(
                    frame, prompt
                )
                self.timing("local_match", start)
                if action:
                    return self.operate(action, frame) or action.describe()
            batch, invalid = [], None
            first = monotonic()
            lines = providers.stream(
                frame, prompt, self.history, done, self.settings, self.stop, pointer
            )
            last_mark = None
            try:
                for line in lines:
                    if not batch:
                        self.timing("stream_to_line", first)
                    self.guard()
                    try:
                        action = Action.line(line)
                    except Problem as exc:
                        # Prose or a malformed line ends this look; nothing after it is trusted.
                        invalid = str(exc)
                        done.append(
                            f"(Command rejected: {invalid} Use a supported command, one per "
                            "line, or ask for clarification. Do not repeat the rejected step.)"
                        )
                        break
                    if (
                        repeated
                        and action.command() in previous
                        and action.kind not in ("wait", "scroll", "move", "say")
                    ):
                        raise Problem(
                            "This step keeps repeating. I stopped before trying it again."
                        )
                    # Only the first command is checked against the screenshot it was planned on;
                    # later ones in the same look land on a screen the earlier ones changed.
                    if line.lower().startswith("seek ") and batch:
                        # Timeline geometry must come from a fresh view of the controls.
                        break
                    reply = self.operate(action, None if batch else frame)
                    if action.kind in MARKS:
                        # Keep reading the same stream for the explanation and other marks.
                        last_mark = action
                        reply = None
                    if reply:
                        return reply
                    batch.append(action.command())
                    done.append(batch[-1])
                    if (
                        len(batch) >= 60
                        or line.lower().startswith("seek ")
                        or action.kind in ("wait", "open")
                    ):
                        break
            except ScreenChanged as change:
                # Discard the entire stale stream. Only replan once, in the same
                # app, and never retry a reviewed action or an agent's script.
                if refreshed or front is None or change.approved or desktop.foreground() != front:
                    raise
                self.guard()
                refreshed = True
                self.signal("status", "View changed · Looking again")
                continue
            finally:
                lines.close()
            self.check()
            if last_mark and self.settings.guide:
                return last_mark.describe()
            if not batch:
                strikes += 1
                if strikes > 1:
                    if invalid:
                        raise Problem(f"The model sent an invalid command. {invalid}")
                    raise Problem(
                        "The model returned an empty response twice. Check Model → Test speed."
                    )
                if not invalid:
                    done.append("(No command received. Return one command or ask a question.)")
                self.signal("status", "Retrying")
            else:
                strikes = 0
            waiting = bool(batch) and all(cmd == "wait" for cmd in batch)
            waits = waits + 1 if waiting else 0
            if waits >= 5:
                raise Problem("The page is still loading. Try again once it’s ready.")
            # Repeated waits are normal on a slow page. After a duplicate action
            # give the planner one fresh look with explicit recovery instructions.
            if batch and batch == previous and not waiting:
                if repeated:
                    raise Problem("This step keeps repeating. I couldn’t verify progress.")
                done.append(
                    "(The last commands repeated. Check whether the goal is already met. "
                    "If not, use another control or ask for the missing detail. Do not repeat them.)"
                )
                self.signal("status", "Rechecking")
                repeated = True
            else:
                repeated = False
            previous = batch
            # Let the app redraw before the next look.
            start = monotonic()
            self.stop.wait(0.5 if any(b.startswith("open") for b in batch) else 0.12)
            self.timing("redraw", start)
        raise Problem("Reached 30 looks. Check progress before continuing.")
