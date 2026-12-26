"""Lets a coding agent (Claude Code, Codex, Cursor) see and drive this desktop through Glide.

Speaks the Model Context Protocol over stdin and stdout, one JSON message per line. The agent's
commands run through the same engine as Glide's own: risky steps still wait for Approve on the
pill, the user's hand on the mouse still stops the run, and there is no tool that approves.
"""

import json
import sys
from threading import Event, Lock, Thread

from . import desktop, providers
from .actions import Action, Problem

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
COMMANDS = """One command per line, run in order; write several when their targets are all visible:
click X Y name | double X Y name | right X Y name | move X Y | drag X1 Y1 X2 Y2
scroll N (positive is up, 1..12) | type "text" | key cmd+t | open AppName | wait
circle X Y note | arrow X1 Y1 X2 Y2 note | box X1 Y1 X2 Y2 note | label X Y note
point X Y note | highlight X1 Y1 X2 Y2 note | underline X1 Y1 X2 Y2 note
Coordinates are integers 0..1000 across the screenshot (0 0 is the top left). Name the exact
visible target after the coordinates, for example: click 412 288 Compose button."""
SHOT = {"type": "boolean", "description": "Return a screenshot taken after the commands ran."}
TOOLS = [
    {
        "name": "glide_see",
        "description": "Take a screenshot of the user's main display.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "glide_act",
        "description": "Run mouse and keyboard commands on the user's desktop, or draw on it. "
        "Risky clicks wait for the user to approve on the desktop. " + COMMANDS,
        "inputSchema": {
            "type": "object",
            "properties": {"commands": {"type": "string"}, "screenshot": SHOT},
            "required": ["commands"],
        },
    },
    {
        "name": "glide_do",
        "description": "Hand a whole desktop task to Glide's own fast vision model, in plain "
        "words, and get its result. Quicker than many glide_act calls for click-heavy work.",
        "inputSchema": {
            "type": "object",
            "properties": {"request": {"type": "string"}, "screenshot": SHOT},
            "required": ["request"],
        },
    },
    {
        "name": "glide_stop",
        "description": "Stop whatever Glide is doing and release the mouse and keyboard.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def wires():
    """stdin and stdout, which a windowed Windows build does not hand to Python."""
    source, sink = sys.stdin, sys.stdout
    if sys.platform == "win32" and (source is None or sink is None):
        import ctypes
        import msvcrt
        import os

        handle = ctypes.windll.kernel32.GetStdHandle
        handle.restype = ctypes.c_void_p
        source = open(msvcrt.open_osfhandle(handle(-10), os.O_RDONLY), encoding="utf-8")
        sink = open(msvcrt.open_osfhandle(handle(-11), 0), "w", encoding="utf-8")
    return source, sink


class Job:
    """One request from the agent, run on the desktop by the app."""

    def __init__(self, prompt, script=None):
        self.prompt = prompt
        self.script = script
        self.frame = None
        self.ready = Event()
        self.reply = ""
        self.error = False

    def settle(self, reply, error):
        if not self.ready.is_set():
            self.reply, self.error = reply, error
            self.ready.set()


def script(text):
    """Every line is checked before the first one runs."""
    lines = [line.strip() for line in str(text).splitlines() if line.strip()]
    if not 0 < len(lines) <= 60:
        raise Problem("Send between 1 and 60 commands.")
    for line in lines:
        if Action.line(line).kind in ("ask", "done", "say", "chase"):
            raise Problem(f"Not available to agents: {line.split()[0]}")
    return lines


def look():
    try:
        # Controller.start clears marks before checking the next click against this frame.
        return desktop.capture(exclude_marks=True)
    finally:
        desktop.release()


class Server:
    def __init__(self, submit, stop, ready, source=None, sink=None):
        """submit(job) and stop() are called off the main thread."""
        self.submit, self.stop, self.ready = submit, stop, ready
        self.source = source or sys.stdin
        self.sink = sink or sys.stdout
        self.lock = Lock()
        self.seen = None
        # Requests that drive the desktop: True once their job is submitted, None once cancelled.
        self.running = {}
        self.gate = Lock()

    def picture(self):
        self.seen = look()
        return {"type": "image", "data": providers.jpeg(self.seen), "mimeType": "image/jpeg"}

    def send(self, message):
        with self.lock:
            self.sink.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            self.sink.flush()

    def serve(self):
        for line in self.source:
            try:
                message = json.loads(line)
                method, ident = message.get("method"), message.get("id")
            except (ValueError, AttributeError):
                self.send({"id": None, "error": {"code": -32700, "message": "Parse error"}})
                continue
            params = message.get("params")
            params = params if isinstance(params, dict) else {}
            if ident is None:
                # A cancelled request must not keep clicking and typing.
                asked = params.get("requestId")
                if method == "notifications/cancelled" and isinstance(asked, (str, int)):
                    with self.gate:
                        if asked in self.running:
                            # Only a request whose own job is under way may stop the desktop.
                            if self.running[asked]:
                                self.stop()
                            self.running[asked] = None
                continue
            if method == "initialize":
                asked = params.get("protocolVersion")
                result = {
                    "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "glide", "version": "0.10.0"},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                # On its own thread, so glide_stop is heard while a run is under way.
                if params.get("name") in ("glide_act", "glide_do") and isinstance(
                    ident, (str, int)
                ):
                    self.running[ident] = False
                Thread(target=self.answer, args=(ident, params), daemon=True).start()
                continue
            else:
                self.send({"id": ident, "error": {"code": -32601, "message": "Method not found"}})
                continue
            self.send({"id": ident, "result": result})

    def answer(self, ident, params):
        try:
            content, error = (
                self.call(params.get("name"), params.get("arguments") or {}, ident),
                False,
            )
        except Problem as exc:
            content, error = [{"type": "text", "text": str(exc)}], True
        except Exception:
            content, error = [{"type": "text", "text": "Desktop unavailable."}], True
        if isinstance(ident, (str, int)):
            self.running.pop(ident, None)
        self.send({"id": ident, "result": {"content": content, "isError": error}})

    def call(self, name, args, ident=None):
        if not isinstance(args, dict):
            raise Problem("Arguments must be an object.")
        if name == "glide_see":
            return [self.picture()]
        if name == "glide_stop":
            self.stop()
            return [{"type": "text", "text": "Stopped."}]
        if name == "glide_act":
            lines = script(args.get("commands", ""))
            job = Job(f"Agent   ·   {len(lines)} command{'s' if len(lines) > 1 else ''}", lines)
        elif name == "glide_do":
            request = str(args.get("request", "")).strip()
            if not 0 < len(request) <= 1200:
                raise Problem("Describe the task in up to 1200 characters.")
            if not self.ready():
                raise Problem("Glide has no model set. Choose one in Glide's Settings.")
            job = Job(request)
        else:
            raise Problem("Unknown tool.")
        tracked = isinstance(ident, (str, int)) and ident in self.running
        with self.gate:
            if tracked:
                if self.running[ident] is None:
                    raise Problem("Cancelled.")
                self.running[ident] = True
            if job.script:
                # Used once: a second batch planned on the same screenshot is checked against now.
                job.frame, self.seen = self.seen, None
            self.submit(job)
        job.ready.wait()
        if tracked:
            with self.gate:
                self.running[ident] = self.running[ident] and False
        if job.error:
            raise Problem(job.reply)
        content = [{"type": "text", "text": job.reply}]
        if args.get("screenshot", name == "glide_act"):
            Event().wait(0.15)  # let the app redraw
            content.append(self.picture())
        return content
