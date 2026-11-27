"""Green API as the WhatsApp provider (WHATSAPP_PROVIDER=greenapi): sending, receiving and delivery reports.

Why it replaces Wawp for us:
- Receiving needs no webhook and no tunnel. The bot asks "anything new?" and Green API holds the
  request open (up to POLL_WAIT_S seconds) and answers the moment a message arrives.
- Every message we send is later reported as sent, delivered, read or failed (outgoingMessageStatus), so
  a message that never reaches the patient shows up in the log instead of vanishing.
- Messages the bot sends through the API are marked differently from the ones typed on the phone, so in
  the self-chat test mode the bot cannot mistake its own reply for the tester.

Setup: .env needs GREEN_API_URL, GREEN_API_ID and GREEN_API_TOKEN (from console.green-api.com), then
    python -m src.modules.whatsapp.greenapi check     # is the phone linked, which notifications are on
    python -m src.modules.whatsapp.greenapi setup     # switch on the notifications the bot needs

Nothing here ever prints the token: an error is logged as its type and HTTP status only, because the
token is part of every Green API URL and requests puts the URL into its error messages.
"""
from __future__ import annotations

import logging
import sys
import threading
import time

import requests

from src.config.settings import Config
from src.modules.whatsapp.services import (SEND_TIMEOUT_S, SENT_BODIES, SENT_KEYS, sent_by_bot,
                                           split_message)

logger = logging.getLogger(__name__)

POLL_WAIT_S = 20            # how long one receiveNotification request waits for a message (5-60)
MAX_MESSAGE_CHARS = 20000   # Green API's limit for one message
OLD_NOTIFICATION_S = 120    # a queued message older than this at startup is not answered
MEDIA_TYPES = {"imageMessage", "videoMessage", "documentMessage", "audioMessage"}
BAD_STATUSES = {"failed", "noAccount", "notInGroup", "suspended", "yellowCard"}

# What the bot needs switched on. Everything is off on a new instance.
SETTINGS = {
    "webhookUrl": "",                   # must stay empty: a webhook URL disables receiveNotification
    "incomingWebhook": "yes",           # messages from patients
    "outgoingWebhook": "yes",           # delivery reports for what the bot sends
    "outgoingAPIMessageWebhook": "no",  # the bot's own replies: not needed
    "stateWebhook": "no",
    "deviceWebhook": "no",
}


def wanted_settings() -> dict:
    """SETTINGS, plus messages typed on the phone when the self-chat test mode (WAWP_SELF_CHAT) is on."""
    return {**SETTINGS, "outgoingMessageWebhook": "yes" if Config.WAWP_SELF_CHAT.strip() else "no"}


def configured() -> bool:
    return bool(Config.GREEN_API_URL and Config.GREEN_API_ID and Config.GREEN_API_TOKEN)


def _url(method: str, *extra: str) -> str:
    base = Config.GREEN_API_URL.strip().rstrip("/")
    if not base.startswith("http"):
        base = "https://" + base
    parts = [f"{base}/waInstance{Config.GREEN_API_ID.strip()}/{method}/{Config.GREEN_API_TOKEN.strip()}", *extra]
    return "/".join(parts)


def _why(error: Exception) -> str:
    """An error as text without the URL (which holds the token)."""
    response = getattr(error, "response", None)
    status = f" {response.status_code}" if response is not None else ""
    return f"{type(error).__name__}{status}"


def chat_id(number: str) -> str:
    digits = "".join(ch for ch in str(number).replace("whatsapp:", "").split("@")[0] if ch.isdigit())
    return f"{digits}@c.us"


def number_of(chat: str) -> str:
    return str(chat).split("@")[0]


# --- sending -------------------------------------------------------------------------------------

