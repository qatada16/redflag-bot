"""Patient message and SOAP note, written after the triage and safety steps.

patient_message: the action for each ESI level is fixed in code, and the LLM only words it.
Every reply passes safety.check_message; an unsafe or failed reply is replaced by a fixed
template, so the patient never sees a diagnosis, a medicine or a critical reply without 1122.

draft_soap: the LLM writes Subjective, Objective and Assessment. The Plan is written in code and
holds only the priority and the referral.

Both use ACTION_PLAN_MODEL (flash-lite by default), which has its own quota, so messages don't
use up the triage model's quota. Replies are cached on disk like core.call_llm.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

from src.modules.action_plan.prompts import MEDICAL_TRIAGE_PROMPT, SOAP_PROMPT
from src.modules.red_flag_detection.safety import check_message, treatment_advice

load_dotenv()

MODEL = os.getenv("ACTION_PLAN_MODEL", "gemini-3.5-flash-lite")
TEMPLATE_ONLY = os.getenv("ACTION_PLAN_DEMO_MODE", "0") == "1"
CACHE_DIR = Path(os.getenv("LLM_CACHE_DIR", ".cache/llm"))
CACHE_ON = os.getenv("LLM_CACHE", "1") != "0"
SAFE_DEFAULT_ESI = 2

LEVELS = {
    1: ("IMMEDIATE", "🚨", "Your symptoms are serious.",
        "Call 1122 now for an ambulance. Do not drive yourself."),
    2: ("VERY URGENT", "⚠️", "Your condition needs urgent medical attention.",
        "Go to the Emergency Room within 1 hour. If you get worse on the way, call 1122."),
    3: ("URGENT", "🏥", "Your symptoms need to be checked by a doctor.",
        "See a doctor today."),
    4: ("STANDARD", "✅", "Your symptoms do not need emergency care right now.",
        "Monitor your symptoms, and visit a clinic if they get worse."),
    5: ("STANDARD", "✅", "Your symptoms do not need emergency care right now.",
        "Monitor your symptoms, and visit a clinic if they get worse."),
}
REFERRALS = {
    1: "emergency department now, by ambulance (1122)",
    2: "emergency department within 1 hour",
    3: "doctor the same day",
    4: "clinic or primary care if symptoms worsen",
    5: "clinic or primary care if symptoms worsen",
}


def level(esi: int) -> int:
    return esi if esi in LEVELS else SAFE_DEFAULT_ESI


@lru_cache(maxsize=1)
def client():
    import google.genai as genai

    from src.config.settings import Config

    return genai.Client(api_key=os.getenv("GOOGLE_API_KEY"),
                        http_options=genai.types.HttpOptions(timeout=Config.GEMINI_TIMEOUT_S * 1000))


def generate(prompt: str) -> str | None:
    """One LLM call with an on-disk cache. Returns None when there is no reply."""
    key = hashlib.sha256((MODEL + "\n" + prompt).encode("utf-8")).hexdigest()
    cached = CACHE_DIR / f"{key}.txt"
    if CACHE_ON and cached.exists():
        return cached.read_text(encoding="utf-8")
    if not os.getenv("GOOGLE_API_KEY"):
        return None
    try:
        text = (client().models.generate_content(model=MODEL, contents=prompt).text or "").strip()
    except Exception as error:
        print(f"[action plan] LLM call failed: {error}")
        return None
    if text and CACHE_ON:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(text, encoding="utf-8")
    return text or None


def template_message(esi: int) -> str:
    _, emoji, opening, action = LEVELS[level(esi)]
    return f"{emoji} {opening}\n{action}"


def message_prompt(esi: int, case_text: str) -> str:
    triage_level, _, _, action = LEVELS[level(esi)]
    return (
        f"{MEDICAL_TRIAGE_PROMPT}\n---\nINPUT DATA:\n"
        f"- Patient Complaint: {case_text}\n"
        f"- Triage Level: {triage_level}\n"
        f"- Required Medical Action (DO NOT CHANGE): {action}\n\n"
        "Generate the WhatsApp message now:"
    )


def patient_message(esi: int, case_text: str) -> str:
    """Short WhatsApp reply for the patient. Never names a diagnosis or a treatment."""
    if TEMPLATE_ONLY:
        return template_message(esi)
    reply = generate(message_prompt(esi, case_text))
    if reply and not check_message(reply, level(esi)):
        return reply
    return template_message(esi)


def parse_soap(text: str | None) -> dict | None:
    if not text:
        return None
    match = re.search(r"\{.*\}", text.replace("```json", "").replace("```", ""), re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    parts = ("subjective", "objective", "assessment")
    if not isinstance(data, dict) or not all(str(data.get(part, "")).strip() for part in parts):
        return None
    return {part: str(data[part]).strip() for part in parts}


def soap_plan(result) -> str:
    esi = level(result.esi)
    plan = f"Triage priority ESI {esi} ({LEVELS[esi][0].lower()}). Referral: {REFERRALS[esi]}."
    if result.escalated:
        plan += f" Raised from ESI {result.esi_before_safety} by the safety step."
    return plan


def template_soap(case_text: str, result) -> dict:
    return {
        "subjective": case_text,
        "objective": "See vital signs in the case description; not recorded if none were given.",
        "assessment": f"ESI {level(result.esi)}. {result.rationale.strip().split(chr(10))[0]}",
    }


def draft_soap(case_text: str, result) -> dict:
    """SOAP note for the receiving doctor. `result` is a TriageResult."""
    citations = ", ".join(result.citations) if result.citations else "none"
    prompt = SOAP_PROMPT.format(case_text=case_text, esi=level(result.esi),
                                rationale=result.rationale, citations=citations)
    note = None if TEMPLATE_ONLY else parse_soap(generate(prompt))
    if note and treatment_advice(" ".join(str(v) for v in note.values())):
        note = None                  # the note only describes: advice on treatment or tests is replaced
    note = note or template_soap(case_text, result)
    note["plan"] = soap_plan(result)
    return note
