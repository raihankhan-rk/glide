"""One opt-in call at a time, served by this desktop. Pairing expires with the call."""

from base64 import b64encode
from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from secrets import token_bytes, token_urlsafe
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
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import desktop, voice

INVITE_SECONDS = 60
IDLE_SECONDS = 90
SESSION_SECONDS = 3600
PAGE = Path(__file__).with_name("call.html")
PORT = 47611
WAIT = 20
HEADERS = {
    "Cache-Control": "no-store, no-transform",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def digest(key):
    return sha256(key.encode()).hexdigest()


def seal(cipher, data, context):
    iv = token_bytes(12)
    return iv + cipher.encrypt(iv, data, context)


def unseal(cipher, packet, context):
    if len(packet) < 28:
        raise InvalidTag
    return cipher.decrypt(packet[:12], packet[12:], context)


class Phone:
    """Only the active connection owns a decoder, credentials and message sequence."""

    def __init__(self, key, encrypted):
        self.cipher = AESGCM(key.encode()) if encrypted else None
        self.key_hash = digest(key)
        self.started = self.seen = monotonic()
        self.sequence = {}
        self.decoder = None
        self.stream = None

    def expired(self):
        now = monotonic()
        return now - self.started >= SESSION_SECONDS or now - self.seen >= IDLE_SECONDS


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
    """The server, what the phone is shown, and the current phone."""

    def __init__(self, send, anywhere=False, port=PORT, snap=desktop.capture, parakeet=False):
        self.send = send
        self.snap = snap
        self.anywhere = anywhere
        self.parakeet = parakeet
        self.phone = None
        self.rotate()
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
        self.wanted = -1e9
        self.closing = Event()
        self.hearing = Lock()
        self.recognizer = self.model = None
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

    def rotate(self):
        self.code = token_urlsafe(24)
        self.expires = monotonic() + INVITE_SECONDS

    def invite(self):
        with self.cond:
            if not self.link or self.phone or self.closing.is_set():
                return ""
            return f"{self.link}/#{self.code}"

    def pair(self, data):
        # Only the invitation fragment contains the wrapping key. It never goes into
        # a tunnel request. Spend it under the same lock that checks the proof.
        with self.cond:
            if self.phone or self.closing.is_set() or monotonic() >= self.expires:
                return None
            key = token_urlsafe(24)
            if self.anywhere:
                invitation = AESGCM(self.code.encode())
                if unseal(invitation, data, b"pair") != b"Glide":
                    return None
                result = seal(invitation, key.encode(), b"paired" + data[:12])
            else:
                code = json.loads(data)["code"]
                if not isinstance(code, str) or not compare_digest(
                    code.encode(), self.code.encode()
                ):
                    return None
                result = {"key": key}
            self.phone = Phone(key, self.anywhere)
            self.code = ""
            self.send(None, "ready", "")
            return result

    def active(self, phone):
        return bool(
            phone and self.phone is phone and not self.closing.is_set() and not phone.expired()
        )

    def live(self):
        phone = self.phone
        return self.active(phone) and monotonic() - phone.seen < WAIT + 10

    def expire(self):
        with self.cond:
            if self.phone:
                if not self.phone.expired():
                    return
                self.forget()
            elif monotonic() >= self.expires:
                self.rotate()
            else:
                return
            self.send(None, "ready", "")

    def tell(self, **fields):
        with self.cond:
            if fields.get("approve") and self.phone:
                self.phone.stream = None
                fields["heard"] = ""
            if any(self.state.get(k) != v for k, v in fields.items()):
                self.state.update(fields)
                self.version += 1
                self.cond.notify_all()

    def forget(self):
        with self.cond:
            self.phone = None
            self.rotate()
            self.wanted = -1e9
            self.jpeg = b""
            self.shot = 0
            self.tell(heard="", transcript="", reply_id=0)
            self.cond.notify_all()

    def close(self):
        self.closing.set()
        self.forget()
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
            if self.closing.is_set():
                self.helper.terminate()
                return
            found, started = "", False
            for line in self.helper.stderr:
                match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                found = match.group() if match else found
                if found and not started and "Registered tunnel connection" in line:
                    started = True
                    Thread(target=self.publish, args=(found,), daemon=True).start()
            if not self.closing.is_set():
                self.forget()
                self.link = ""
                self.problem = "The connection for calling from anywhere stopped. Turn it on again."
                self.send(None, "ready", "")
        except OSError:
            self.problem = "Could not start cloudflared."
            self.send(None, "ready", "")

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
        if self.closing.is_set() or self.problem:
            return
        with self.cond:
            self.rotate()
            self.link = link
        self.send(None, "ready", "")

    def watch(self):
        """Capture the screen for the phone, only while one is looking."""
        try:
            while not self.closing.is_set():
                self.expire()
                phone = self.phone
                if not phone or monotonic() - self.wanted > 6:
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
                    if self.active(phone) and data != self.jpeg:
                        self.jpeg = data
                        self.shot += 1
                        self.cond.notify_all()
                self.closing.wait(0.2)
        finally:
            desktop.release()

    def hear(self, phone, samples, rate, stream, end, sequence):
        """Decode short, ordered microphone packets. Never mix two mic activations."""
        with self.hearing:
            with self.cond:
                if (
                    not self.active(phone)
                    or self.state["approve"]
                    or sequence <= phone.sequence.get("/stop", 0)
                ):
                    return
                if phone.stream != stream:
                    phone.decoder = None
                    phone.stream = stream
                    self.tell(heard="", transcript="")
            if phone.decoder is None:
                if end and not len(samples):
                    return
                model = (voice.upgraded(), self.parakeet and voice.has_parakeet())
                if self.recognizer is None or self.model != model:
                    self.recognizer = voice.load(parakeet=model[1])
                    self.model = model

                def heard(text, final):
                    with self.cond:
                        if not self.active(phone) or phone.stream != stream:
                            return
                        if not final:
                            self.tell(heard=text)
                            return
                        command = voice.wake(text)
                        if command is None:
                            command = text.strip()
                        self.tell(heard="", transcript=command or "Listening…")
                        if command:
                            self.send(phone, "speech", command)

                phone.decoder = voice.Decoder(self.recognizer, heard)
            if len(samples):
                phone.decoder.feed(samples, rate)
            if end:
                phone.decoder.feed(np.zeros(rate, np.float32), rate)
                phone.decoder = None
                if self.active(phone):
                    self.tell(heard="")


def partial_handler(call):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 30

        def log_message(self, *args):
            pass

        def handle(self):
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                self.close_connection = True

        def reply(self, status, body=b"", kind="application/json", shot=None):
            if isinstance(body, dict):
                body = json.dumps(body).encode()
            self.send_response(status)
            for name, value in HEADERS.items():
                self.send_header(name, value)
            if kind.startswith("text/html"):
                script = body.split(b"<script>", 1)[1].split(b"</script>", 1)[0]
                expected = b64encode(sha256(script).digest()).decode()
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'none'; img-src blob:; connect-src 'self'; "
                    f"style-src 'unsafe-inline'; script-src 'sha256-{expected}'; "
                    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
                )
            if shot is not None:
                self.send_header("X-Shot", str(shot))
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def body(self, limit):
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= limit or "Transfer-Encoding" in self.headers:
                raise ValueError
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError
            return data

        def do_GET(self):
            if self.path == "/":
                page = (
                    PAGE.read_text(encoding="utf-8")
                    .encode()
                    .replace(b"__TUNNEL__", b"true" if call.anywhere else b"false")
                )
                return self.reply(200, page, "text/html; charset=utf-8")
            if call.anywhere:
                return self.reply(401)
            self.dispatch(b"")

        def do_POST(self):
            try:
                if self.path == "/pair":
                    result = call.pair(self.body(512))
                    if result is None:
                        return self.reply(403)
                    return self.reply(
                        200,
                        result,
                        "application/octet-stream" if call.anywhere else "application/json",
                    )
                self.dispatch(self.body((1 << 20) if self.path.startswith("/audio?") else 8192))
            except InvalidTag:
                self.reply(403)
            except (ValueError, TypeError, KeyError):
                self.close_connection = True
                self.reply(400)

        def dispatch(self, data):
            url = urlsplit(self.path)
            path = url.path
            sequence = 0
            if path not in ("/state", "/frame", "/ask", "/approve", "/stop", "/audio", "/leave"):
                return self.reply(404)
            phone = call.phone
            if not call.active(phone):
                return self.reply(401)
            if call.anywhere:
                # Bind the encrypted payload to its destination and reject repeats.
                # Independent counters let long polls and voice travel concurrently.
                sequence = int(self.headers.get("X-Sequence", "0"))
                if sequence <= 0:
                    return self.reply(401)
                context = f"{sequence} {self.path}".encode()
                request_iv = data[:12]
                try:
                    data = unseal(phone.cipher, data, context)
                except InvalidTag:
                    return self.reply(401)
            else:
                scheme, _, key = self.headers.get("Authorization", "").partition(" ")
                if scheme != "Bearer" or not compare_digest(digest(key), phone.key_hash):
                    return self.reply(401)
                if (self.command == "GET") != (path in ("/state", "/frame")):
                    return self.reply(405)
            # Commit the sequence atomically, keeping socket writes outside the lock.
            with call.cond:
                if not call.active(phone):
                    error = 401
                elif call.anywhere and sequence <= phone.sequence.get(path, 0):
                    error = 409
                else:
                    error = None
                    phone.sequence[path] = sequence
                    phone.seen = monotonic()
            if error:
                return self.reply(error)

            query = parse_qs(url.query)
            if path in ("/state", "/frame"):
                status, body, shot = self.poll(phone, path, query)
            else:
                status, body, shot = self.action(phone, path, query, data, sequence), b"", None
            if status == 401 or (path != "/leave" and not call.active(phone)):
                return self.reply(401)
            if call.anywhere:
                # Authenticate the result (including empty acknowledgements) against
                # this particular request, not just the session.
                context = b"reply" + request_iv
                result = f"{status} {shot or 0}\n".encode() + body
                return self.reply(
                    200, seal(phone.cipher, result, context), "application/octet-stream"
                )
            return self.reply(status, body, "image/jpeg" if shot else "application/json", shot)

        def poll(self, phone, path, query):
            try:
                have = int(query.get("v", ["0"])[0])
            except ValueError:
                have = 0
            with call.cond:
                if path == "/state":
                    call.cond.wait_for(lambda: call.version != have or not call.active(phone), WAIT)
                    state = dict(call.state, v=call.version, voice=voice.available())
                    return 200, json.dumps(state).encode(), None
                deadline = monotonic() + WAIT
                while call.shot == have and call.active(phone):
                    left = deadline - monotonic()
                    if left <= 0:
                        break
                    call.wanted = monotonic()
                    call.cond.wait(min(left, 3))
                if call.shot == have or not call.jpeg:
                    return 204, b"", None
                return 200, call.jpeg, call.shot

        def action(self, phone, path, query, data, sequence):
            if path == "/audio":
                rate = int(query.get("rate", ["16000"])[0])
                stream = query.get("stream", [""])[0]
                if not 8000 <= rate <= 96000 or len(data) % 2 or not 1 <= len(stream) <= 64:
                    return 400
                if not call.anywhere or not voice.available():
                    return 409
                samples = np.frombuffer(data, "<i2").astype(np.float32) / 32768
                try:
                    call.hear(phone, samples, rate, stream, "end" in query, sequence)
                except Exception:
                    phone.decoder = None
                    return 409
                return 204
            with call.cond:
                if not call.active(phone):
                    return 401
                if path in ("/ask", "/approve") and sequence < phone.sequence.get("/stop", 0):
                    return 409
                if path == "/approve":
                    step = json.loads(data)["step"]
                    if type(step) is not int:
                        return 400
                    call.send(phone, "approve", str(step))
                elif path == "/ask":
                    text = json.loads(data)["text"]
                    if not isinstance(text, str) or not text.strip():
                        return 400
                    call.tell(heard="", transcript=text.strip()[:1800])
                    call.send(phone, "ask", text.strip()[:1800])
                elif path == "/leave":
                    call.forget()
                    call.send(None, "ready", "")
                else:
                    phone.stream = None
                    call.tell(heard="")
                    call.send(phone, "stop", "")
                return 204

    return Handler
