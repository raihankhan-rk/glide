"""The only operations that can reach the desktop."""

from dataclasses import asdict, dataclass
import re
import sys
from urllib.parse import urlsplit

from .navigation import TAB_TARGET, browser_ids, installed_app, routine_web_url, web_url

POINTER = ("click", "double_click", "right_click", "move", "drag", "chase")
MARKS = ("circle", "arrow", "box", "label", "point", "highlight", "underline")
SCRIPT_LINES, SCRIPT_CHARS = 12, 600
PAIRS = ("drag", "arrow", "box", "highlight", "underline")
KINDS = (*POINTER, *MARKS, "type", "key", "scroll", "wait", "ask", "done", "say", "open", "script")
SITES = {
    "youtube": "https://www.youtube.com/",
    "github": "https://github.com/",
    "google": "https://www.google.com/",
    "gmail": "https://mail.google.com/",
    "gmail compose": "https://mail.google.com/mail/?view=cm&fs=1",
    "linkedin": "https://www.linkedin.com/",
    "linkedin messaging": "https://www.linkedin.com/messaging/",
    "stripe": "https://dashboard.stripe.com/",
    "wikipedia": "https://www.wikipedia.org/",
}
REGISTERED = browser_ids()
BROWSERS = {"safari", "chrome", "firefox", "dia", *REGISTERED}
MAC_APPS = {
    **REGISTERED,
    **SITES,
    "safari": "com.apple.Safari",
    "finder": "com.apple.finder",
    "notes": "com.apple.Notes",
    "calendar": "com.apple.iCal",
    "mail": "com.apple.mail",
    "maps": "com.apple.Maps",
    "music": "com.apple.Music",
    "calculator": "com.apple.calculator",
    "textedit": "com.apple.TextEdit",
    "chrome": "com.google.Chrome",
    "dia": "company.thebrowser.dia",
    "firefox": "org.mozilla.firefox",
    "photos": "com.apple.Photos",
    "reminders": "com.apple.reminders",
    "settings": "com.apple.systempreferences",
    "messages": "com.apple.MobileSMS",
}
WIN_APPS = {"calculator": "calc.exe", "notepad": "notepad.exe", "paint": "mspaint.exe"}
APPS = MAC_APPS if sys.platform == "darwin" else WIN_APPS if sys.platform == "win32" else {}
PRIMARY = "cmd" if sys.platform == "darwin" else "ctrl"
KEYS = {
    "enter",
    "space",
    "tab",
    "esc",
    "left",
    "right",
    "up",
    "down",
    "backspace",
    "delete",
    "home",
    "end",
    "page_up",
    "page_down",
    "shift+tab",
    "alt+left",
    "alt+right",
    "ctrl+tab",
    "ctrl+shift+tab",
    "cmd+space",
    "win",
    "cmd+tab",
    "alt+tab",
}
for modifier in ("cmd", "ctrl"):
    for key in (
        "a",
        "b",
        "c",
        "d",
        "f",
        "i",
        "k",
        "l",
        "n",
        "o",
        "p",
        "r",
        "s",
        "t",
        "u",
        "v",
        "w",
        "x",
        "y",
        "z",
        "shift+z",
        "shift+t",
        "shift+g",
        "enter",
        "left",
        "right",
        "up",
        "down",
        "=",
        "-",
        "0",
    ):
        KEYS.add(f"{modifier}+{key}")


def valid_key(chord):
    if chord in KEYS:
        return True
    *modifiers, key = chord.split("+")
    if not set(modifiers) <= {"cmd", "ctrl", "alt", "shift"} or len(set(modifiers)) != len(
        modifiers
    ):
        return False
    if key == "delete" and {"ctrl", "alt"} <= set(modifiers):
        return False
    return bool(
        re.fullmatch(r"f(?:[1-9]|1[0-9]|20)", key)
        or (modifiers and (key in KEYS or re.fullmatch(r"[a-z0-9.,/;'\[\]\\=\x60-]", key)))
    )


class Problem(Exception):
    """A message that is safe to display verbatim."""


def playback_seconds(timestamp):
    if not re.fullmatch(r"(?:\d{1,3}:[0-5]\d|\d{1,2}:[0-5]\d:[0-5]\d)", timestamp):
        raise Problem("Use m:ss or h:mm:ss for the video time.")
    seconds = 0
    for value in timestamp.split(":"):
        seconds = seconds * 60 + int(value)
    return seconds