def send_greenapi_message(to_number: str, body_text: str, media_url: str = None) -> str | None:
    """Send a text message. Returns Green API's message id, or None if it could not be queued."""
    if not configured():
        logger.error("Green API is not configured: set GREEN_API_URL, GREEN_API_ID and GREEN_API_TOKEN in .env")
        return None
    target = chat_id(to_number)
    message_id = None
    for part in split_message(body_text, MAX_MESSAGE_CHARS):
        SENT_BODIES.append(part.strip())           # before sending: a poll may see it at once
        payload = {"chatId": target, "message": part}
        try:
            try:
                response = requests.post(_url("sendMessage"), json=payload, timeout=SEND_TIMEOUT_S)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as error:
                logger.warning(f"Green API send to {target} failed ({_why(error)}), retrying once")
                response = requests.post(_url("sendMessage"), json=payload, timeout=SEND_TIMEOUT_S)
            response.raise_for_status()
            message_id = str(response.json().get("idMessage") or "")
        except requests.exceptions.RequestException as error:
            logger.error(f"Green API could not send to {target}: {_why(error)}")
            return None
        if message_id:
            SENT_KEYS.append(message_id)
        logger.info(f"Green API queued message {message_id} to {target}")
    return message_id or "success"


# --- understanding notifications -----------------------------------------------------------------

def _text_of(message_data: dict) -> tuple[str, bool, bool]:
    """(text, is_media, quotes_the_bot) from a notification's messageData."""
    kind = message_data.get("typeMessage")
    if kind in MEDIA_TYPES:
        return "", True, False
    if kind == "textMessage":
        return str((message_data.get("textMessageData") or {}).get("textMessage") or "").strip(), False, False
    if kind in ("extendedTextMessage", "quotedMessage"):
        text = str((message_data.get("extendedTextMessageData") or {}).get("text") or "").strip()
        quoted = message_data.get("quotedMessage") or {}
        quoted_id = str(quoted.get("stanzaId") or quoted.get("idMessage") or "")
        return text, False, bool(quoted_id) and quoted_id in SENT_KEYS
    return "", False, False


def parse_notification(body: dict) -> dict:
    """What the bot needs from one notification. kind is "message", "status" or "ignore"."""
    out = {"kind": "ignore", "sender": "", "body": "", "message_sid": "", "profile_name": "User",
           "reply_to_bot": False, "media": False, "timestamp": float(body.get("timestamp") or 0),
           "status": "", "chat": ""}
    typ = body.get("typeWebhook")
    if typ == "outgoingMessageStatus":
        out.update(kind="status", message_sid=str(body.get("idMessage") or ""),
                   status=str(body.get("status") or ""), chat=str(body.get("chatId") or ""))
        return out
    if typ not in ("incomingMessageReceived", "outgoingMessageReceived"):
        return out

    sender_data = body.get("senderData") or {}
    chat = str(sender_data.get("chatId") or "")
    if not chat.endswith("@c.us"):              # groups, channels and broadcasts are not for the bot
        return out
    text, media, quotes_bot = _text_of(body.get("messageData") or {})
    if not text and not media:
        return out

    if typ == "outgoingMessageReceived":
        # Typed on the phone. Only your own "Message yourself" chat in test mode counts, and never what
        # the bot itself sent.
        own = "".join(ch for ch in Config.WAWP_SELF_CHAT if ch.isdigit())
        message = {"id": body.get("idMessage"), "body": text}
        if not own or number_of(chat) != own or sent_by_bot(message):
            return out
        name = "Me"
    else:
        name = str(sender_data.get("senderName") or sender_data.get("chatName") or "User")

    out.update(kind="message", sender=f"whatsapp:{number_of(chat)}", body=text, media=media,
               message_sid=str(body.get("idMessage") or ""), profile_name=name, reply_to_bot=quotes_bot,
               chat=chat)
    return out


# --- receiving -----------------------------------------------------------------------------------

