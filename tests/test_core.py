"""Synthetic desktops keep the test suite offline and independent of real user input."""

from dataclasses import replace
from threading import Event
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from kestrel import desktop, planner
from kestrel.actions import Action, Problem, PRIMARY, reflex
from kestrel.echo import Step, load_library, save_library
from kestrel.engine import Run, Settings, stable


def screen(offset=0):
    frame = np.full((500, 800, 3), 230, np.uint8)
    cv2.rectangle(frame, (380 + offset, 130), (540 + offset, 182), (204, 101, 23), -1)
    cv2.putText(frame, "Continue", (403 + offset, 162), 0, 0.75, (255, 255, 255), 2)
    return frame


def simulate(monkeypatch, *, guide=False, automatic=False, respond=None):
    notices = []
    actions = []
    device = SimpleNamespace(
        mouse=SimpleNamespace(position=(0, 0)), act=lambda action, *args: actions.append(action)
    )

    def received(event):
        notices.append(event.kind)
        if respond:
            respond(event)
        event.ready.set()

    monkeypatch.setattr(desktop, "capture", screen)
    monkeypatch.setattr(desktop, "label_command", lambda *_: None)
    task = Run(device, Settings(guide=guide, automatic=automatic), received)
    return task, notices, actions


@pytest.mark.parametrize(
    "invalid",
    [
        {"kind": "execute", "text": "untrusted"},
        {"kind": "click", "x": -1, "y": 0},
        {"kind": "click", "x": True, "y": 500},
        {"kind": "drag", "x": 10, "y": 20},
        {"kind": "type", "text": "two\nlines"},
        {"kind": "open", "text": "arbitrary application"},
        {"kind": "key", "text": "ctrl+alt+delete"},
        {"kind": "scroll", "amount": 42},
        {"kind": "click", "x": 1001, "y": 0},
        {"kind": "wait", "extra": 1},
    ],
)
def test_reject_bad_actions(invalid):
    with pytest.raises(Problem):
        Action.parse(invalid)


def test_model_allowlist():
    with pytest.raises(Problem):
        planner.check_model("qwen3-vl:235b-cloud")


def test_reflex_only_for_exact_requests(monkeypatch):
    assert reflex("Open a new tab.") == Action("key", PRIMARY + "+t")
    assert reflex("Can you open a new tab after this?") is None
    task, notices, actions = simulate(monkeypatch)
    monkeypatch.setattr(desktop, "capture", lambda: pytest.fail("unexpected screen capture"))
    task.execute("Scroll down")
    assert actions == [Action("scroll", amount=-4)]
    assert "approve" not in notices


def test_guide_is_input_free_even_for_model_clicks(monkeypatch):
    task, notices, actions = simulate(monkeypatch, guide=True, automatic=True)
    monkeypatch.setattr(planner, "plan", lambda *_: Action("click", "Continue", 575, 310))
    task.execute("Find the button")
    task.execute("Type Example")
    task.execute("New tab")
    assert "mark" in notices
    assert actions == []


def test_approvals_and_cancellation(monkeypatch):
    def interrupt(event):
        if event.kind == "approve":
            task.stop.set()

    task, notices, actions = simulate(monkeypatch, automatic=True, respond=interrupt)
    monkeypatch.setattr(planner, "plan", lambda *_: Action("click", "Send", 575, 310))
    with pytest.raises(Problem, match="Stopped"):
        task.execute("Complete this task")
    assert "approve" in notices
    assert not actions


def test_cancelled_model_cannot_inject_input(monkeypatch):
    task, _, actions = simulate(monkeypatch, automatic=True)

    def late(*args):
        task.stop.set()
        return Action("click", "Details", 575, 310)

    monkeypatch.setattr(planner, "plan", late)
    with pytest.raises(Problem, match="Stopped"):
        task.execute("Find more details")
    assert not actions


def test_recheck_target_after_approval(monkeypatch):
    task, notices, actions = simulate(monkeypatch)
    frames = iter([screen(), screen(100)])
    monkeypatch.setattr(desktop, "capture", lambda: next(frames))
    with pytest.raises(Problem, match="changed"):
        task.execute("Click the blue button")
    assert "approve" in notices
    assert not actions


def test_echo_rebinds_rejects_ambiguity_and_drops_text(tmp_path):
    target = Action("click", "Continue", 575, 310)
    step = Step.learn(target, screen())
    assert step.anchors[0].tile.base is None
    secret = Step.learn(Action("type", "do not save this"), None)
    path = tmp_path / "echo.json"
    save_library({"Test": [step, secret]}, path)
    assert "do not save this" not in path.read_text()
    loaded, slot = load_library(path)["Test"]
    assert slot.action.text == "{input}"
    moved = loaded.resolve(screen(-220))
    assert (round(moved.x * 799 / 1000), round(moved.y * 499 / 1000)) == (239, 155)
    duplicate = screen()
    duplicate[100:210, 100:300] = duplicate[100:210, 360:560]
    for frame in (duplicate, np.zeros_like(duplicate)):
        with pytest.raises(Problem):
            loaded.resolve(frame)
    assert not stable(screen(), screen(-220), target)


def test_echo_walkthrough_and_live_slots(monkeypatch):
    routine = [Step.learn(Action("type", "example"), None)]

    def supply(event):
        event.value = "new value"

    task, notices, actions = simulate(monkeypatch, respond=supply)
    task.execute("Test", routine)
    assert actions == [Action("type", "new value")]
    assert "input" in notices
    task.settings = replace(task.settings, guide=True)
    task.execute("Test", routine)
    assert len(actions) == 1 and "next" in notices


def test_exact_color_and_duplicate(monkeypatch):
    task, notices, actions = simulate(monkeypatch)
    monkeypatch.setattr(planner, "plan", lambda *_: pytest.fail("unexpected model call"))
    task.execute("Circle the blue button")
    assert "mark" in notices and actions == []
    frame = screen()
    cv2.rectangle(frame, (145, 345), (355, 390), (204, 101, 23), -1)
    with pytest.raises(Problem):
        desktop.color_command(frame, "click the blue button")


def test_repeat_guard(monkeypatch):
    task, _, actions = simulate(monkeypatch, automatic=True)
    monkeypatch.setattr(planner, "plan", lambda *_: Action("click", "Details", 575, 310))
    with pytest.raises(Problem, match="repeating"):
        task.execute("Find the price")
    assert len(actions) == 2


def test_shortcut_releases_modifiers_on_cancellation():
    from kestrel.desktop import Desktop

    stop = Event()
    calls = []
    instance = Desktop.__new__(Desktop)
    instance.keys = SimpleNamespace(ctrl="control")

    def press(name):
        calls.append(name)
        stop.set()

    instance.keyboard = SimpleNamespace(
        press=press, release=lambda name: calls.append("up " + name)
    )
    instance.shortcut("ctrl+f", stop)
    assert calls == ["control", "up control"]