@dataclass(frozen=True)
class Action:
    kind: str
    text: str = ""
    x: int | None = None
    y: int | None = None
    x2: int | None = None
    y2: int | None = None
    amount: int = 0

    def __post_init__(self):
        if self.kind not in KINDS or not isinstance(self.text, str) or len(self.text) > 1200:
            raise Problem("Unsupported action. Try a smaller step.")
        if any(not c.isprintable() and c != "\n" for c in self.text):
            raise Problem("Unexpected control character.")
        if self.kind in (*POINTER, *MARKS):
            coords = (self.x, self.y)
            if self.kind in PAIRS:
                coords += (self.x2, self.y2)
            if any(type(n) is not int or not 0 <= n <= 1000 for n in coords):
                raise Problem("Target outside the screen.")
        if self.kind == "key" and not valid_key(self.text):
            raise Problem("Unsupported keyboard shortcut.")
        if self.kind == "open":
            name, separator, browser = self.text.partition(" in ")
            address = name.startswith(("https://", "http://")) and web_url(name) == name
            app = name.startswith("app ") and installed_app(name[4:])
            if not (address or app or name.lower() in APPS):
                raise Problem("Use the desktop to open that app.")
            if separator and (
                not (address or name.lower() in SITES)
                or browser not in BROWSERS
                or browser not in APPS
            ):
                raise Problem("Choose a browser installed on this computer.")
        if self.kind == "script" and not self.text.strip():
            raise Problem("Write the AppleScript to run.")
        if self.kind == "script" and (
            len(self.text) > SCRIPT_CHARS or self.text.strip().count("\n") >= SCRIPT_LINES
        ):
            # The approval card shows the whole script, so it has to fit there.
            raise Problem(f"Keep the script to {SCRIPT_LINES} lines and {SCRIPT_CHARS} characters.")
        if self.kind == "type" and (not self.text or "\n" in self.text):
            raise Problem("Type a single line at a time.")
        if self.kind == "scroll" and (
            type(self.amount) is not int or not 1 <= abs(self.amount) <= 12
        ):
            raise Problem("Scroll between 1 and 12 ticks.")

    @classmethod
    def parse(cls, value):
        if not isinstance(value, dict):
            raise Problem("Expected a single action.")
        try:
            return cls(**value)
        except TypeError as exc:
            raise Problem("Invalid action format.") from exc

    def data(self):
        return {
            k: v
            for k, v in asdict(self).items()
            if v is not None and v != "" and (k != "amount" or v)
        }

    def describe(self):
        if self.kind == "key":
            return f"Press {self.text.replace('+', ' + ').title()}"
        if self.kind == "type":
            return f"Type “{self.text}”"
        if self.kind == "scroll":
            return f"Scroll {'up' if self.amount > 0 else 'down'} {abs(self.amount)}"
        if self.kind == "chase":
            return f"Click every target like {self.text or 'this one'}"
        if self.kind in (*MARKS, "ask", "done", "say"):
            return self.text or self.kind.title()
        if self.kind == "script":
            first = self.text.strip().splitlines()[0]
            return f"Run AppleScript: {first[:80]}{'…' if len(self.text) > len(first[:80]) else ''}"
        return f"{self.kind.replace('_', ' ').capitalize()} {self.text}".strip()

    def review(self, confirm="risky", direct=False, *, navigation=""):
        """Keep send shortcuts and named risky targets behind review even for direct input."""
        if self.kind == "script":
            # A script can do anything the user can, so it always asks first.
            return True
        if self.kind == "key" and (
            self.text in ("cmd+enter", "ctrl+enter")
            or (self.text not in KEYS and not selection_key(self.text))
        ):
            return True
        if self.kind == "open":
            target = self.text.partition(" in ")[0]
            if target.startswith("http://"):
                return True
            # An app the user named is routine. One chosen from the screen still asks.
            if target.startswith("app ") and not named_app(target[4:], navigation):
                return True
            if target.startswith("https://") and not direct:
                if not navigation or not routine_web_url(target, navigation):
                    return True
                path = urlsplit(target).path
                if RISKY.search(path.replace("_", "-")) or re.search(
                    r"/(?:auth|oauth|login|logout|download|redirect|invite|unsubscribe|join|"
                    r"grant|revoke|redeem|activate|cancel|connect|disconnect|verify)\b",
                    path,
                    re.I,
                ):
                    return True
        if self.kind in ("click", "double_click", "right_click"):
            label = re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", self.text)
            # Ignore common incidental matches while preserving compound actions
            # such as Preorder, Republish and Uninstall.
            label = re.sub(
                r"\b(?:designs?|assignments?|senders?|posture|information|borders?|shared)\b",
                " ",
                label,
                flags=re.I,
            )
            if RISKY.search(label):
                return True
        return (
            not direct
            and confirm == "all"
            and self.kind not in (*MARKS, "wait", "ask", "done", "say", "move", "scroll")
        )

    @classmethod
    def line(cls, text):
        """Parse one streamed command line. Anything else is rejected, never executed."""
        text = text.strip()
        verb, _, rest = text.partition(" ")
        if verb.lower() == "seek":
            # Translate the time into a normal click so the same target checks,
            # approval policy, guide mode and Echo anchors all still apply.
            match = re.fullmatch(r"(\S+) (\S+) (\d{1,4}) (\d{1,4}) (\d{1,4})", rest.strip())
            if not match:
                raise Problem("Expected seek TIME DURATION LEFT_X RIGHT_X Y.")
            target, duration = map(playback_seconds, match.groups()[:2])
            left, right, y = map(int, match.groups()[2:])
            if not (0 <= target < duration and 0 <= left < right <= 1000):
                raise Problem("Invalid video time or progress bar.")
            x = round(left + (right - left) * target / duration)
            return cls("click", f"Video timeline at {match[1]}", x, y)
        kind = VERBS.get(verb.lower())
        rest = rest.strip()
        if not kind:
            raise Problem("Unsupported action. Try a smaller step.")
        # An escaped quote at the end means the model broke the script over real lines.
        closed = len(rest) > 1 and rest[0] == rest[-1] == '"'
        if kind == "script" and not (
            closed and (len(rest[1:-1]) - len(rest[1:-1].rstrip("\\"))) % 2 == 0
        ):
            raise Problem('Write the script on one line: script "line one\\nline two".')
        if kind in ("type", "done", "ask", "say", "script"):
            if len(rest) > 1 and rest[0] == rest[-1] == '"':
                rest = rest[1:-1]
                if kind == "type":
                    rest = rest.replace('\\"', '"')
            if kind != "type":
                # Commands are single lines, so models escape line breaks in replies.
                rest = ESCAPE.sub(lambda m: "\n" if m[1] == "n" else m[1], rest)
            return cls(kind, rest)
        if kind == "open":
            target = rest.strip('"')
            action = launch_command("open " + target, model=True)
            if action is None and " in " not in target and installed_app(target):
                # Models often drop the "app" prefix for an installed app such as Shotcut.
                action = cls(kind, "app " + target)
            return action or cls(kind, target)
        if kind == "key":
            return cls(kind, rest.strip('"').lower())
        if kind == "wait":
            return cls(kind)
        count = 4 if kind in PAIRS else 1 if kind == "scroll" else 2
        match = re.match(r"((?:-?\d+[ ,]+){%d}-?\d+)(?:\s+(.*))?$" % (count - 1), rest)
        if not match:
            raise Problem("Invalid action format.")
        numbers = [int(n) for n in re.split(r"[ ,]+", match[1])]
        label = (match[2] or "").strip().strip('"')
        if kind == "scroll":
            return cls(kind, label, amount=numbers[0])
        return cls(kind, label, *numbers)

    def command(self):
        """The line form, sent back to the model as its own history."""
        verb = next(k for k, v in VERBS.items() if v == self.kind)
        if self.kind == "type":
            return f'{verb} "{self.text}"'
        if self.kind in ("done", "ask", "say", "script"):
            text = self.text.replace("\\", "\\\\").replace("\n", "\\n")
            return f'{verb} "{text}"'
        if self.kind in ("key", "open"):
            return f"{verb} {self.text}"
        if self.kind == "scroll":
            return f"{verb} {self.amount}"
        numbers = [n for n in (self.x, self.y, self.x2, self.y2) if n is not None]
        return " ".join([verb, *map(str, numbers), self.text]).strip()


