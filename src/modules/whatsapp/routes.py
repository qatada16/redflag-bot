from flask import Blueprint, request
import logging
import threading
from src.modules.whatsapp.services import parse_whatsapp_webhook

# Define the blueprint
whatsapp_bp = Blueprint('whatsapp', __name__, url_prefix='/whatsapp')
logger = logging.getLogger(__name__)
EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'


@whatsapp_bp.route("/webhook", methods=['POST'])
def webhook():
    """
    Handle incoming WhatsApp messages.
    URL: /whatsapp/webhook
    Supports both JSON (Wawp) and form data (Twilio).

    The agent can take several seconds (one or two LLM calls), so the message is handled in a
    background thread and the webhook answers at once. Otherwise the provider times out and
    resends the message.
    """
    if request.is_json:
        data_source = request.get_json(silent=True) or {}
    else:
        data_source = request.values

    data = parse_whatsapp_webhook(data_source)

    sender = data['sender']
    incoming_msg = data['body']
    profile_name = data['profile_name']
    message_id = data.get('message_sid')

    # Twilio expects TwiML back. An empty <Response/> means "no reply here": the bot answers
    # later through the API, from the background thread.
    ack = (EMPTY_TWIML, 200, {"Content-Type": "text/xml"}) if not request.is_json else None

    if not sender or not incoming_msg:
        return ack or ("Ignored", 200)

    # The Twilio sandbox's "join <code>" message is for Twilio, not a triage request.
    if not request.is_json and incoming_msg.lower().startswith("join "):
        return ack

    logger.info(f"MSG from {profile_name}: {incoming_msg}")

    from src.modules.whatsapp.conversation import ConversationManager
    threading.Thread(
        target=ConversationManager.handle_message,
        args=(sender, incoming_msg, profile_name, message_id, data.get('reply_to_bot', False)),
        daemon=True,
    ).start()

    return ack or ("OK", 200)


@whatsapp_bp.route("/health", methods=['GET'])
def health():
    """Quick check that the server is up, e.g. through the ngrok URL before the demo."""
    return "OK", 200
