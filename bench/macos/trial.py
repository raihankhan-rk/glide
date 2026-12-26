"""trial.py label "prompt" [--front App] [--wait secs] [--until-idle]
Clicks Glide's pill, types the prompt, presses Return, then records:
time to <App> frontmost, timestamps of every mouse-down seen system-wide, and when the app log goes quiet."""

import argparse
import os
import subprocess
import threading
import time
import json
import Quartz

B = os.environ.get("BENCH") or os.path.dirname(os.path.abspath(__file__))
PX, PY_ = float(os.environ.get("PILL_X", 780)), float(os.environ.get("PILL_Y", 64))
ap = argparse.ArgumentParser()
ap.add_argument("label")
ap.add_argument("prompt")
ap.add_argument("--front")
ap.add_argument("--wait", type=float, default=30)
ap.add_argument("--quiet", type=float, default=0)
ap.add_argument("--notype", action="store_true")
a = ap.parse_args()
build = open(f"{B}/out/current").read().strip()
src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)


def click(x, y):
    for t in (Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp):
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateMouseEvent(src, t, (x, y), 0))
        time.sleep(0.05)


def key(code):
    for d in (True, False):
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateKeyboardEvent(src, code, d))
        time.sleep(0.02)


def text(s):
    for ch in s:
        for d in (True, False):
            e = Quartz.CGEventCreateKeyboardEvent(src, 0, d)
            Quartz.CGEventKeyboardSetUnicodeString(e, 1, ch)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, e)
        time.sleep(0.012)


def front():
    r = subprocess.run(
        "lsappinfo info -only name $(lsappinfo front)", shell=True, capture_output=True, text=True
    ).stdout
    return r.split("=")[-1].strip().strip('"')


clicks = []
armed = [False]


def cb(proxy, typ, ev, ref):
    if armed[0]:
        p = Quartz.CGEventGetLocation(ev)
        clicks.append((time.time(), round(p.x), round(p.y)))
    return ev


def tapper():
    tap = Quartz.CGEventTapCreate(
        Quartz.kCGSessionEventTap,
        Quartz.kCGHeadInsertEventTap,
        Quartz.kCGEventTapOptionListenOnly,
        Quartz.CGEventMaskBit(Quartz.kCGEventLeftMouseDown),
        cb,
        None,
    )
    if not tap:
        print("NO TAP")
        return
    Quartz.CFRunLoopAddSource(
        Quartz.CFRunLoopGetCurrent(),
        Quartz.CFMachPortCreateRunLoopSource(None, tap, 0),
        Quartz.kCFRunLoopCommonModes,
    )
    Quartz.CGEventTapEnable(tap, True)
    Quartz.CFRunLoopRun()


threading.Thread(target=tapper, daemon=True).start()
if not a.notype:
    click(PX, PY_)
    time.sleep(0.9)
    text(a.prompt)
    time.sleep(0.5)
log = f"{B}/out/app-{build}.log"
size0 = os.path.getsize(log)
armed[0] = True
t0 = time.time()
key(36)
tf = None
end = t0 + a.wait
while time.time() < end:
    if a.front and tf is None and front() == a.front:
        tf = time.time()
        if not a.quiet:
            break
    if a.quiet:
        m = os.path.getmtime(log)
        if (
            os.path.getsize(log) > size0
            and time.time() - m > a.quiet
            and time.time() - t0 > a.quiet
        ):
            break
    time.sleep(0.03)
lines = open(log).read()[size0:].splitlines()
last = float(lines[-1].split()[0]) if lines else None
res = dict(
    build=build,
    label=a.label,
    prompt=a.prompt,
    t0=round(t0, 3),
    front=round(tf - t0, 3) if tf else None,
    clicks=[(round(c[0] - t0, 3), c[1], c[2]) for c in clicks],
    n_inputs=sum(" input " in line for line in lines),
    n_capture=sum(" capture " in line for line in lines),
    last_log=round(last - t0, 3) if last else None,
    front_now=front(),
)
print(json.dumps(res))
open(f"{B}/out/runs.jsonl", "a").write(json.dumps(res) + "\n")