ESCAPE = re.compile(r'\\(["\\n])')

VERBS = {
    "click": "click",
    "double": "double_click",
    "right": "right_click",
    "move": "move",
    "drag": "drag",
    "chase": "chase",
    "scroll": "scroll",
    "type": "type",
    "key": "key",
    "open": "open",
    "script": "script",
    "wait": "wait",
    "circle": "circle",
    "arrow": "arrow",
    "box": "box",
    "label": "label",
    "point": "point",
    "highlight": "highlight",
    "underline": "underline",
    "say": "say",
    "ask": "ask",
    "done": "done",
}
RISKY = re.compile(
    r"\b(?:finish|done|complete|register)\b|"
    r"\b(?:create|save|add|activate|apply) (?:a )?(?:coupon|promo(?:tion)? code)\b|"
    r"send|post|buy|pay|order|delete|remove|trash|erase|confirm|publish|upload|share|"
    r"allow|accept|submit|install|agree|sign|transfer|purchase|approve|subscribe|"
    r"password|checkout|discard|replace|empty|format|reset|unsubscribe|log ?out",
    re.I,
)


QUICK_KEYS = {f"{PRIMARY}+{key}" for key in ("t", "f", "l", "=", "-", "0", "n")} | {
    "ctrl+tab",
    "ctrl+shift+tab",
}
NEW_TAB = re.compile(
    r"(?:(?:and|then|now)[, ]+)*(?:(?:can|could|would|will) you )?(?:please )?"
    rf"(?:(?:open(?: up)?|make|create) )?{TAB_TARGET}(?: for me)?(?: please)?[.!?]*",
    re.I,
)
SHORTCUTS = {
    "undo": "z",
    "redo": "shift+z",
    "select all": "a",
    "find": "f",
    "address bar": "l",
    "focus address bar": "l",
    "zoom in": "=",
    "zoom out": "-",
    "reset zoom": "0",
    "bold": "b",
    "italic": "i",
    "reopen tab": "shift+t",
    "new window": "n",
}


