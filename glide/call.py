"""Call Glide from a phone: a small web page served by this computer. Off until turned on.

A phone is paired by a one-time code in the link it scans, and from then on proves itself with
its own key; only the hash of that key is kept here. Every request but the page and the pairing
needs the key.
"""

from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from secrets import token_urlsafe
import shutil
import socket
import subprocess
import sys
from threading import BoundedSemaphore, Condition, Event, Lock, Thread
from time import monotonic
from urllib.parse import parse_qs, urlsplit

import cv2
import httpx
import numpy as np

from . import desktop, voice
from .echo import DATA, write_local

PHONES = DATA / "phones.json"
PAGE = Path(__file__).with_name("call.html")
PORT = 47611
WAIT = 20
HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; img-src blob:; connect-src 'self'; "
    "style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",
}


def digest(key):
    return sha256(key.encode()).hexdigest()


def phones():
    try:
        saved = json.loads(PHONES.read_text(encoding="utf8"))
        return {h for h in saved if type(h) is str and len(h) == 64}
    except (OSError, ValueError, TypeError):
        return set()


def address():
    """This computer's address on the local network. Connecting a UDP socket sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
        except OSError:
            pass
    # No default route, as on a network with no internet: ask for this host's own addresses.
    try:
        found = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        found = []
    return next((ip for ip in found if not ip.startswith("127.")), "127.0.0.1")


def tunnel_ready():
    """Apps opened from Finder do not get Homebrew's folders on PATH."""
    return shutil.which("cloudflared") or next(
        (
            str(path)
            for path in (Path(p, "cloudflared") for p in ("/opt/homebrew/bin", "/usr/local/bin"))
            if path.is_file()
        ),
        None,
    )


class Server(ThreadingHTTPServer):
    """Caps open connections so strangers on the network cannot use up threads and sockets."""

    daemon_threads = True

    def __init__(self, *args):
        super().__init__(*args)
        self.room = BoundedSemaphore(48)

    def process_request(self, request, client):
        if not self.room.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client)
        except BaseException:
            # The worker never started, so it will not give the slot back itself.
            self.room.release()
            raise

    def process_request_thread(self, request, client):
        try:
            super().process_request_thread(request, client)
        finally:
            self.room.release()


