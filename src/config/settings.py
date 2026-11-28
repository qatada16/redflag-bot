import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Every secret and machine-specific value comes from .env (see .env.example)."""

    # Twilio (optional backup provider)
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")

    # Wawp (main WhatsApp provider)
    WAWP_API_URL = os.getenv("WAWP_API_URL", "https://api.wawp.net/v2/send/text")
    WAWP_INSTANCE_ID = os.getenv("WAWP_INSTANCE_ID")
    WAWP_ACCESS_TOKEN = os.getenv("WAWP_ACCESS_TOKEN")
    # Where to reply when Wawp hides the sender's real number (LID). Empty = drop the message.
    WAWP_FALLBACK_NUMBER = os.getenv("WAWP_FALLBACK_NUMBER", "")
    # 1 = fetch new messages from Wawp every few seconds instead of waiting for a webhook (Pro only)
    WAWP_POLL = os.getenv("WAWP_POLL", "0") == "1"
    WAWP_POLL_SECONDS = float(os.getenv("WAWP_POLL_SECONDS", "5"))
    # Test mode for polling: your own number (no +). The bot then also answers your "Message
    # yourself" chat, so you can test it with one phone. Empty = off.
    WAWP_SELF_CHAT = os.getenv("WAWP_SELF_CHAT", "")

    # Green API (WHATSAPP_PROVIDER=greenapi): receives by long polling, reports delivery of every message
    GREEN_API_URL = os.getenv("GREEN_API_URL", "")
    GREEN_API_ID = os.getenv("GREEN_API_ID", "")
    GREEN_API_TOKEN = os.getenv("GREEN_API_TOKEN", "")
    # How the WhatsApp bot interviews: "structured" (hackathon style: age, sex, risk factors, vitals,
    # then questions on the likely conditions) or "adaptive" (the LLM picks each next question)
    WHATSAPP_INTERVIEW = os.getenv("WHATSAPP_INTERVIEW", "structured").strip().lower()
    # Which provider sends replies: "wawp" (default) or "twilio"
    WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "wawp").strip().lower()
    # Optional: the doctor's WhatsApp number. Each finished case's SOAP note is forwarded there.
    DOCTOR_WHATSAPP_NUMBER = os.getenv("DOCTOR_WHATSAPP_NUMBER", "").strip()
    # A conversation with no message for this many minutes starts over
    SESSION_TIMEOUT_MIN = int(os.getenv("SESSION_TIMEOUT_MIN", "60"))
    # Only messages starting with this keyword open a conversation with the bot. Empty = every message.
    WHATSAPP_KEYWORD = os.getenv("WHATSAPP_KEYWORD", "").strip()
    # Messages without the keyword still reach the bot this many minutes after its last message
    FOLLOWUP_WINDOW_MIN = int(os.getenv("FOLLOWUP_WINDOW_MIN", "15"))
    # 1 = Flask debug mode. Keep it off whenever the webhook is reachable from the internet.
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
    PORT = int(os.getenv("PORT", "5000"))
    # 0.0.0.0 only inside a server container; locally the bot stays on this machine
    HOST = os.getenv("HOST", "127.0.0.1")

    # Gemini
    API_KEY = os.getenv("GOOGLE_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    GEMINI_FALLBACK_MODELS = [m.strip() for m in os.getenv(
        "GEMINI_FALLBACK_MODELS", "gemini-3.5-flash,gemini-3.5-flash-lite").split(",") if m.strip()]
    # An overloaded model can accept a request and never answer; Google's minimum deadline is 10 s
    GEMINI_TIMEOUT_S = max(10, int(os.getenv("GEMINI_TIMEOUT_S", "30")))

    LOG_FILE = os.getenv("LOG_FILE", "application.log")