SITE_NAMES = {
    "you tube": "youtube",
    "git hub": "github",
    "g mail": "gmail",
    "gmail.com": "gmail",
    "linked in": "linkedin",
    "the linkedin inbox": "linkedin messaging",
    "linkedin messages": "linkedin messaging",
    "linkedin inbox": "linkedin messaging",
    "stripe dashboard": "stripe",
    "the stripe dashboard": "stripe",
}
# Match complete addresses separately from spoken names. An explicit hostname
# such as https://github/ may refer to an entirely different server.
SITE_ADDRESSES = {
    address: site
    for site, url in SITES.items()
    for address in (
        url.rstrip("/"),
        url.removeprefix("https://").rstrip("/"),
        url.removeprefix("https://www.").rstrip("/"),
    )
}
LAUNCH = r"(?:open(?: up)?|launch|start|go to|navigate to|visit)"
BROWSER = "|".join(map(re.escape, sorted(BROWSERS | {"google chrome"}, key=len, reverse=True)))


def launch_parts(prompt, spoken=False):
    """Parse both browser-first and destination-first requests, preserving URL case."""
    cmd = " ".join(prompt.strip().split())
    if not re.search(r"\S+[/?#]\S+$", cmd):
        cmd = cmd.rstrip(".!?")
    cmd = re.sub(r"^(?:(?:can|could|would|will) you )?(?:please,? )?", "", cmd, flags=re.I)
    cmd = re.sub(r",? (?:for me|please)$", "", cmd, flags=re.I)
    cmd = re.sub(r"\bsystem settings\b", "settings", cmd, flags=re.I)
    if spoken:
        cmd = re.sub(r"\b(?:dia|dial|dio|dear) ?browser\b", "dia browser", cmd, flags=re.I)
        cmd = re.sub(r"(?<=\w) dot (?=\w)", ".", cmd, flags=re.I)
    cmd = re.sub(
        rf"\b(?:(?:the|my) )?(?:already open )?({BROWSER})(?: browser)?"
        r"(?: that (?:is|was) (?:already )?open$)?\b",
        lambda match: "chrome" if match[1].casefold() == "google chrome" else match[1],
        cmd,
        flags=re.I,
    )
    launch = re.fullmatch(rf"{LAUNCH} (.+)", cmd, re.I)
    target = launch[1] if launch else cmd

    # A named browser must win over the system default, in either word order.
    browser = ""
    browser_first = re.fullmatch(
        rf"({BROWSER})(?:[,.]? (?:and then|and|then) |[,.] | on (?=.+ in it$)| (?={LAUNCH} ))"
        rf"(?:{LAUNCH} )?(.+?)(?: (?:in it|on it|there))?",
        target,
        re.I,
    )
    # The recognizer can drop the first "open" while keeping the second.
    if browser_first and (
        launch
        or (
            spoken
            and re.match(rf"(?:{BROWSER})[,.]? (?:and then |and |then )?{LAUNCH} ", target, re.I)
        )
    ):
        browser, target = browser_first.groups()
        launch = True
    elif match := re.fullmatch(rf"(.+?) (?:in|inside|on|using) ({BROWSER})", target, re.I):
        target, browser = match.groups()
    return bool(launch), re.sub("^my ", "", target, flags=re.I), browser.casefold()


