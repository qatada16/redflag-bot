"""Receive Wawp messages by polling, for accounts without webhooks (webhooks are a Wawp Pro feature).

Every WAWP_POLL_SECONDS the poller asks Wawp for the chat list, which holds each chat's latest
message. Each new incoming message goes through
the same parser and ConversationManager as the webhook, so the bot behaves the same either way.

Only messages sent after the poller started are handled, so old chats are never answered.
No tunnel is needed: the laptop calls Wawp, Wawp never calls the laptop.
"""
from __future__ import annotations

import logging
import threading
import time

import requests

from src.config.settings import Config
from src.modules.whatsapp.services import parse_wawp_webhook, sent_by_bot

logger = logging.getLogger(__name__)

API = "https://api.wawp.net/v2"


def _timestamp(message: dict) -> float:
    """Wawp gives Unix time in seconds; accept milliseconds too."""
    try:
        ts = float(message.get("timestamp") or 0)
    except (TypeError, ValueError):
        return 0.0
    return ts / 1000 if ts > 1e12 else ts


def _get(path: str, **params) -> list:
    params.update(instance_id=Config.WAWP_INSTANCE_ID, access_token=Config.WAWP_ACCESS_TOKEN)
    response = requests.get(f"{API}/{path}", params=params, timeout=20)
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, list) else []


class WawpPoller:
    def __init__(self, handle=None, started_at: float | None = None):
        if handle is None:
            from src.modules.whatsapp.conversation import ConversationManager
            handle = ConversationManager.handle_message
        self.handle = handle
        self.started_at = time.time() if started_at is None else started_at
        self.handled: set[str] = set()
        # Test mode: the bot also answers your own "Message yourself" chat (WAWP_SELF_CHAT)
        self_number = Config.WAWP_SELF_CHAT.replace("+", "").strip()
        self.self_chat = f"{self_number}@c.us" if self_number else ""

    def is_new_incoming(self, message: dict, chat_id: str = "") -> bool:
        if _timestamp(message) < self.started_at or str(message.get("id")) in self.handled:
            return False
        if chat_id and chat_id == self.self_chat:
            return bool(message.get("fromMe")) and not sent_by_bot(message)
        return not message.get("fromMe")

    def poll_once(self) -> int:
        """Check Wawp once. Returns how many messages were passed to the bot.

        One request per check: the chat list already holds each chat's latest message. Fetching
        every chat's history as well hit Wawp's rate limit (429). The cost is that if someone sends
        two messages within one poll interval, only the later one reaches the bot.
        """
        passed = 0
        for chat in _get("chats/overview"):
            chat_id = str(chat.get("id") or "")
            last = chat.get("lastMessage") or {}
            if not chat_id.endswith("@c.us") or not last.get("id"):
                continue
            if self.is_new_incoming(last, chat_id):
                self.handled.add(str(last.get("id")))
                passed += self.dispatch(last, chat_id)
        return passed

    def dispatch(self, message: dict, chat_id: str = "") -> int:
        if chat_id and chat_id == self.self_chat:
            # Your own messages: the sender is you, and the bot replies into the same chat.
            data = {"sender": f"whatsapp:{chat_id.split('@')[0]}",
                    "body": str(message.get("body") or "").strip(),
                    "profile_name": "Me", "message_sid": str(message.get("id") or ""),
                    "reply_to_bot": False}
        else:
            data = parse_wawp_webhook({"payload": message})
        if data["sender"] and not data["body"] and message.get("hasMedia"):
            from src.modules.whatsapp.conversation import MEDIA_MARKER
            data["body"] = MEDIA_MARKER        # a voice note or photo: the bot asks for text instead
        if not data["sender"] or not data["body"]:
            return 0
        logger.info(f"MSG (polled) from {data['profile_name']}: {data['body']}")
        threading.Thread(
            target=self.handle,
            args=(data["sender"], data["body"], data["profile_name"], data["message_sid"],
                  data.get("reply_to_bot", False)),
            daemon=True,
        ).start()
        return 1

    def run_forever(self) -> None:
        logger.info(f"Polling Wawp for new messages every {Config.WAWP_POLL_SECONDS}s")
        while True:
            wait = Config.WAWP_POLL_SECONDS
            try:
                self.poll_once()
            except requests.exceptions.HTTPError as e:
                status = e.response.status_code if e.response is not None else "?"
                if status == 429:  # Wawp's rate limit: back off for a while
                    wait = max(wait, 20)
                logger.warning(f"Wawp poll failed ({status}), retrying in {wait:g}s")
            except Exception as e:  # a network blip must not stop the bot
                logger.warning(f"Wawp poll failed, retrying: {type(e).__name__}")
            time.sleep(wait)


def start_in_background() -> threading.Thread:
    thread = threading.Thread(target=WawpPoller().run_forever, daemon=True, name="wawp-poller")
    thread.start()
    return thread
