"""Decide which incoming WhatsApp messages belong to the triage bot.

The bot can share a personal WhatsApp number, so it must stay out of normal chats. When
WHATSAPP_KEYWORD is set, a message reaches the bot only if:

1. it starts with the keyword in any case or spacing ("redflag chest pain", "REDfLag", "Red flag",
   "red-flag:", "#RedFlag"), which opens or
   continues a conversation, with the keyword removed from the text; or
2. the sender has an open conversation and the bot's last message was at most
   FOLLOWUP_WINDOW_MIN minutes ago; or
3. the sender has an open conversation and uses WhatsApp's Reply on one of the bot's messages,
   up to SESSION_TIMEOUT_MIN minutes after the bot's last message.

A conversation is open from the keyword until triage finishes, a reset, or the session timeout.
With no keyword set, every message reaches the bot. In the self-chat test mode (WAWP_SELF_CHAT),
every message in your own "Message yourself" chat reaches the bot without the keyword.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from functools import lru_cache

from src.config.settings import Config

KEYWORD = "keyword"
FOLLOW_UP = "follow-up within the window"
REPLY_TO_BOT = "reply to the bot"
NO_KEYWORD_SET = "no keyword required"


@dataclass(frozen=True)
class Decision:
    forward: bool
    text: str
    reason: str


@lru_cache(maxsize=8)
def keyword_pattern(keyword: str) -> re.Pattern:
    letters = r"[\s_-]?".join(re.escape(char) for char in keyword if not char.isspace())
    return re.compile(rf"^\W*{letters}\b[\s:,.!-]*", re.IGNORECASE)


def strip_keyword(text: str, keyword: str) -> str | None:
    """The text after the keyword, or None if the message doesn't start with it."""
    match = keyword_pattern(keyword).match(text)
    return text[match.end():].strip() if match else None


def is_self_chat(sender_id: str) -> bool:
    """The tester's own "Message yourself" chat (WAWP_SELF_CHAT): nobody else writes there."""
    own = "".join(ch for ch in Config.WAWP_SELF_CHAT if ch.isdigit())
    return bool(own) and "".join(ch for ch in str(sender_id) if ch.isdigit()) == own


def decide(text: str, session: dict | None, reply_to_bot: bool = False, now: float | None = None,
           sender_id: str = "") -> Decision:
    keyword = Config.WHATSAPP_KEYWORD
    if not keyword:
        return Decision(True, text, NO_KEYWORD_SET)
    if is_self_chat(sender_id):
        # The keyword is still accepted (and removed), just not required
        remainder = strip_keyword(text, keyword)
        if remainder is not None:
            return Decision(True, remainder, KEYWORD)
        return Decision(True, text, NO_KEYWORD_SET)

    remainder = strip_keyword(text, keyword)
    if remainder is not None:
        return Decision(True, remainder, KEYWORD)
    if session is None:
        return Decision(False, text, "no open conversation")

    idle = (now or time.time()) - session["updated"]
    if idle <= Config.FOLLOWUP_WINDOW_MIN * 60:
        return Decision(True, text, FOLLOW_UP)
    if reply_to_bot and idle <= Config.SESSION_TIMEOUT_MIN * 60:
        return Decision(True, text, REPLY_TO_BOT)
    return Decision(False, text, "conversation idle")