def launch_command(prompt: str, *, spoken=False, model=False) -> Action | None:
    """Resolve exact requests locally. Site aliases are shortcuts, not a registry."""
    launch, target, browser = launch_parts(prompt, spoken)
    name = target.casefold()
    if launch and not browser and name in APPS:
        return Action("open", name)
    if browser and browser not in APPS:
        return None
    # Preserve path case even if a named shortcut has a similar URL.
    host, slash, path = target.removeprefix("https://").partition("/")
    site = SITE_ADDRESSES.get((host.casefold() + slash + path).removesuffix("/")) or SITE_NAMES.get(
        name, name
    )
    if not launch and not browser and site != "youtube":
        return None
    if site not in SITES or site not in APPS:
        site = web_url(target)
        if not site:
            app = target.removeprefix("app ")
            if (
                launch
                and not browser
                and (not model or target.startswith("app "))
                and installed_app(app)
            ):
                return Action("open", "app " + app)
            return None
    return Action("open", f"{site} in {browser}" if browser else site)


def draft_launch(prompt, *, spoken=False):
    """Only a blank draft. Profiles, recipients and instructions need the planner."""
    command = " ".join(prompt.casefold().rstrip(".!? ").split())
    match = re.fullmatch(
        r"(.+?)(?:,? (?:and then |and |then )?)(?:compose|draft|write) "
        r"(?:(?:a|an) )?(?:new )?e-?mail",
        command,
    )
    if not match:
        return None
    destination = launch_command(match[1], spoken=spoken)
    if destination and destination.text.partition(" in ")[0] == "gmail":
        return Action("open", destination.text.replace("gmail", "gmail compose", 1))
    return None


def named_website(prompt, spoken=False):
    """Only an unambiguous web launch can skip the visual planner."""
    launch, target, browser = launch_parts(prompt, spoken)
    explicit = re.search(r"\b(?:website|homepage|site)(?:$| (?:for|of) .+)", target, re.I)
    if not launch or (not browser and not explicit):
        return None
    if not re.fullmatch(r"[\w '&-]{1,70}", target):
        return None
    # Match clauses, not individual words in names like How-To Geek or This Old House.
    # The text lookup can refer less obvious tasks back to the screen planner.
    if re.search(
        r" (?:then |so (?:I|you) |(?:and|to) (?:show|tell|click|type|select|navigate|"
        r"compare|summarize|write|create|send|draft|read|check|search|find|open|go)\b)",
        target,
        re.I,
    ):
        return None
    if not explicit and re.search(
        r"\b(?:profiles?|accounts?|tabs?|windows?|bookmarks?|"
        r"history|downloads?|extensions?|settings|preferences|sidebar|toolbar|inspector|"
        r"passwords?|cookies|cache|privacy|favorites?|reading list|developer tools|console)\b",
        target,
        re.I,
    ):
        return None
    return target, browser


def linkedin_drafts(prompt):
    return (
        re.search(r"\blinked ?in\b", prompt, re.I)
        and re.search(r"\b(?:messages?|inbox|messaging|conversations?)\b", prompt, re.I)
        and re.search(
            r"\b(?:draft|write|suggest|prepare)\b.*\b(?:repl(?:y|ies)|responses?)\b", prompt, re.I
        )
    )