class Call:
    """The server, what the phone is shown, and the phones allowed to call."""

    def __init__(self, send, anywhere=False, port=PORT, snap=desktop.capture):
        self.send = send  # send(kind, text) hands "ask", "approve" and "stop" to the app
        self.snap = snap
        self.anywhere = anywhere
        self.known = phones()
        self.code = token_urlsafe(24)
        self.cond = Condition()
        self.state = {
            "busy": False,
            "status": "",
            "text": "",
            "approve": "",
            "heard": "",
            "step": 0,
        }
        self.version = 1
        self.jpeg = b""
        self.shot = 0
        self.wanted = self.seen = -1e9
        self.closing = Event()
        self.hearing = Lock()
        self.recognizer = self.decoder = None
        self.link = ""
        self.problem = ""
        self.helper = self.awake = None
        host = "127.0.0.1" if anywhere else "0.0.0.0"
        try:
            self.server = Server((host, port), partial_handler(self))
        except OSError:
            self.server = Server((host, 0), partial_handler(self))
        self.port = self.server.server_address[1]
        Thread(target=self.server.serve_forever, daemon=True).start()
        Thread(target=self.watch, daemon=True).start()
        if anywhere:
            Thread(target=self.tunnel, daemon=True).start()
        else:
            self.link = f"http://{address()}:{self.port}"
        if sys.platform == "darwin":
            # A sleeping display cannot be captured or clicked. -w ends it with Glide, however
            # Glide ends.
            self.awake = subprocess.Popen(["caffeinate", "-di", "-w", str(os.getpid())])

    # ---- app side ---------------------------------------------------------------------------

    def invite(self):
        """The link a new phone scans. The code after # never reaches a server log."""
        return f"{self.link}/#{self.code}" if self.link else ""

    def live(self):
        return monotonic() - self.seen < WAIT + 10

    def tell(self, **fields):
        with self.cond:
            if any(self.state.get(k) != v for k, v in fields.items()):
                self.state.update(fields)
                self.version += 1
                self.cond.notify_all()

    def forget(self):
        # A forgotten phone may have seen the unused code on the screen it was watching.
        self.code = token_urlsafe(24)
        self.known.clear()
        write_local(PHONES, [])

    def close(self):
        self.closing.set()
        with self.cond:
            self.cond.notify_all()
        for process in (self.helper, self.awake):
            if process:
                process.terminate()
        self.server.shutdown()
        self.server.server_close()

    # ---- background -------------------------------------------------------------------------

    def tunnel(self):
        """An encrypted public address from cloudflared, which prints it once it is up."""
        try:
            self.helper = subprocess.Popen(
                [
                    tunnel_ready() or "cloudflared",
                    "tunnel",
                    "--no-autoupdate",
                    "--url",
                    f"http://127.0.0.1:{self.port}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )
            found, started = "", False
            for line in self.helper.stderr:
                match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                found = match.group() if match else found
                if found and not started and "Registered tunnel connection" in line:
                    started = True
                    Thread(target=self.publish, args=(found,), daemon=True).start()
            if not self.closing.is_set():
                self.link = ""
                self.problem = "The connection for calling from anywhere stopped. Turn it on again."
                self.send("ready", "")
        except OSError:
            self.problem = "Could not start cloudflared."
            self.send("ready", "")

    def publish(self, link):
        """Show the link once its new name resolves, so the first scan does not fail.

        Asked of a public resolver: this computer's own may remember that the name was missing.
        """
        for _ in range(90):
            try:
                answer = httpx.get(
                    "https://cloudflare-dns.com/dns-query",
                    params={"name": urlsplit(link).hostname, "type": "A"},
                    headers={"accept": "application/dns-json"},
                    timeout=5,
                ).json()
                if answer.get("Answer"):
                    break
            except (httpx.HTTPError, ValueError):
                pass
            if self.closing.wait(1):
                return
        self.link = link
        self.send("ready", "")

    def watch(self):
        """Capture the screen for the phone, only while one is looking."""
        try:
            while not self.closing.is_set():
                if monotonic() - self.wanted > 6:
                    desktop.release()
                    self.closing.wait(0.25)
                    continue
                try:
                    frame = self.snap()
                    height, width = frame.shape[:2]
                    if width > 960:
                        frame = cv2.resize(
                            frame, (960, height * 960 // width), interpolation=cv2.INTER_AREA
                        )
                    data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 60])[1].tobytes()
                except Exception:
                    self.closing.wait(1)
                    continue
                with self.cond:
                    if data != self.jpeg:
                        self.jpeg = data
                        self.shot += 1
                        self.cond.notify_all()
                self.closing.wait(0.2)
        finally:
            desktop.release()

    def hear(self, samples, rate, end):
        """Speech from the phone is recognised here, by the same offline voice pack."""
        with self.hearing:
            if self.decoder is None:
                # Switch models between phone mic sessions, never mid-utterance.
                if self.recognizer is None or (self.recognizer[1] is None and voice.upgraded()):
                    self.recognizer = voice.load()
                self.decoder = voice.Decoder(self.recognizer, self.heard)
            if len(samples):
                self.decoder.feed(samples, rate)
            if end:
                # Enough silence for the recogniser to close the phrase.
                self.decoder.feed(np.zeros(rate, np.float32), rate)
                self.decoder = None
                self.tell(heard="")

    def heard(self, text, final):
        self.tell(heard="" if final else "Listening…")
        if final:
            self.send("ask", text)


def partial_handler(call):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 30  # an idle or stalled connection gives its slot back

        def log_message(self, *args):
            pass

        def handle(self):
            # Closing the page cancels both long polls while replies are in flight.
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

        def reply(self, status, body=b"", kind="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            self.send_response(status)
            for name, value in HEADERS.items():
                self.send_header(name, value)
            if body:
                self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def allowed(self):
            scheme, _, key = self.headers.get("Authorization", "").partition(" ")
            if scheme != "Bearer" or not key:
                return False
            mine = digest(key)
            if any([compare_digest(mine, known) for known in tuple(call.known)]):
                call.seen = monotonic()
                return True
            return False

        def body(self, limit):
            try:
                size = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return None
            if not 0 <= size <= limit:
                self.close_connection = True
                return None
            return self.rfile.read(size)

        def since(self, query):
            try:
                return int(query.get("v", ["0"])[0])
            except ValueError:
                return 0

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if url.path == "/":
                return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if url.path not in ("/state", "/frame"):
                return self.reply(404)
            if not self.allowed():
                return self.reply(401)
            have = self.since(query)
            if url.path == "/state":
                with call.cond:
                    call.cond.wait_for(lambda: call.version != have or call.closing.is_set(), WAIT)
                    state = dict(call.state, v=call.version, voice=voice.available())
                call.seen = monotonic()
                return self.reply(200, state)
            deadline = monotonic() + WAIT
            with call.cond:
                while call.shot == have and not call.closing.is_set():
                    left = deadline - monotonic()
                    if left <= 0:
                        break
                    call.wanted = monotonic()
                    call.cond.wait(min(left, 3))
                shot, data = call.shot, call.jpeg
            call.seen = monotonic()
            if shot == have or not data:
                return self.reply(204)
            self.send_response(200)
            for name, value in HEADERS.items():
                self.send_header(name, value)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Shot", str(shot))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            url = urlsplit(self.path)
            if url.path == "/pair":
                data = self.body(512)
                try:
                    code = json.loads(data)["code"]
                except (TypeError, ValueError, KeyError):
                    return self.reply(400)
                if type(code) is not str or not compare_digest(code.encode(), call.code.encode()):
                    return self.reply(403)
                # Each code pairs one phone.
                call.code = token_urlsafe(24)
                key = token_urlsafe(32)
                call.known.add(digest(key))
                write_local(PHONES, sorted(call.known))
                call.send("ready", "")
                return self.reply(200, {"key": key})
            if url.path not in ("/ask", "/approve", "/stop", "/audio"):
                return self.reply(404)
            if not self.allowed():
                return self.reply(401)
            if url.path == "/audio":
                query = parse_qs(url.query)
                data = self.body(1 << 20)
                try:
                    rate = int(query.get("rate", ["16000"])[0])
                except ValueError:
                    rate = 0
                if data is None or not 8000 <= rate <= 96000:
                    return self.reply(400)
                if not self.allowed():
                    return self.reply(401)
                if not voice.available():
                    return self.reply(409)
                samples = (
                    np.frombuffer(data[: len(data) // 2 * 2], "<i2").astype(np.float32) / 32768
                )
                try:
                    call.hear(samples, rate, "end" in query)
                except Exception:
                    return self.reply(409)
                return self.reply(204)
            data = self.body(8192)
            if not self.allowed():
                # Forgotten while the request was still arriving.
                return self.reply(401)
            if url.path == "/approve":
                try:
                    step = json.loads(data)["step"]
                except (TypeError, ValueError, KeyError):
                    return self.reply(400)
                if type(step) is not int:
                    return self.reply(400)
                call.send("approve", str(step))
            elif url.path == "/ask":
                try:
                    text = json.loads(data)["text"]
                except (TypeError, ValueError, KeyError):
                    return self.reply(400)
                if type(text) is not str or not text.strip():
                    return self.reply(400)
                call.send("ask", text.strip()[:1800])
            else:
                call.send(url.path[1:], "")
            return self.reply(204)

    return Handler