class GreenApiPoller:
    def __init__(self, handle=None, started_at: float | None = None):
        if handle is None:
            from src.modules.whatsapp.conversation import ConversationManager
            handle = ConversationManager.handle_message
        self.handle = handle
        self.started_at = time.time() if started_at is None else started_at

    def process(self, body: dict) -> int:
        """Handle one notification. Returns 1 if a message was passed to the bot."""
        note = parse_notification(body)
        if note["kind"] == "status":
            self.log_status(note)
            return 0
        if note["kind"] != "message":
            return 0
        if note["timestamp"] and note["timestamp"] < self.started_at - OLD_NOTIFICATION_S:
            logger.info("Skipping a message that was queued before the bot started")
            return 0
        text = note["body"]
        if note["media"]:
            from src.modules.whatsapp.conversation import MEDIA_MARKER
            text = MEDIA_MARKER                  # a voice note or photo: the bot asks for text instead
        logger.info(f"MSG (Green API) from {note['profile_name']}: {text}")
        threading.Thread(
            target=self.handle,
            args=(note["sender"], text, note["profile_name"], note["message_sid"], note["reply_to_bot"]),
            daemon=True,
        ).start()
        return 1

    @staticmethod
    def log_status(note: dict) -> None:
        if note["status"] in BAD_STATUSES:
            logger.error(f"Green API could NOT deliver message {note['message_sid']} to "
                         f"{number_of(note['chat'])}: {note['status']}")
        else:
            logger.info(f"Green API message {note['message_sid']}: {note['status']}")

    def poll_once(self) -> int:
        """One receiveNotification request (it waits up to POLL_WAIT_S for a notification)."""
        response = requests.get(_url("receiveNotification"), params={"receiveTimeout": POLL_WAIT_S},
                                timeout=POLL_WAIT_S + 15)
        response.raise_for_status()
        notification = response.json() if response.content else None
        if not isinstance(notification, dict) or not notification.get("receiptId"):
            return 0
        try:
            return self.process(notification.get("body") or {})
        finally:                                 # always remove it, or a bad one would come back for 24 h
            self.delete(notification["receiptId"])

    @staticmethod
    def delete(receipt_id) -> None:
        try:
            requests.delete(_url("deleteNotification", str(receipt_id)), timeout=15)
        except requests.exceptions.RequestException as error:
            logger.warning(f"Green API: could not delete notification {receipt_id} ({_why(error)})")

    def run_forever(self) -> None:
        logger.info("Receiving WhatsApp messages from Green API (long polling)")
        failures = 0
        while True:
            try:
                self.poll_once()
                failures = 0
            except requests.exceptions.RequestException as error:
                failures += 1
                wait = min(5 * failures, 60)     # back off, e.g. after a 429 or a network drop
                logger.warning(f"Green API poll failed ({_why(error)}), retrying in {wait}s")
                time.sleep(wait)
            except Exception as error:           # a bad notification must not stop the bot
                logger.error(f"Green API poll error: {type(error).__name__}")
                time.sleep(2)


def start_in_background() -> threading.Thread:
    thread = threading.Thread(target=GreenApiPoller().run_forever, daemon=True, name="greenapi-poller")
    thread.start()
    return thread


# --- setup helpers -------------------------------------------------------------------------------

def get_state() -> str:
    response = requests.get(_url("getStateInstance"), timeout=20)
    response.raise_for_status()
    return str(response.json().get("stateInstance"))


def get_settings() -> dict:
    response = requests.get(_url("getSettings"), timeout=20)
    response.raise_for_status()
    return response.json()


def apply_settings() -> bool:
    response = requests.post(_url("setSettings"), json=wanted_settings(), timeout=30)
    response.raise_for_status()
    return bool(response.json().get("saveSettings"))


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "check"
    if not configured():
        print("Set GREEN_API_URL, GREEN_API_ID and GREEN_API_TOKEN in .env first.")
        return 1
    try:
        print("phone link state:", get_state(), "(it must say 'authorized')")
        if command == "setup":
            print("settings saved:", apply_settings(), "(Green API applies them within about 5 minutes)")
        settings = get_settings()
        for key, wanted in wanted_settings().items():
            mark = "ok" if settings.get(key) == wanted else "WRONG"
            print(f"  {key}: {settings.get(key)!r}  (the bot needs {wanted!r}) {mark}")
    except requests.exceptions.RequestException as error:
        print("Green API request failed:", _why(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