def inbox_launch(prompt, *, spoken=False):
    """Find an explicit LinkedIn launch followed by a request to draft replies."""
    if not linkedin_drafts(prompt):
        return None
    if re.search(r"\b(?:profile|account|incognito|private|instead|unless|if)\b", prompt, re.I):
        return None
    navigation = re.split(r"\b(?:draft|write|suggest|prepare)\b", prompt, maxsplit=1, flags=re.I)[0]
    browsers = {
        "chrome" if name == "google chrome" else name
        for name in re.findall(rf"\b({BROWSER})\b", navigation.casefold())
    }
    if len(browsers) > 1:
        return None
    # Parse the launch separately without consuming the instructions that follow it.
    for boundary in re.finditer(r", | (?:and|then|to) ", prompt, re.I):
        prefix = prompt[: boundary.start()]
        if not re.search(r"\blinked ?in\b", prefix, re.I):
            continue
        launch = launch_command(prefix, spoken=spoken)
        if launch:
            site, _, browser = launch.text.partition(" in ")
            if site in ("linkedin", "linkedin messaging"):
                if not browser and browsers:
                    # The browser can qualify a later clause: "then open the inbox in Dia".
                    suffix = navigation[boundary.end() :]
                    if not re.search(
                        r"\b(?:in|on|using|inside) (?:the |my )?(?:google )?" + rf"(?:{BROWSER})\b",
                        suffix,
                        re.I,
                    ):
                        return None
                    browser = browsers.pop()
                return Action("open", "linkedin messaging" + (f" in {browser}" if browser else ""))
    return None


def named_app(app, request):
    """The request asks for this app, not to avoid it."""
    for match in re.finditer(rf"(?<!\w){re.escape(app)}(?!\w)", request, re.I):
        before = request[max(0, match.start() - 30) : match.start()].casefold()
        if not re.search(
            r"\b(?:don'?t|do not|never|not|without|instead of|except|avoid)\b", before
        ):
            return True
    return False


def selection_key(text):
    """Shift or Option with a navigation key moves or selects. Alt+letter can be Send."""
    *mods, key = text.split("+")
    return (
        bool(mods)
        and set(mods) <= {"shift", "alt"}
        and key not in ("enter", "return", "delete", "backspace")
        and (key in KEYS or (mods == ["shift"] and len(key) == 1))
    )


def consequence(action):
    """One line on why a step waits for approval."""
    text = action.text.casefold()
    if action.kind == "key":
        return "This shortcut could send or submit something."
    if action.kind == "script":
        return "This AppleScript can control your apps and files."
    if action.kind == "open":
        return "This opens something that could change your account or computer."
    if re.search(r"\b(?:pay|buy|order|purchase|checkout|subscribe|donate|transfer)", text):
        return "This could spend money."
    if re.search(r"\b(?:delete|remove|erase|trash|uninstall|discard|reset)", text):
        return "This could delete something."
    if re.search(r"\b(?:send|post|publish|share|submit|reply|tweet|invite)", text):
        return "This could send or publish something."
    return "This could change something that's hard to undo."


def reflex(prompt: str, *, spoken=False) -> Action | None:
    """Only exact user commands bypass inference. Do not parse model prose here."""
    raw = prompt.strip()
    cmd = raw.lower().rstrip(".!")
    if NEW_TAB.fullmatch(raw):
        return Action("key", PRIMARY + "+t")
    if action := launch_command(raw, spoken=spoken):
        return action
    if cmd in SHORTCUTS:
        return Action("key", f"{PRIMARY}+{SHORTCUTS[cmd]}")
    if cmd in ("next tab", "previous tab", "switch apps"):
        key = {
            "next tab": "ctrl+tab",
            "previous tab": "ctrl+shift+tab",
            "switch apps": "cmd+tab" if PRIMARY == "cmd" else "alt+tab",
        }[cmd]
        return Action("key", key)
    if cmd.startswith("press "):
        key = (
            cmd[6:].replace("command", "cmd").replace("control", "ctrl").replace("return", "enter")
        )
        key = re.sub(r"\s*\+\s*|\s+", "+", key)
        if valid_key(key):
            return Action("key", key)
    if cmd.startswith("type "):
        return Action("type", raw[5:])
    match = re.fullmatch(r"(?:scroll )?(up|down)(?: (\d{1,2}))?", cmd)
    if match:
        return Action("scroll", amount=int(match[2] or 4) * (1 if match[1] == "up" else -1))
    match = re.fullmatch(
        r"(click|double click|right click|move|circle|label|point) (?:at )?(\d+)[, ]+(\d+)(?: (.*))?",
        cmd,
    )
    if match:
        return Action(match[1].replace(" ", "_"), match[4] or "", int(match[2]), int(match[3]))
    match = re.fullmatch(
        r"(arrow|box|highlight|underline) (\d+)[, ]+(\d+) (?:to )?(\d+)[, ]+(\d+)(?: (.*))?", cmd
    )
    if match:
        return Action(match[1], match[6] or "", *map(int, match.groups()[1:5]))
    return None
