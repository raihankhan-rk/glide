"""What Glide needs in order to work, checked for real: each line is something tried just now."""

from dataclasses import dataclass
import sys
from time import perf_counter

import httpx

from . import desktop, providers, voice
from .actions import Problem

GOOGLE = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1"


@dataclass
class Check:
    name: str
    state: str  # good, bad, or off for something optional that is not in use
    detail: str
    fix: str = ""
    go: str = ""


def sight():
    try:
        return desktop.capture().size > 0
    except Exception:
        return False
    finally:
        desktop.release()


def microphone():
    try:
        import sounddevice as sd

        return str(sd.query_devices(kind="input")["name"])
    except Exception:
        return ""


def gemini(key):
    """Milliseconds Google took to accept the key."""
    started = perf_counter()
    try:
        response = httpx.get(GOOGLE, headers={"x-goog-api-key": key}, timeout=6)
    except httpx.HTTPError:
        raise Problem("Could not reach Google") from None
    if response.status_code != 200:
        raise Problem("Google did not accept the key")
    return (perf_counter() - started) * 1000


def survey(settings, shortcuts, calling, probe=True):
    """Runs off the main thread. With probe off, nothing is sent over the network."""
    control, screen = desktop.permissions()
    hotkey = "Control + Option + Space" if sys.platform == "darwin" else "Control + Alt + Space"
    checks = [
        Check(
            "Screen Recording",
            "good" if screen and sight() else "bad",
            "Glide can see the screen" if screen else "Glide cannot see the screen",
            "" if screen else "Allow…",
            "access",
        ),
        Check(
            "Accessibility",
            "good" if control else "bad",
            "Glide can click and type" if control else "Glide cannot click or type",
            "" if control else "Allow…",
            "access",
        ),
        Check(
            "Shortcuts",
            "good" if shortcuts else "bad",
            f"{hotkey} opens Glide" if shortcuts else "Not listening for keys. Reopen Glide.",
        ),
    ]
    name = providers.PROVIDERS[settings.provider]["name"]
    model = settings.models.get(settings.provider) or "no model chosen"
    if not providers.ready(settings):
        checks.append(Check("Model", "bad", f"{name} has no key yet", "Set up", "model"))
    else:
        try:
            took = f"   ·   answers in {providers.reach(settings):.0f} ms" if probe else ""
            checks.append(Check("Model", "good", f"{name}   ·   {model}{took}", "", "model"))
        except Problem as exc:
            checks.append(Check("Model", "bad", f"{name}: {exc}", "Open", "model"))
    device = microphone()
    checks.append(Check("Microphone", "good" if device else "bad", device or "No microphone found"))
    if voice.available():
        heard = "Listening for “Hey Glide”" if settings.wake else "Installed"
        checks.append(Check("Voice pack", "good", f"{heard}   ·   speech stays on this computer"))
    else:
        checks.append(Check("Voice pack", "off", "Not downloaded", "Download", "voice"))
    key = providers.key("gemini")
    if not settings.live:
        checks.append(Check("Live voice", "off", "Off", "Set up", "voice"))
    elif not key:
        checks.append(Check("Live voice", "bad", "No Gemini key yet", "Set up", "voice"))
    else:
        try:
            took = f"   ·   key accepted in {gemini(key):.0f} ms" if probe else ""
            checks.append(Check("Live voice", "good", f"Gemini Live{took}"))
        except Problem as exc:
            checks.append(Check("Live voice", "bad", str(exc), "Open", "voice"))
    states = {
        "off": Check("Call Glide", "off", "Off", "Set up", "call"),
        "on": Check("Call Glide", "good", "On, waiting for your phone"),
        "phone": Check("Call Glide", "good", "Your phone is connected"),
    }
    checks.append(states[calling])
    return checks


def summary(checks):
    broken = sum(c.state == "bad" for c in checks)
    if not broken:
        return "Everything Glide needs is working."
    return f"{broken} thing{'s' if broken > 1 else ''} need{'' if broken > 1 else 's'} attention."
