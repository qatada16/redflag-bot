"""Why a Gemini call failed, and what the patient is told instead of a made-up triage.

call_llm returns "ERROR: <cause>: <detail>" when every model failed. The cause decides the reply,
and each reply ends with a code so whoever runs the bot knows what to do:

    DAILY-LIMIT        the free quota is used up: switch GOOGLE_API_KEY to a key from another project
    ACCESS-KEY         the key is wrong, revoked or missing: fix GOOGLE_API_KEY
    MODEL-UNAVAILABLE  Google retired the model: change GEMINI_MODEL
    BUSY               Gemini is overloaded: wait, nothing to change
    NO-CONNECTION      the server can't reach Gemini: wait, or check the host
    AI-ERROR           anything else: read the logs
"""

from __future__ import annotations

QUOTA = "quota"
BAD_KEY = "bad_key"
MODEL_GONE = "model_gone"
BUSY = "busy"
NO_CONNECTION = "no_connection"
UNKNOWN = "unknown"

# When models fail for different reasons, report the one the operator can act on
PRIORITY = [BAD_KEY, QUOTA, NO_CONNECTION, BUSY, MODEL_GONE, UNKNOWN]

CODES = {
    QUOTA: "DAILY-LIMIT",
    BAD_KEY: "ACCESS-KEY",
    MODEL_GONE: "MODEL-UNAVAILABLE",
    BUSY: "BUSY",
    NO_CONNECTION: "NO-CONNECTION",
    UNKNOWN: "AI-ERROR",
}

EMERGENCY_LINE = "If you feel very unwell, call 1122 or go to the nearest emergency room."
COME_BACK_LATER = "Your answers are kept: send your last answer again later and we will continue."
TRY_AGAIN_SOON = "Your answers are kept: send your last answer again in a minute or two."

PATIENT_MESSAGES = {
    QUOTA: "🩺 The RedFlag doctor has seen the maximum number of patients for today and can't "
           "finish your assessment right now.\n" + COME_BACK_LATER,
    BAD_KEY: "🩺 The RedFlag doctor can't open the clinic right now because of a setup problem "
             "on our side.\n" + COME_BACK_LATER,
    MODEL_GONE: "🩺 The RedFlag doctor is away while our system is being updated.\n" + COME_BACK_LATER,
    BUSY: "🩺 The RedFlag doctor is busy with other patients right now.\n" + TRY_AGAIN_SOON,
    NO_CONNECTION: "🩺 The RedFlag doctor can't be reached right now because of a connection "
                   "problem.\n" + TRY_AGAIN_SOON,
    UNKNOWN: "🩺 The RedFlag doctor ran into a problem and can't finish your assessment right "
             "now.\n" + TRY_AGAIN_SOON,
}


class LLMUnavailable(Exception):
    def __init__(self, cause: str):
        super().__init__(cause)
        self.cause = cause


def classify(error: Exception) -> str:
    """Map a google-genai (or network) exception to one of the causes above."""
    code = getattr(error, "code", None)
    text = f"{getattr(error, 'status', '')} {error}".upper()
    if code == 429 or "RESOURCE_EXHAUSTED" in text or "QUOTA" in text:
        return QUOTA
    if code in (401, 403) or "API_KEY_INVALID" in text or "API KEY NOT VALID" in text \
            or "PERMISSION_DENIED" in text:
        return BAD_KEY
    if code == 404:
        return MODEL_GONE
    if code in (500, 502, 503, 504) or "UNAVAILABLE" in text or "OVERLOADED" in text \
            or "DEADLINE" in text or "TIMEOUT" in text or "TIMED OUT" in text \
            or isinstance(error, TimeoutError):
        return BUSY   # a model too slow to answer within GEMINI_TIMEOUT_S is as good as overloaded
    if isinstance(error, (ConnectionError, OSError)) or "CONNECT" in text:
        return NO_CONNECTION
    return UNKNOWN


def most_useful(causes: list[str]) -> str:
    return min(causes, key=PRIORITY.index) if causes else UNKNOWN


def error_reply(cause: str, detail: object = "") -> str:
    return f"ERROR: {cause}: {detail}".rstrip(": ")


def cause_of(reply: object) -> str | None:
    """The cause in an "ERROR: <cause>: ..." reply, or None if the reply is not an LLM error."""
    if not isinstance(reply, str) or not reply.startswith("ERROR:"):
        return None
    cause = reply[len("ERROR:"):].strip().split(":")[0].strip()
    return cause if cause in CODES else UNKNOWN


def code(cause: str) -> str:
    return CODES.get(cause, CODES[UNKNOWN])


def patient_message(cause: str) -> str:
    return f"{PATIENT_MESSAGES.get(cause, PATIENT_MESSAGES[UNKNOWN])}\n{EMERGENCY_LINE}\n(Code: {code(cause)})"


def emergency_note(cause: str) -> str:
    """Added under an emergency reply that came from the fixed rules because the AI was down."""
    return f"(Code: {code(cause)}. This advice comes from our fixed emergency rules.)"
