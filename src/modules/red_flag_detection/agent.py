"""The triage agent: an adaptive interview, then retrieval, triage, the safety step and the messages.

One LangGraph graph serves WhatsApp, the terminal chat and run_case. It runs once per patient message:

    START ──> interview ──(asks a question)──> END       the caller sends the question and waits
      │           │
      │           └──(enough information or emergency)──> triage ──> finish ──> END
      └──(no questions allowed, or the limit is reached)──> triage

- interview: one LLM call reads the whole conversation, pulls out the facts, and decides whether
  another question would change the priority. It stops at once on an emergency, either because the
  LLM flags one or because the IITT rules in core.py find a red criterion.
- triage: retrieves guideline chunks and assigns ESI 1-5 (triage.assign).
- finish: safety step, patient message and SOAP note (triage.finish).

Usage:
    state = start("I have chest pain")       # new conversation
    reply_text(state)                         # the next question, or the final patient message
    state = answer(state, "since 1 hour")     # the patient's reply
    state["done"], state["result"]            # True and a TriageResult once triage has run
"""

from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src.modules.red_flag_detection import triage
from src.modules.red_flag_detection.core import assess_iitt_triage, call_llm
from src.modules.red_flag_detection.types import TriageResult

MAX_QUESTIONS = 6
DEFAULT_AGE = 30  # only used by the IITT rule check when the age is still unknown
YES_WORDS = {"yes", "y", "yeah", "yep", "haan", "han", "ji", "jee", "ji haan"}
NO_WORDS = {"no", "n", "nope", "nah", "none", "nahi", "nahin", "not really", "i don't know", "i dont know",
            "don't know", "dont know", "not sure", "(no answer)"}
VITAL_KEYS = ("hr", "rr", "temp", "spo2", "bp", "avpu")


class AgentState(TypedDict, total=False):
    first_message: str
    turns: list[dict]              # [{"question": ..., "answer": ...}], every answer kept, yes/no included
    pending_question: str | None   # question waiting for the patient's answer
    facts: dict                    # age, sex, symptoms, red_flags, vitals pulled from the conversation
    emergency: bool
    stop_reason: str | None
    max_questions: int
    use_rag: bool
    safety: bool
    with_messages: bool
    result: TriageResult | None
    done: bool
    errors: list[str]


# --- interview -----------------------------------------------------------------------------------

def conversation_text(state: AgentState) -> str:
    lines = [f"Patient's first message: {state['first_message']}"]
    for i, turn in enumerate(state.get("turns") or [], 1):
        lines.append(f"Q{i}: {turn['question']}")
        lines.append(f"A{i}: {turn['answer']}")
    return "\n".join(lines)


def build_interview_prompt(state: AgentState) -> str:
    asked = len(state.get("turns") or [])
    limit = state.get("max_questions", MAX_QUESTIONS)
    return (
        "You are the intake assistant of a WhatsApp triage service. You interview a patient, or someone "
        "writing for them, before a triage nurse assigns a priority. You never give a diagnosis, a "
        "treatment or any medical advice.\n\n"
        f"Conversation so far:\n{conversation_text(state)}\n\n"
        f"Questions asked so far: {asked} of at most {limit}.\n\n"
        "Your job:\n"
        "1. Pull out the facts the patient has given. Leave out anything they have not said.\n"
        "2. If there is any sign of a life-threatening emergency (for example not breathing normally, "
        "chest pain with sweating or spreading to the arm or jaw, sudden severe headache, confusion or "
        "fainting, heavy bleeding, a seizure, signs of stroke), set emergency to true and stop. "
        "Do not keep asking.\n"
        "3. Otherwise decide whether one more question would change how urgent this is. Ask about what "
        "matters most for urgency: danger signs, when it started and how fast it got worse, how severe "
        "it is, the age if unknown, pregnancy if relevant, and vital signs only if the patient may know "
        "them (a home thermometer, a blood pressure machine or a pulse oximeter).\n"
        "4. Stop as soon as more questions would not change the priority.\n\n"
        "Rules for the question: one question about one thing only. Never join two things with 'and' "
        "or 'or' (ask 'Did it start suddenly?' and, separately, 'How severe is it?'), because a single "
        "'yes' would then confirm both. Under 20 words, plain words, in the same language "
        "the patient writes in. No diagnosis, no advice, and never repeat a question already asked.\n\n"
        "Return only JSON, with no other text:\n"
        '{"facts": {"age": <number or null>, "sex": "male" | "female" | null, '
        '"symptoms": ["..."], "red_flags": ["..."], '
        '"vitals": {"hr": <bpm or null>, "rr": <breaths per minute or null>, "temp": <deg C or null>, '
        '"spo2": <percent or null>, "bp": "<systolic/diastolic>" or null}}, '
        '"emergency": true | false, "action": "ask" | "stop", '
        '"question": "<the next question, or empty when stopping>"}'
    )


