"""WhatsApp conversations: the interview, then the triage agent in red_flag_detection/agent.py.

The patient starts in their own words. With WHATSAPP_INTERVIEW=structured (the default) the bot
interviews like the hackathon bot (red_flag_detection/intake.py): age, sex, risk factors, vital
signs, then questions aimed at the likely conditions. With "adaptive" the agent's LLM decides each
next question. Either way the patient only receives the questions and the short patient message.
The full assessment (ESI level, reasoning, citations, SOAP note) is saved to case_records/ and, if
DOCTOR_WHATSAPP_NUMBER is set, forwarded to the doctor's WhatsApp.

Commands, in any case and with or without punctuation or the keyword: "reset" (or "restart",
"start over", "new case"...) clears the conversation and says so. "stop" (or "unsubscribe", "quit"...)
ends it silently: in the Twilio sandbox "stop" also takes the number out, and Twilio confirms that.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path

from src.config.settings import Config
from src.modules import case_store
from src.modules.action_plan.action_plan import LEVELS, level
from src.modules.red_flag_detection import agent, intake, llm_errors
from src.modules.whatsapp import gate
from src.modules.whatsapp.services import send_whatsapp_message

logger = logging.getLogger(__name__)

RESET_WORDS = {"reset", "restart", "start over", "start again", "begin again", "new case", "new chat",
               "clear", "clear chat"}
STOP_WORDS = {"stop", "stopall", "stop all", "unsubscribe", "cancel", "end", "quit", "exit", "leave"}
GREETINGS = {"hi", "hii", "hello", "hey", "hlo", "salam", "salaam", "assalam o alaikum",
             "assalamualaikum", "aoa", "start", "help"}
CASE_DIR = Path("case_records")

WELCOME = (
    "Hello{name}. I am a triage assistant. I will ask a few short questions to see how urgently "
    "you need care. I do not give a diagnosis or treatment.\n\n"
    "If someone is not breathing, unconscious or bleeding heavily, call 1122 now.\n\n"
    "Please describe the problem in your own words."
)
FIRST_QUESTION_INTRO = "I will ask a few short questions to see how urgently you need care.\n\n"
ERROR_REPLY = (
    "Sorry, something went wrong on our side. If this is an emergency, call 1122 now. "
    "Type 'reset' to start again.\n(Code: BOT-ERROR)"
)
RESET_REPLY = "Conversation cleared. Describe the problem in your own words to start again."
MEDIA_MARKER = "[[media]]"   # a voice note, photo or file with no text (set by poller.py)
MEDIA_REPLY = ("Sorry, I can only read typed messages, not voice notes or pictures. "
               "Please type your answer. If this is an emergency, call 1122 now.")
FINISHED_REPLY = (
    "Your assessment is finished. If something has changed or you have a new problem, "
    "describe how you feel now and I will start a new assessment."
)

# sender -> {"state": AgentState | None, "updated": float}
sessions: dict[str, dict] = {}
# sender -> when their last assessment finished. A late reply ("yes", "ok") right after it gets
# FINISHED_REPLY once, instead of being ignored or silently starting a new assessment.
finished: dict[str, float] = {}


def interviewer():
    """The module that runs the interview: intake (structured, default) or agent (adaptive)."""
    return agent if Config.WHATSAPP_INTERVIEW == "adaptive" else intake


def _recently_finished(sender_id: str) -> bool:
    done = finished.get(sender_id)
    return done is not None and time.time() - done <= Config.FOLLOWUP_WINDOW_MIN * 60
_processed: OrderedDict[str, None] = OrderedDict()   # recent message ids, for de-duplication
_MAX_PROCESSED = 2000
_locks: dict[str, threading.Lock] = {}
LOCK_WAIT_S = 240   # longer than the worst case of every Gemini model timing out
_locks_guard = threading.Lock()


def _lock_for(sender: str) -> threading.Lock:
    """One lock per chat, so two quick messages from the same patient are handled in order."""
    with _locks_guard:
        return _locks.setdefault(sender, threading.Lock())


def _seen(message_id: str | None) -> bool:
    """True if this message id was already handled (providers resend webhooks on timeouts)."""
    if not message_id:
        return False
    with _locks_guard:
        if message_id in _processed:
            return True
        _processed[message_id] = None
        if len(_processed) > _MAX_PROCESSED:
            _processed.popitem(last=False)
    return False


def _is_greeting(text: str) -> bool:
    return text.lower().strip(" .!?,") in GREETINGS


def normalized(text: str) -> str:
    """Lower case, letters and single spaces only: "RESET!!", "Re-set" and " reset. " all match."""
    return " ".join(re.sub(r"[^a-z ]+", "", text.lower().replace("-", "")).split())


def command(text: str) -> str | None:
    """ "reset" or "stop" if the message is one of those commands, else None."""
    words = normalized(text).removesuffix(" please").removeprefix("please ")
    if words in RESET_WORDS:
        return "reset"
    if words in STOP_WORDS:
        return "stop"
    return None


def case_id_for(sender: str) -> str:
    """A case id with no phone number in it."""
    digest = hashlib.sha256(sender.encode("utf-8")).hexdigest()[:8]
    return f"WA_{digest}_{int(time.time())}"


def level_name(esi: int) -> str:
    return LEVELS[level(esi)][0]


def format_doctor_note(case_id: str, result) -> str:
    """The doctor's WhatsApp summary: priority, reasoning and SOAP note. Never sent to the patient."""
    lines = [f"New triage case {case_id}",
             f"Priority: ESI {result.esi} ({level_name(result.esi)})"]
    if result.escalated:
        lines.append(f"Raised by the safety step from ESI {result.esi_before_safety}")
    if result.meta.get("error"):
        lines.append(f"Warning: {result.meta['error']}")
    for part in ("subjective", "objective", "assessment", "plan"):
        if result.soap.get(part):
            lines.append(f"\n{part.upper()}: {result.soap[part]}")
    if result.citations:
        lines.append("\nGuideline sections: " + ", ".join(result.citations))
    return "\n".join(lines)


