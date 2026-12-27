"""Milo's spoken replies, using the system voice on this computer."""

import re
import subprocess
import sys
from time import monotonic

LIMIT = 600
SAY = ("/usr/bin/say", "-f", "-")
MARKUP = re.compile(r"[*_#\x60>|]+|\[([^\]]*)\]\([^)]*\)")


def plain(text):
    """What a person would read aloud: no markup, links reduced to their labels."""
    text = MARKUP.sub(lambda m: m[1] or " ", text)
    text = re.sub(r"https?://\S+", "a link", text)
    text = " ".join(text.split())
    if len(text) > LIMIT:
        cut = text.rfind(". ", 0, LIMIT)
        text = text[: cut + 1 if cut > 80 else LIMIT].rstrip() + " The rest is on screen."
    return text


class Mouth:
    """One reply at a time. A new reply or hush() cuts the current one off."""

    GRACE = 1.0  # seconds after speaking during which the microphone may still hear it

    def __init__(self, command=None):
        self.command = command or (SAY if sys.platform == "darwin" else None)
        self.process = None
        self.ended = 0.0

    def speak(self, text):
        self.hush()
        text = plain(text)
        if not text or not self.command:
            return False
        try:
            # Text goes through stdin, never the command line.
            self.process = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.process.stdin.write(text.encode())
            self.process.stdin.close()
        except OSError:
            self.process = None
            return False
        return True

    def speaking(self):
        if self.process is None:
            return False
        if self.process.poll() is None:
            return True
        self.process, self.ended = None, monotonic()
        return False

    def busy(self):
        """Speaking now, or recently enough that the microphone can still be hearing it."""
        return self.speaking() or monotonic() - self.ended < self.GRACE

    def hush(self):
        if self.speaking():
            self.process.terminate()
            self.process, self.ended = None, monotonic()