def normalize_facts(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    try:
        age = int(raw.get("age")) if raw.get("age") not in (None, "") else None
    except (ValueError, TypeError):
        age = None
    sex = raw.get("sex") if raw.get("sex") in ("male", "female") else None
    as_list = lambda value: [str(x) for x in value] if isinstance(value, list) else []
    vitals_raw = raw.get("vitals") if isinstance(raw.get("vitals"), dict) else {}
    vitals = {k: str(v) for k, v in vitals_raw.items() if k in VITAL_KEYS and v not in (None, "")}
    return {"age": age, "sex": sex, "symptoms": as_list(raw.get("symptoms")),
            "red_flags": as_list(raw.get("red_flags")), "vitals": vitals}


def iitt_red(facts: dict) -> bool:
    """True if the IITT rules in core.py put these facts in the RED (resuscitation) category."""
    findings = facts.get("symptoms", []) + facts.get("red_flags", [])
    if not findings and not facts.get("vitals"):
        return False
    sex = {"male": "M", "female": "F"}.get(facts.get("sex"), "Unknown")
    age = facts["age"] if facts.get("age") is not None else DEFAULT_AGE
    result = assess_iitt_triage(age, findings, dict(facts.get("vitals", {})), sex)
    return result["triage_level"] == "RED"


def interview_node(state: AgentState) -> dict:
    turns = state.get("turns") or []
    reply = call_llm(build_interview_prompt(state))
    data = triage.extract_json(reply)
    if data is None:
        # Never leave the patient waiting on a broken reply: stop asking and triage what we have.
        error = reply if reply.startswith("ERROR:") else "Unparseable interview reply"
        return {"pending_question": None, "stop_reason": f"interview failed ({error})",
                "errors": (state.get("errors") or []) + [error]}

    facts = normalize_facts(data.get("facts"))
    question = str(data.get("question") or "").strip()
    emergency = bool(data.get("emergency")) or iitt_red(facts)

    if emergency:
        stop_reason = "emergency"
    elif data.get("action") != "ask" or not question:
        stop_reason = "enough information"
    elif len(turns) >= state.get("max_questions", MAX_QUESTIONS):
        stop_reason = "question limit"
    else:
        return {"facts": facts, "emergency": False, "pending_question": question, "stop_reason": None}
    return {"facts": facts, "emergency": emergency, "pending_question": None, "stop_reason": stop_reason}


# --- triage --------------------------------------------------------------------------------------

def facts_summary(facts: dict) -> str:
    parts = []
    if facts.get("age") is not None:
        parts.append(f"age {facts['age']}")
    if facts.get("sex"):
        parts.append(facts["sex"])
    if facts.get("symptoms"):
        parts.append("symptoms: " + ", ".join(facts["symptoms"]))
    if facts.get("red_flags"):
        parts.append("red flags: " + ", ".join(facts["red_flags"]))
    if facts.get("vitals"):
        parts.append("vital signs: " + ", ".join(f"{k} {v}" for k, v in facts["vitals"].items()))
    return "; ".join(parts)


def case_text_from_state(state: AgentState) -> str:
    """The case as the triage step sees it. With no interview, it is exactly the first message."""
    turns = state.get("turns") or []
    summary = facts_summary(state.get("facts") or {})
    if not turns and not summary:
        return state["first_message"]
    text = conversation_text(state)
    return f"{text}\nDetails gathered: {summary}" if summary else text


def _answer_kind(text: str) -> str:
    """"yes" or "no" when the answer says nothing else, otherwise "other"."""
    word = text.lower().strip(" .!?,")
    if word in YES_WORDS:
        return "yes"
    return "no" if word in NO_WORDS else "other"


SEVERITY_QUESTION = re.compile(r"0 ?(?:to|-) ?10|zero to ten|\bscale\b|how (?:bad|severe|strong|painful)", re.I)


def answer_as_finding(question: str, answer: str) -> str | None:
    """What one answer tells the rules, or None when it adds nothing.

    - "yes": the question itself is the finding ("Does the pain spread to your arm" is now reported).
    - "no" / "I don't know": nothing, so the question's words can't count as a symptom.
    - a bare number to a 0-10 question: "severity 8 out of 10", so the severe-pain rule can see it.
    - anything else: the answer as written.
    """
    kind = _answer_kind(answer)
    if kind == "yes":
        return question.rstrip("? ")
    if kind == "no":
        return None
    number = re.fullmatch(r"\s*(\d{1,2})(?:\s*(?:/|out of)\s*10)?\s*[.!]?\s*", answer)
    if number and int(number.group(1)) <= 10 and SEVERITY_QUESTION.search(question):
        return f"severity {int(number.group(1))} out of 10"
    return answer


def safety_text_from_state(state: AgentState) -> str:
    """The conversation as the safety rules should read it: only what the patient said.

    The rules look for words such as "confused", so a question the patient answered "no" to must not be
    in the text, and one answered "yes" must be. Each part starts with a few neutral words, because the
    rules ignore a match within three words of a "no", and one answer must not cancel the next.
    """
    turns = state.get("turns") or []
    facts = state.get("facts") or {}
    if not turns and not facts_summary(facts):
        return state["first_message"]

    parts = [found for turn in turns if (found := answer_as_finding(turn["question"], turn["answer"]))]
    for finding in facts.get("symptoms", []) + facts.get("red_flags", []):
        if not finding.lower().startswith(("no ", "not ", "denies", "without")):
            parts.append(finding)
    lines = [state["first_message"]] + [f"The patient then also reported: {part}" for part in parts]
    measured = facts_summary({k: facts.get(k) for k in ("age", "sex", "vitals")})
    if measured:
        lines.append(f"Details gathered for this case: {measured}")
    return ".\n".join(lines)


def triage_node(state: AgentState) -> dict:
    result = triage.assign(case_text_from_state(state), use_rag=state.get("use_rag", True))
    turns = state.get("turns") or []
    result.meta.update({
        "n_questions": len(turns),
        "stop_reason": state.get("stop_reason") or ("question limit" if turns else "no interview"),
        "emergency": state.get("emergency", False),
        "interview_errors": state.get("errors") or [],
    })
    return {"result": result}


def finish_node(state: AgentState) -> dict:
    result = state["result"]
    safety = state.get("safety", True)
    if safety and state.get("emergency") and result.esi > triage.SAFE_DEFAULT_ESI:
        # The interview was cut short for an emergency, so the patient is never sent home on it.
        result.rationale += (f"\n\nRaised from ESI {result.esi} to ESI {triage.SAFE_DEFAULT_ESI}: "
                             "the interview was stopped for an emergency.")
        result.esi = triage.SAFE_DEFAULT_ESI
        result.risk_score = max(result.risk_score, 70)
        result.escalated = True
    result = triage.finish(result, case_text_from_state(state), safety=safety,
                           with_messages=state.get("with_messages", True),
                           safety_text=safety_text_from_state(state))
    return {"result": result, "done": True}


# --- graph ---------------------------------------------------------------------------------------

def route_start(state: AgentState) -> str:
    limit = state.get("max_questions", MAX_QUESTIONS)
    if limit <= 0 or len(state.get("turns") or []) >= limit:
        return "triage"
    return "interview"


def route_after_interview(state: AgentState) -> str:
    return "wait" if state.get("pending_question") else "triage"


def build_agent_graph():
    builder = StateGraph(AgentState)
    builder.add_node("interview", interview_node)
    builder.add_node("triage", triage_node)
    builder.add_node("finish", finish_node)
    builder.add_conditional_edges(START, route_start, {"interview": "interview", "triage": "triage"})
    builder.add_conditional_edges("interview", route_after_interview, {"wait": END, "triage": "triage"})
    builder.add_edge("triage", "finish")
    builder.add_edge("finish", END)
    return builder.compile()


_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_agent_graph()
    return _graph


# --- public API ----------------------------------------------------------------------------------

def start(first_message: str, use_rag: bool = True, max_questions: int = MAX_QUESTIONS,
          safety: bool = True, with_messages: bool = True) -> AgentState:
    """Begin a conversation with the patient's first message."""
    state: AgentState = {
        "first_message": first_message.strip(), "turns": [], "pending_question": None, "facts": {},
        "emergency": False, "stop_reason": None, "max_questions": max_questions, "use_rag": use_rag,
        "safety": safety, "with_messages": with_messages, "result": None, "done": False, "errors": [],
    }
    return _get_graph().invoke(state)


def answer(state: AgentState, text: str) -> AgentState:
    """Add the patient's answer to the pending question and run the graph again."""
    if state.get("done"):
        return state
    if state.get("pending_question"):
        turn = {"question": state["pending_question"], "answer": text.strip() or "(no answer)"}
        state = {**state, "turns": (state.get("turns") or []) + [turn], "pending_question": None}
    return _get_graph().invoke(state)


def reply_text(state: AgentState) -> str:
    """What to send the patient now: the next question, or the final message."""
    if state.get("pending_question"):
        return state["pending_question"]
    if state.get("result") is not None:
        return state["result"].patient_message
    return ""