def patient_id_of(case_id: str) -> str | None:
    """The patient part of a WhatsApp case id (a hash of the sender): it groups one patient's cases."""
    parts = case_id.split("_")
    return parts[1] if case_id.startswith("WA_") and len(parts) >= 3 else None


def save_case(case_id: str, state: dict, patient_id: str | None = None,
              patient_label: str | None = None) -> Path:
    """Save the whole assessment for the doctor in case_records/ (gitignored). No phone number.

    patient_id keeps one patient's cases together in the doctors' website (history). WhatsApp cases use
    a hash of the sender; website cases use the name or ID the person typed, if any.
    """
    result = state["result"]
    record = {
        "case_id": case_id,
        "patient_id": patient_id or patient_id_of(case_id),
        "patient_label": patient_label,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "esi": result.esi,
        "level": level_name(result.esi),
        "esi_before_safety": result.esi_before_safety,
        "escalated": result.escalated,
        "risk_score": result.risk_score,
        "first_message": state.get("first_message"),
        "turns": state.get("turns") or [],
        "facts": state.get("facts") or {},
        "rationale": result.rationale,
        "citations": result.citations,
        "retrieved": [chunk.id for chunk in result.retrieved],
        "patient_message": result.patient_message,
        "soap": result.soap,
        "meta": {k: v for k, v in result.meta.items() if k != "raw_reply"},
    }
    CASE_DIR.mkdir(exist_ok=True)
    path = CASE_DIR / f"{case_id}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    case_store.save(json.loads(path.read_text(encoding="utf-8")))   # shared copy for the website; never raises
    return path


