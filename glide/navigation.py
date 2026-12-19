"""Resolve web addresses and installed macOS apps without synthesizing keystrokes."""

from pathlib import Path
import re
import sys

import httpx

TAB_TARGET = r"(?:(?:a )?new|another(?: new)?) tab"
DOCUMENT = re.compile(
    r"\.(?:md|markdown|rst|pdf|docx?|xlsx?|txt|rtf|png|jpe?g|gif|svg|webp|heic|csv|pptx?|"
    r"pages|numbers|key|dmg|html?|json|ya?ml|py|js|css|toml|log|mp[34]|mov|wav)$"
)


def web_url(text):
    """Turn a complete web address into an HTTP(S) URL. Keep path and query case."""
    if not text or any(c.isspace() or not c.isprintable() for c in text) or "\\" in text:
        return None
    explicit = re.match(r"https?://", text, re.I)
    if not explicit and "://" in text:
        return None
    try:
        url = httpx.URL(text if explicit else "https://" + text)
        host = url.raw_host.decode("ascii")
    except (ValueError, httpx.InvalidURL):
        return None
    if (
        not host
        or url.userinfo
        or "%" in host
        or (url.port is not None and not 1 <= url.port <= 65535)
    ):
        return None
    if "." not in host and ":" not in host and host != "localhost":
        return None
    if not explicit:
        # Leave local filenames and incomplete spoken addresses for the planner.
        if "." not in host or (host.startswith("www.") and host.count(".") < 2):
            return None
        if not url.path.strip("/") and DOCUMENT.search(host):
            return None
    if ":" not in host:
        for label in host.removesuffix(".").split("."):
            if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label):
                return None
    return str(url)


def routine_web_url(address, request):
    """Recognize ordinary HTTPS pages for a user-requested navigation."""
    exclusion = re.compile(
        r"\b(?:not|no|never|avoid|except|excluding|exclude|instead|rather|without|skip|don['’]?t|shouldn['’]?t)\b",
        re.I,
    )
    url = httpx.URL(address)
    host = url.raw_host.decode("ascii").rstrip(".")
    if url.scheme != "https" or url.port or url.fragment:
        return False
    if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", host) or "xn--" in host:
        return False
    if host.endswith((".local", ".internal", ".localhost", ".lan", ".home")):
        return False
    # Match the destination of the request, not a word elsewhere in the prompt.
    domain = host.removeprefix("www.")
    if url.query:
        # A model may launch a search using the user's own words. Never silently
        # append other parameters or include terms read from the current page.
        path = url.raw_path.partition(b"?")[0]
        search = (
            domain in {"google.com", "bing.com", "search.brave.com"} and path == b"/search"
        ) or (domain == "duckduckgo.com" and path == b"/")
        if not search or not re.fullmatch(rb"q=[^&;]+", url.query):
            return False
        intent = re.search(r"\b(?:search(?: for)?|look up|google|find)\s+(.+)", request, re.I)
        terms = url.params["q"].strip()
        if not intent or not terms:
            return False
        match = re.search(rf"(?<!\w){re.escape(terms)}(?!\w)", intent[1], re.I)
        if not match:
            return False
        # A quoted title or a leading "No" can be literal. Embedded
        # exclusions such as "cats, not dogs" need a decision.
        start, end = intent.start(1) + match.start(), intent.start(1) + match.end()
        quoted = (request[start - 1 : start], request[end : end + 1]) in {('"', '"'), ("“", "”")}
        if not quoted and exclusion.search(re.sub(r"^no\s+", "", terms, flags=re.I)):
            return False
        outside = request[:start] + " " + request[end:]
        return not exclusion.search(outside)
    if exclusion.search(request):
        return False
    site, _, suffix = domain.partition(".")
    destination = rf"(?:https://)?(?:www\.)?{re.escape(domain)}(?=$|[ ,!?/#]|\.$)"
    if (
        "." not in suffix
        and len(site) >= 3
        and site not in {"new", "another", "tab", "site", "website", "browser", "the"}
    ):
        destination += rf"|{re.escape(site)}(?=$|[ ,!?]|\.$)"
    if not re.search(
        r"\b(?:open(?: up)?|launch|go to|visit|navigate to|browse to|website for|"
        rf"(?:open(?: up)?|create|make) {TAB_TARGET} (?:to|for|with|on)) "
        rf"(?:the )?(?:{destination})",
        request,
        re.I,
    ):
        return False
    # Leave encoded data, downloads and action links for review.
    return bool(re.fullmatch(rb"/[a-zA-Z0-9/_-]{0,100}", url.raw_path))


def installed_app(name):
    """Resolve an exact .app name through Launch Services, never a path or arguments."""
    if sys.platform != "darwin" or not name or any(c in name for c in "/\\:\n"):
        return None
    from AppKit import NSWorkspace

    path = NSWorkspace.sharedWorkspace().fullPathForApplication_(name)
    if path and Path(path).name.casefold() == name.casefold() + ".app":
        return path
    return None


def browser_ids():
    """Include the Mac's registered web browsers, even when installed outside Applications."""
    if sys.platform != "darwin":
        return {}
    from AppKit import NSWorkspace
    from Foundation import NSBundle, NSURL

    workspace = NSWorkspace.sharedWorkspace()
    ids = {}
    for url in workspace.URLsForApplicationsToOpenURL_(
        NSURL.URLWithString_("https://example.org/")
    ):
        bundle = NSBundle.bundleWithURL_(url)
        if bundle and bundle.bundleIdentifier():
            name = Path(url.path()).stem.casefold()
            ids[name] = str(bundle.bundleIdentifier())
    return ids
