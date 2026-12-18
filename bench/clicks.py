"""Clicks-per-minute benchmark. The test window counts its own hits and misses.

  reflex   one square lights up at a time on a 16x16 grid; Glide's chase reflex clicks it.
           No model is in the loop after the first command.
  burst    a board of targets; a stand-in model server streams one click per target with the
           first-token delay and token rate you choose, then the board reshuffles (a new look).
           This measures Glide's loop, not any real provider.
  model    the same board, driven by the provider and model saved in Glide's settings.

Run:  uv run python bench/clicks.py reflex --seconds 30
"""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import random
import sys
from threading import Event, Thread
import time

from PySide6.QtCore import QMetaObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from glide import desktop
from glide.app import read_settings
from glide.engine import Run, Settings

TARGET = QColor("#ff3b6b")


class Board(QWidget):
    def __init__(self, mode, targets):
        super().__init__(None, Qt.FramelessWindowHint)
        self.mode, self.count = mode, targets
        self.hits = self.misses = self.rounds = 0
        self.started = None
        self.cells = []
        self.setStyleSheet("background:#f5f5f7")
        # The menu bar and Dock sit above ordinary windows, so stay inside the free area.
        self.setGeometry(QApplication.primaryScreen().availableGeometry())
        self.shuffle()

    def grid(self):
        n = 16
        side = min(self.width(), self.height() - 80) / n
        left, top = (self.width() - side * n) / 2, 60 + (self.height() - 80 - side * n) / 2
        return n, side, left, top

    def shuffle(self):
        n, side, left, top = self.grid()
        old = set(self.cells)
        free = [(c, r) for c in range(n) for r in range(n) if (c, r) not in old]
        self.cells = random.sample(free, 1 if self.mode == "reflex" else self.count)
        self.rounds += 1
        self.update()

    def rect(self, cell):
        n, side, left, top = self.grid()
        return QRectF(left + cell[0] * side + 3, top + cell[1] * side + 3, side - 6, side - 6)

    def points(self):
        """Target centres in the 0..1000 space the model uses, which spans the whole screen."""
        screen = QApplication.primaryScreen().geometry()
        return [
            (
                round(1000 * (self.x() + r.center().x() - screen.x()) / (screen.width() - 1)),
                round(1000 * (self.y() + r.center().y() - screen.y()) / (screen.height() - 1)),
            )
            for r in map(self.rect, self.cells)
        ]

    def mousePressEvent(self, event):
        if self.started is None:
            self.started = time.perf_counter()
        hit = next((c for c in self.cells if self.rect(c).contains(event.position())), None)
        if hit is None:
            self.misses += 1
            return
        self.hits += 1
        self.last = time.perf_counter()
        self.cells.remove(hit)
        if not self.cells:
            self.shuffle()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        n, side, left, top = self.grid()
        p.setPen(Qt.NoPen)
        for c in range(n):
            for r in range(n):
                p.setBrush(TARGET if (c, r) in self.cells else QColor("#e6e6eb"))
                p.drawRoundedRect(self.rect((c, r)), 6, 6)
        p.setPen(QColor("#1d1d1f"))
        p.drawText(24, 36, f"hits {self.hits}   misses {self.misses}")
        p.end()


def stand_in(board, delay, rate, looks):
    """An OpenAI-style streaming endpoint that reads the answers straight off the board."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        seen = 0

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            Handler.seen += 1
            lines = (
                ['done "finished"']
                if Handler.seen > looks
                else [f"click {x} {y} red square" for x, y in board.points()]
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            time.sleep(delay)
            for line in lines:
                # About seven tokens per click line.
                time.sleep(7 / rate)
                chunk = {"choices": [{"delta": {"content": line + "\n"}}]}
                data = f"data: {json.dumps(chunk)}\n\n".encode()
                self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/v1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["reflex", "burst", "model"])
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--targets", type=int, default=10)
    ap.add_argument("--delay", type=float, default=0.6, help="burst: seconds to first token")
    ap.add_argument("--rate", type=float, default=150, help="burst: tokens per second")
    ap.add_argument("--looks", type=int, default=20)
    args = ap.parse_args()
    app = QApplication(sys.argv)
    board = Board(args.mode, args.targets)
    board.show()
    device = desktop.Desktop()
    # The board is Glide's own window here, which the app refuses to control on macOS and Windows.
    desktop.foreground = lambda: True
    stop = Event()
    result = {}

    def work():
        time.sleep(0.8)
        began = time.perf_counter()
        try:
            if args.mode == "reflex":
                x, y = board.points()[0]
                from glide.actions import Action

                device.chase(
                    Action("chase", "red square", x, y), stop, lambda n: None, args.seconds
                )
            else:
                settings = read_settings() if args.mode == "model" else Settings(provider="custom")
                if args.mode == "burst":
                    settings.base = stand_in(board, args.delay, args.rate, args.looks)
                    settings.models["custom"] = "stand-in"
                run = Run(device, settings, lambda e: e.ready.set())
                run.stop = stop
                result["reply"] = run.execute(
                    "Click every red square. When none are left you are done."
                    if args.mode == "model"
                    else "Click every red square."
                )
        except Exception as exc:
            result["reply"] = f"{type(exc).__name__}: {exc}"
        result["wall"] = time.perf_counter() - began
        QMetaObject.invokeMethod(app, "quit", Qt.QueuedConnection)

    Thread(target=work, daemon=True).start()
    QTimer.singleShot(int((args.seconds + 3) * 1000) if args.mode != "burst" else 600000, stop.set)
    app.exec()
    active = (board.last - board.started) if board.hits > 1 else 0
    print(
        json.dumps(
            {
                "mode": args.mode,
                "hits": board.hits,
                "misses": board.misses,
                "looks": board.rounds - 1 if args.mode != "reflex" else None,
                "seconds_first_to_last_click": round(active, 2),
                "seconds_total": round(result.get("wall", 0), 2),
                "clicks_per_minute_total": round(60 * board.hits / result["wall"])
                if result.get("wall")
                else None,
                "ms_per_click": round(1000 * active / (board.hits - 1), 1)
                if board.hits > 1
                else None,
                "reply": result.get("reply"),
            }
        )
    )


if __name__ == "__main__":
    main()