class ConversationManager:
    @staticmethod
    def handle_message(sender_id: str, message_text: str, profile_name: str = "",
                       message_id: str | None = None, reply_to_bot: bool = False) -> None:
        """Handle one incoming message. Safe to call from a background thread."""
        if _seen(message_id):
            return
        text = (message_text or "").strip()
        if not text:
            return

        lock = _lock_for(sender_id)
        if not lock.acquire(timeout=LOCK_WAIT_S):
            logger.error("The previous message from this chat is still being handled, giving up")
            send_whatsapp_message(sender_id, llm_errors.patient_message(llm_errors.BUSY))
            return
        try:
            ConversationManager._handle(sender_id, text, profile_name, reply_to_bot)
        except Exception as e:
            logger.error(f"Conversation error: {e}", exc_info=True)
            sessions.pop(sender_id, None)
            send_whatsapp_message(sender_id, ERROR_REPLY)
        finally:
            lock.release()

    @staticmethod
    def _handle(sender_id: str, text: str, profile_name: str, reply_to_bot: bool = False) -> None:
        session = sessions.get(sender_id)
        timeout = Config.SESSION_TIMEOUT_MIN * 60
        if session and time.time() - session["updated"] > timeout:
            logger.info("Session timed out, starting over")
            session = None
            sessions.pop(sender_id, None)

        if text == MEDIA_MARKER:
            # Only someone in an open interview gets the note; friends' voice notes stay private
            if session is not None:
                session["updated"] = time.time()
                send_whatsapp_message(sender_id, MEDIA_REPLY)
            return

        bare = gate.strip_keyword(text, Config.WHATSAPP_KEYWORD) if Config.WHATSAPP_KEYWORD else None
        if command(text if bare is None else bare) == "stop":
            sessions.pop(sender_id, None)
            finished.pop(sender_id, None)
            logger.info("Stop received, conversation ended")
            return

        decision = gate.decide(text, session, reply_to_bot, sender_id=sender_id)
        if session is None and _recently_finished(sender_id) and decision.reason != gate.KEYWORD:
            finished.pop(sender_id, None)
            send_whatsapp_message(sender_id, FINISHED_REPLY)
            return
        if not decision.forward:
            logger.info(f"Not for the bot ({decision.reason}), ignored")
            return
        if decision.reason == gate.KEYWORD and not decision.text:
            sessions.pop(sender_id, None)
            session = None
        text = decision.text or "hi"

        if command(text) == "reset":
            sessions.pop(sender_id, None)
            send_whatsapp_message(sender_id, RESET_REPLY)
            return

        state = session.get("state") if session else None
        finished.pop(sender_id, None)

        # New conversation: a bare greeting gets the welcome; anything else starts the agent.
        if state is None:
            if _is_greeting(text):
                sessions[sender_id] = {"state": None, "updated": time.time(), "welcomed": True}
                name = f" {profile_name}" if profile_name and profile_name != "User" else ""
                send_whatsapp_message(sender_id, WELCOME.format(name=name))
                return
            welcomed = bool(session and session.get("welcomed"))
            state = interviewer().start(text)
            ConversationManager._reply(sender_id, state, first=not welcomed)
            return

        state = interviewer().answer(state, text)
        ConversationManager._reply(sender_id, state, first=False)

    @staticmethod
    def _reply(sender_id: str, state: dict, first: bool) -> None:
        if not state.get("done"):
            sessions[sender_id] = {"state": state, "updated": time.time()}
            question = interviewer().reply_text(state)
            send_whatsapp_message(sender_id, (FIRST_QUESTION_INTRO if first else "") + question)
            return

        # Triage finished: the patient gets only the short message, the doctor gets the rest.
        sessions.pop(sender_id, None)
        result = state["result"]
        cause = llm_errors.cause_of(result.meta.get("error"))
        if cause and not (state.get("emergency") or result.escalated):
            # Gemini failed and no fixed rule decided the level (adaptive interview): no made-up ESI
            send_whatsapp_message(sender_id, llm_errors.patient_message(cause))
            return
        finished[sender_id] = time.time()
        message = result.patient_message or ERROR_REPLY
        if cause:
            message += "\n\n" + llm_errors.emergency_note(cause)
        send_whatsapp_message(sender_id, message)

        case_id = case_id_for(sender_id)
        path = save_case(case_id, state)
        logger.info(f"Case {case_id}: ESI {result.esi}, saved to {path}")
        if Config.DOCTOR_WHATSAPP_NUMBER:
            send_whatsapp_message(Config.DOCTOR_WHATSAPP_NUMBER, format_doctor_note(case_id, result))
