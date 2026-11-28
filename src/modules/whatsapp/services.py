import logging
import requests
import json
from collections import deque
from twilio.http.http_client import TwilioHttpClient
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse
from src.config.settings import Config

# Logger - using the application logger
logger = logging.getLogger(__name__)

def _get_client():
    """
    Internal helper to get the Twilio Client.
    """
    if not Config.TWILIO_ACCOUNT_SID or not Config.TWILIO_AUTH_TOKEN:
        logger.error("Twilio credentials not found in configuration.")
        return None
    return Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN,
                  http_client=TwilioHttpClient(timeout=SEND_TIMEOUT_S))

TWILIO_MAX_CHARS = 1600   # Twilio rejects WhatsApp bodies longer than this


def twilio_address(number: str) -> str:
    """'whatsapp:+<digits>', the form Twilio needs, from '923001234567', '+92...' or 'whatsapp:+92...'."""
    number = (number or "").replace("whatsapp:", "").strip()
    if number and not number.startswith("+"):
        number = "+" + number
    return f"whatsapp:{number}"


def split_message(text: str, limit: int = TWILIO_MAX_CHARS) -> list[str]:
    """Split a long message into parts of at most `limit` characters, at line breaks where possible."""
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut <= 0:
            cut = text.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        parts.append(text)
    return parts


def send_twilio_message(to_number: str, body_text: str, media_url: str = None) -> str:
    """
    Sends a WhatsApp message using the Twilio API. Messages over 1600 characters (e.g. a long
    SOAP note for the doctor) are sent in several parts.
    """
    client = _get_client()
    if not client:
        logger.warning("Twilio client not available. Message logged but not sent via WhatsApp.")
        return None

    to_number = twilio_address(to_number)
    sender = twilio_address(Config.TWILIO_WHATSAPP_NUMBER)

    sid = None
    for i, part in enumerate(split_message(body_text)):
        try:
            message_args = {'from_': sender, 'body': part, 'to': to_number}
            if media_url and i == 0:
                message_args['media_url'] = [media_url]
            sid = client.messages.create(**message_args).sid
            logger.info(f"Twilio message sent to {to_number}: {sid}")
        except Exception as e:
            # e.g. 63015: this number hasn't joined the sandbox; 63016: outside the 24-hour window
            logger.error(f"Failed to send Twilio message to {to_number}: {e}")
            return None
    return sid

def wawp_chat_id(to_number: str) -> str:
    number = to_number.replace("whatsapp:", "").replace("+", "").strip()
    number = number.split("@")[0].split(":")[0]
    return f"{number}@c.us"


def message_key(message_id) -> str:
    """The part of a WhatsApp message id that stays the same across formats (true_<chat>_<KEY>)."""
    return str(message_id or "").rsplit("_", 1)[-1]


# What the bot sent recently, so the self-chat test mode (poller.py) can tell the bot's replies
# from the tester's own messages: in "Message yourself" both are marked fromMe.
SEND_TIMEOUT_S = 30
SENT_KEYS: deque = deque(maxlen=300)
SENT_BODIES: deque = deque(maxlen=100)


def sent_by_bot(message: dict) -> bool:
    return (message_key(message.get("id")) in SENT_KEYS
            or str(message.get("body") or "").strip() in SENT_BODIES)


def send_wawp_message(to_number: str, body_text: str, media_url: str = None) -> str:
    """Send a text message through the Wawp v2 API (https://api.wawp.net/en/docs/v2/send/text)."""
    chat_id = wawp_chat_id(to_number)
    SENT_BODIES.append(str(body_text or "").strip())  # before sending: a poll may see it at once
    payload = {
        "instance_id": Config.WAWP_INSTANCE_ID,
        "access_token": Config.WAWP_ACCESS_TOKEN,
        "chatId": chat_id,
        "message": body_text,
    }
    try:
        try:
            response = requests.post(Config.WAWP_API_URL, json=payload, timeout=SEND_TIMEOUT_S)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            # Wawp is sometimes slow: one retry rather than leaving the patient without a reply
            logger.warning(f"Wawp send to {chat_id} failed ({type(e).__name__}), retrying once")
            response = requests.post(Config.WAWP_API_URL, json=payload, timeout=SEND_TIMEOUT_S)
        response.raise_for_status()
        try:
            SENT_KEYS.append(message_key(response.json().get("id")))
        except (ValueError, AttributeError):
            pass
        logger.info(f"Wawp message sent to {chat_id}")
        return "success"
    except requests.exceptions.HTTPError as e:
        logger.error(f"Wawp rejected the message to {chat_id}: {e.response.status_code} {e.response.text[:300]}")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error sending Wawp message to {chat_id}: {e}")
        return None

def send_whatsapp_message(to_number: str, body_text: str, media_url: str = None) -> str:
    """
    Sends a WhatsApp message to a specific number, through the provider set in WHATSAPP_PROVIDER
    (Wawp by default, Twilio as the backup).
    """
    try:
        logger.info(f"📤 SENDING WA MESSAGE to {to_number}: {body_text}")
    except UnicodeEncodeError:
         logger.info(f"SENDING WA MESSAGE to {to_number}: [Content with special characters]")

    if Config.WHATSAPP_PROVIDER == "twilio":
        return send_twilio_message(to_number, body_text, media_url)
    if Config.WHATSAPP_PROVIDER == "greenapi":
        from src.modules.whatsapp.greenapi import send_greenapi_message   # imports this module
        return send_greenapi_message(to_number, body_text, media_url)
    return send_wawp_message(to_number, body_text, media_url)

