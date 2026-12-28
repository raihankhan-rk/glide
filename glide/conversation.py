"""Session context and local routing for Milo's text and desktop turns."""

from dataclasses import dataclass
import re

from .actions import NEW_TAB, SHORTCUTS, Problem, reflex
from .navigation import TAB_TARGET


@dataclass(frozen=True)
class Turn:
    request: str
    reply: str
    source: tuple[str, str]
    awaiting_reply: bool = False
    chat: bool = False


def history_for(session, source):
    """Keep recent details and compact older turns before sending them on every look."""
    history = []
    remaining = 12000
    pending = True
    for turn in reversed(session):
        if turn.source != source:
            continue
        pending = pending and turn.awaiting_reply
        # Keep the entire current clarification chain. Older finished turns share
        # a character budget so long answers don't crowd out the current screen.
        if not pending and remaining < 128:
            break
        request, reply = turn.request, turn.reply
        if not pending:
            limit = remaining if len(history) < 3 else min(remaining, 600)
            if len(request) + len(reply) > limit:
                request = excerpt(request, limit // 2)
                reply = excerpt(reply, limit - len(request))
        remaining -= len(request) + len(reply)
        history.append(
            dict(request=request, reply=reply, awaiting_reply=turn.awaiting_reply, chat=turn.chat)
        )
    return history[::-1]


def excerpt(text, limit):
    if len(text) <= limit:
        return text
    tail = limit // 3
    return text[: limit - tail - 3] + " … " + text[-tail:]


CHAT_PREFIX = re.compile(r"^(?:ask|chat)\s*:\s*", re.I)
POLITE = re.compile(r"^(?:please )?(?:(?:can|could|would|will) you )?(?:please )?", re.I)
SCREEN = re.compile(
    r"\b(?:screen|visible|here|this|these|hovering|cursor|pointer|selected|selection|"
    r"page|window|clipboard|dashboard|inbox|button|menu|shortcut|key|hotkey|dropdown|"
    r"form|tab|document|spreadsheet|website|widget|icon|checkbox|dialog|screenshot|"
    r"on my|my (?:mac|computer|desktop|files?|emails?|browser|notes|reminders|calendars?|"
    r"contacts|photos|messages|downloads|inbox|(?:upcoming )?(?:events|meetings))|(?:how many|any) unread(?: (?:do|have|are)|(?=[?.!]*$))|"
    r"unread (?:e?mails?|messages|texts|chats|dms|notifications)|"
    r"in (?:gmail|safari|dia|chrome|notes|reminders|calendar|finder|contacts)|in mail(?=[?.!]*$)|"
    r"the (?:notes|reminders|calendar|finder|mail|messages|contacts|photos|music) app)\b"
)
DESKTOP = re.compile(
    r"\b(?:click|tap|press|type|paste|copy|open|launch|visit|navigate|go to|bring up|"
    r"search|look up|find|locate|select|choose|scroll|drag|move|mark|point to|show me|"
    r"send|post|publish|delete|remove|save|close|switch|fill|submit|install|download|"
    r"upload|export|attach|update|schedule|set up|sign in|put|insert|add to|compose|"
    r"create|book|order|buy|pay|change|enable|disable|configure|play|run|draft|"
    r"circle|highlight|underline|point|guide me|draw|check|print|start|"
    r"enter|make a copy|rename|edit|apply|turn (?:on|off)|zoom|undo|redo|refresh)\b"
)
QUESTION = re.compile(
    r"^(?:what|who|when|why|how|which|explain|tell me|define|teach me|calculate|solve|"
    r"compare|brainstorm|translate|rewrite|rephrase|summari[sz]e|give me|recommend|"
    r"write|plan|think of|remember|do you remember|do you know|hi|hello|thanks|"
    r"is|are|does|do i|should i|can i|could i|would|will|help me understand)\b"
)


def follow_up_words(text):
    words = re.sub(r"^(?:(?:and|then|now|okay|ok|also)[, ]+)+", "", text.strip().casefold())
    return POLITE.sub("", words).strip(" ,.!?")


def acknowledgement(message, request=""):
    """Keep simple action receipts available in the pill without opening a window."""
    # "Found duplicate search results" may be the answer. Only collapse a
    # "Found" reply when it repeats a query explicitly requested in a new tab.
    found = re.fullmatch(
        r"(?:i(?:'ve)? )?found (?:search results for (.+?)|(.+?) search results)"
        r"(?: in a new tab)?[.!]?",
        message.strip(),
        re.I,
    )
    if found:
        query = (found[1] or found[2]).strip(" '\"“”‘’")
        search = rf"""(?:search(?: for)?|look up|find|google) ["'“‘]?{re.escape(query)}["'”’]?"""
        return bool(
            re.fullmatch(
                rf"(?:(?:(?:open(?: up)?|make|create) )?{TAB_TARGET}[, ]+"
                rf"(?:and then |and |then |to )?{search}|{search} in {TAB_TARGET})"
                r"(?: please)?[.!?]*$",
                follow_up_words(request),
                re.I,
            )
        )
    # A planner may repeat the query. Match its subject as one phrase so an
    # answer assembled from the same words still gets shown.
    receipt = re.fullmatch(
        r"(?:i(?:'ve)? )?(?:opened (?:a new tab (?:and |with ))?"
        r"(?:(?:a search|search results|searched) for |looked up )?|"
        r"searched for |looked up |navigated to )"
        r"([\w ,'“”\"-]+?)(?: search results| search)?(?: in a new tab)?[.!]?",
        message.strip(),
        re.I,
    )
    if request and receipt:
        subject = receipt[1].strip(" '“”\"")
        if subject and re.search(rf"(?<!\w){re.escape(subject)}(?!\w)", request, re.I):
            return True
    return bool(
        re.fullmatch(
            r"(?:(?:action|task|open|key|scroll|type|click|double click|right click|move|drag) "
            r"(?:completed?|achieved)|done|all set|(?:a )?new tab (?:is )?(?:open|opened)|"
            r"(?:i(?:'ve)? )?(?:opened (?:https://\S+(?: in [\w -]+)?|(?:a )?new tab|[\w.-]+)|"
            r"clicked [\w-]+|scrolled (?:up|down)|zoomed (?:in|out)))[.!]?",
            message.strip(),
            re.I,
        )
    )


def voice_follow_up(text, awaiting_reply=False):
    """Decide locally whether unaddressed speech sounds like a request for Milo."""
    words = follow_up_words(text)
    if not words or re.match(
        r"(?:(?:open|close) (?:the )?(?:door|fridge|gate)|go to (?:bed|sleep)|"
        r"(?:send|bring|give|pass) me (?:that|this|the)|tell me about your)\b",
        words,
    ):
        return False
    if awaiting_reply and re.fullmatch(
        r"yes|no|ready|(?:yes,? )?(?:keep going|go on|continue|carry on)|i(?:'m| am) (?:signed in|logged in|ready|done)(?: now)?|"
        r"(?:use |choose )?(?:the )?(?:first|second|third|last) one|\d+(?: percent)?",
        words,
    ):
        return True
    if NEW_TAB.fullmatch(words) or words in SHORTCUTS or DESKTOP.match(words):
        return True
    return bool(
        re.match(
            r"^(?:next tab|previous tab|switch apps|go back|go forward|do (?:that|it|the same)|try again|"
            r"make (?:it|that|the)|shorten|summari[sz]e|rewrite|translate|explain|calculate|"
            r"what(?:'s| is| are| does| about) (?:this|that|on|the|it)|where is (?:the|that)|"
            r"give me (?:a list|some ideas|three|two))\b",
            words,
        )
    )


# A request to watch the screen until something happens.
WATCH = re.compile(
    r"\b(?:tell|let|notify|alert|ping|ring) (?:me|us) (?:know )?(?:when|once|as soon as)\b"
    r"|\b(?:wait|watch) (?:until|till|for)\b|\bkeep an eye on\b",
    re.I,
)


def text_only(prompt, history):
    """An explicit Ask always wins. Leave screen references and task answers to the planner."""
    if CHAT_PREFIX.match(prompt):
        return True
    previous = history[-1] if history else {}
    if previous.get("awaiting_reply"):
        return False
    words = POLITE.sub("", prompt.strip().casefold(), count=1)
    if re.match(
        r"^(?:what (?:did i ask|did you (?:just )?do)|do you remember|remind me what)\b", words
    ):
        return True
    if SCREEN.search(words) or DESKTOP.search(words) or WATCH.search(words):
        return False
    if re.match(r"^(?:where|which one|what should i do)\b", words):
        return False
    if previous.get("chat"):
        # The local launcher strips question marks even on bare site names.
        # Explicit launch requests have already matched DESKTOP above.
        if words.rstrip(".!").endswith("?"):
            return True
        try:
            return reflex(prompt) is None
        except Problem:
            # Let the desktop path report invalid coordinates or scroll counts.
            return False
    if re.search(r"\b(?:it|those|the main points)\b|^what(?: is|['’]s) that\b", words):
        return False
    return bool(QUESTION.match(words) or re.fullmatch(r"[\d +*/%().^-]+[=?]?", words))