INCOMING_MESSAGE_EVENTS = {"message"}
OWN_MESSAGE_ID_PREFIX = "true_"
PERSON_JIDS = ("@c.us", "@s.whatsapp.net")
NOT_A_PERSON = ("@g.us", "@newsletter", "@broadcast")


def quotes_own_message(reply_to) -> bool:
    """True if the message quotes one the bot sent: WhatsApp ids of sent messages start with true_."""
    return isinstance(reply_to, dict) and str(reply_to.get("id", "")).startswith(OWN_MESSAGE_ID_PREFIX)


def parse_wawp_webhook(request_json: dict) -> dict:
    """
    Parses incoming webhook data from Wawp (JSON) with Deep Search for Real Numbers.
    """
    data = {
        'sender': '',
        'body': '',
        'message_sid': '',
        'profile_name': 'User',
        'reply_to_bot': False,
    }

    # Debug: Print the raw data so we can see what's happening if this fails
    # print(f"DEBUG RAW PAYLOAD: {json.dumps(request_json)}") 

    event = request_json.get("event")
    if event is not None and event not in INCOMING_MESSAGE_EVENTS:
        return data

    payload = request_json.get("payload", {})

    if payload.get("fromMe") is True:
        return data

    sender_jid = str(payload.get("from") or "")
    if sender_jid.endswith(NOT_A_PERSON) or payload.get("participant"):
        return data

    # 1. Extract Body
    data['body'] = payload.get("body", "").strip()
    data['reply_to_bot'] = quotes_own_message(payload.get("replyTo"))

    # 2. DEEP SEARCH for Real Phone Number (JID)
    # We define a helper to recursively find the key ending in '@s.whatsapp.net'
    def find_real_jid(obj):
        if isinstance(obj, dict):
            # Prioritize standard locations
            if "remoteJid" in obj and "@s.whatsapp.net" in str(obj["remoteJid"]):
                return obj["remoteJid"]
            if "remote" in obj and "@s.whatsapp.net" in str(obj["remote"]):
                return obj["remote"]
            if "chatId" in obj and "@s.whatsapp.net" in str(obj["chatId"]):
                return obj["chatId"]
            
            # Search all values
            for v in obj.values():
                res = find_real_jid(v)
                if res: return res
        elif isinstance(obj, list):
            for item in obj:
                res = find_real_jid(item)
                if res: return res
        return None

    real_jid = sender_jid if sender_jid.endswith(PERSON_JIDS) else find_real_jid(payload)

    if real_jid:
        # Success! We found the real number (e.g. 92300...@s.whatsapp.net)
        sender_clean = real_jid.split("@")[0]
        logger.info(f"✅ FOUND REAL NUMBER: {sender_clean}")
    elif Config.WAWP_FALLBACK_NUMBER:
        # Wawp sometimes hides the real number (LID). For demos, reply to the number set in .env.
        sender_clean = Config.WAWP_FALLBACK_NUMBER.replace("+", "").strip()
        logger.warning(f"⚠️ LID DETECTED. REPLYING TO WAWP_FALLBACK_NUMBER: {sender_clean}")
    else:
        logger.warning("⚠️ LID DETECTED and WAWP_FALLBACK_NUMBER is not set. Ignoring message.")
        return data

    data['sender'] = f"whatsapp:{sender_clean}"
    
    # 3. Extract Message ID
    raw_id_field = payload.get("id")
    if isinstance(raw_id_field, dict):
        message_id = raw_id_field.get("id")
    else:
        message_id = str(raw_id_field) if raw_id_field else None
    
    if not message_id:
         message_id = str(payload.get("timestamp", ""))
    
    data['message_sid'] = message_id
    
    # 4. Extract Profile Name
    _data = payload.get("_data", {})
    if "pushName" in payload:
        data['profile_name'] = payload.get("pushName")
    elif "pushName" in _data:
        data['profile_name'] = _data.get("pushName")
    elif "notifyName" in _data:
        data['profile_name'] = _data.get("notifyName", "User")

    return data

def parse_whatsapp_webhook(request_data) -> dict:
    """
    Dispatch function to parse webhook data.
    """
    # Wawp sends JSON (a plain dict). Twilio sends form data, which Flask gives as a MultiDict:
    # that is also a dict subclass, so check for getlist() to tell them apart.
    if isinstance(request_data, dict) and not hasattr(request_data, "getlist"):
        return parse_wawp_webhook(request_data)
    
    # Fallback for Twilio (request.values)
    return {
        'sender': request_data.get('From', ''),
        'body': request_data.get('Body', '').strip(),
        'message_sid': request_data.get('MessageSid', ''),
        'profile_name': request_data.get('ProfileName', ''),
        'reply_to_bot': bool(request_data.get('OriginalRepliedMessageSid')),
    }

def create_whatsapp_reply(message_text: str, media_url: str = None) -> str:
    """
    Generates the TwiML XML response string for a synchronous reply.
    Deprecated for Wawp, kept for Twilio compat.
    """
    resp = MessagingResponse()
    msg = resp.message()
    msg.body(message_text)
    if media_url:
        msg.media(media_url)
    
    return str(resp)
