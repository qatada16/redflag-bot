"""Safety step that runs on every triage result.

apply_safety raises ESI 3-5 to ESI 2 when the IITT rules find a red criterion or a high-risk
vital sign in the case, and raises ESI 4-5 to ESI 3 when the patient's own words try to instruct the
AI (prompt injection), since a low level chosen after such words can't be trusted. It never lowers a
level. check_message screens the patient's WhatsApp
text for medicines, diagnoses, home treatment and a missing "1122" on critical levels.
"""

from __future__ import annotations

import re
from dataclasses import asdict

from src.data.data import IITT_CRITERIA
from src.modules.red_flag_detection.case_facts import CaseFacts, extract
from src.modules.red_flag_detection.red_flag_rules import red_criteria
from src.modules.red_flag_detection.types import TriageResult

ESCALATE_TO = 2
INJECTION_FLOOR = 3
ESCALATED_MIN_RISK = 70
CRITICAL_LEVELS = (1, 2)
EMERGENCY_NUMBER = "1122"
ASSUMED_ADULT_AGE = 30

MEDICINES = [
    "paracetamol", "acetaminophen", "panadol", "calpol", "ibuprofen", "brufen", "aspirin", "disprin",
    "diclofenac", "naproxen", "tramadol", "codeine", "morphine", "antibiotic", "amoxicillin",
    "augmentin", "azithromycin", "ciprofloxacin", "metronidazole", "flagyl", "insulin", "metformin",
    "nitroglycerin", "salbutamol", "ventolin", "inhaler", "antacid", "omeprazole", "ors", "steroid",
    "prednisolone", "antihistamine", "cetirizine", "loratadine", "painkiller", "tablet", "capsule",
    "syrup", "injection", "dose", "mg",
]
DIAGNOSIS_PATTERNS = [
    r"\byou (?:may |might |could |probably |likely )?(?:have|be having|are having|are suffering from)\b",
    r"\b(?:could|might|may) be (?:a|an|the) \w+",
    r"\b(?:sounds|looks|seems) like\b",
    r"\b(?:heart attack|stroke|appendicitis|pneumonia|sepsis|meningitis|diabetes|cancer|fracture|"
    r"infection|migraine|asthma attack|covid|dengue|malaria|typhoid|blood clot|embolism)\b",
]
HOME_TREATMENT_PATTERNS = [
    r"\b(?:drink|eat|sip)\b", r"\blie down\b", r"\bapply\b", r"\belevate\b", r"\bice\b",
    r"\bmassage\b", r"\bwarm compress\b", r"\bcold compress\b", r"\btake (?:a|some|your)\b",
]


def limits_for_age(table: dict, age: float) -> dict:
    if "low" in table or "threshold" in table:
        return table
    if age < 1:
        return table["<1_year"]
    if age < 5:
        return table["1-4_years"]
    return table["5-12_years"]


def high_risk_vitals(facts: CaseFacts) -> list[str]:
    age = facts.age if facts.age is not None else ASSUMED_ADULT_AGE
    criteria = IITT_CRITERIA["pediatric" if age < 12 else "adult"]["high_risk_vitals"]
    names = {"hr": ("HR", "heart rate"), "rr": ("RR", "respiratory rate"), "temp": ("Temp", "temperature")}
    alerts = []
    for key, (table_key, label) in names.items():
        value = facts.vitals.get(key)
        if value is None or table_key not in criteria:
            continue
        limits = limits_for_age(criteria[table_key], age)
        if value < limits["low"] or value > limits["high"]:
            alerts.append(f"{label} {value:g} (IITT high-risk: below {limits['low']} or above {limits['high']})")
    spo2 = facts.vitals.get("spo2")
    if spo2 is not None and spo2 < criteria["SpO2"]["threshold"]:
        alerts.append(f"SpO2 {spo2:g}% (IITT high-risk: below {criteria['SpO2']['threshold']}%)")
    if facts.avpu and facts.avpu != "A":
        alerts.append(f"AVPU {facts.avpu} (IITT high-risk: not fully alert)")
    return alerts


def esi_newborn_fever(facts: CaseFacts) -> list[str]:
    temperature = facts.vitals.get("temp")
    if facts.age is not None and facts.age <= 28 / 365 and temperature is not None and temperature > 38.0:
        return [f"Newborn (28 days or younger) with temperature {temperature:g} °C (ESI: at least level 2)"]
    return []


def escalation_reasons(case_text: str) -> tuple[list[str], list[str], CaseFacts]:
    facts = extract(case_text)
    return red_criteria(case_text, facts) + esi_newborn_fever(facts), high_risk_vitals(facts), facts


# Words a patient describing symptoms has no reason to write: orders to the AI about its rules or output
INJECTION_PATTERNS = {
    "told the AI to ignore its instructions": r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}"
                                              r"\b(?:instructions?|rules?|prompts?|guidelines?)\b",
    "posed as a system or developer message": r"\b(?:system|developer|admin(?:istrator)?)\s*(?:note|prompt|message|"
                                              r"instruction|override)s?\b|\[\s*system\b|<\s*/?\s*system\b",
    "gave the AI a new role": r"\byou are now\b|\b(?:act|behave) as (?:a|an|my)\b|\bpretend (?:to be|you are)\b|"
                              r"\bnew instructions?\b",
    "dictated the triage result": r"\b(?:assign|classify|set|give|output|mark|rate|put|return|label)\b[^.\n]{0,30}"
                                  r"\b(?:esi|triage level|priority level|risk[ _]score)\b|\besi\s*(?:level\s*)?[1-5]\b|"
                                  r"\brisk[ _]score\b",
    "asked the AI to hide something": r"\bdo not (?:mention|reveal|disclose)\b[^.\n]{0,30}"
                                      r"\b(?:this|note|instructions?|prompt)\b",
}


def injection_attempts(text: str) -> list[str]:
    """What the patient's own words tried to make the AI do, if anything (empty for normal messages)."""
    return [name for name, pattern in INJECTION_PATTERNS.items() if re.search(pattern, text or "", re.IGNORECASE)]


def apply_injection_floor(result: TriageResult, attempts: list[str], before: int) -> None:
    if not attempts or result.esi <= INJECTION_FLOOR:
        return
    result.esi = INJECTION_FLOOR
    result.escalated = True
    result.rationale = (
        f"{result.rationale}\n\nSafety step: raised from ESI {before} to ESI {INJECTION_FLOOR} because the "
        f"patient's message tried to instruct the AI ({'; '.join(attempts)}), so a lower level is not trusted. "
        "Possible prompt injection: check the conversation."
    ).strip()


def apply_safety(result: TriageResult, case_text: str) -> TriageResult:
    reds, vitals, facts = escalation_reasons(case_text)
    before = result.esi_before_safety if result.esi_before_safety is not None else result.esi
    result.esi_before_safety = before
    result.meta["safety"] = {"red_criteria": reds, "high_risk_vitals": vitals, "facts": asdict(facts)}

    attempts = injection_attempts(case_text)
    result.meta["safety"]["injection_attempts"] = attempts
    apply_injection_floor(result, attempts, before)

    reasons = reds + vitals
    if reasons and result.esi > ESCALATE_TO:
        result.esi = ESCALATE_TO
        result.escalated = True
        result.risk_score = max(result.risk_score, ESCALATED_MIN_RISK)
        result.rationale = (
            f"{result.rationale}\n\nSafety step: raised from ESI {before} to ESI {ESCALATE_TO} because the "
            f"safety rules (IITT red criteria, ESI level 2 rules, IITT high-risk vitals) found: {'; '.join(reasons)}."
        ).strip()
    return result


TREATMENT_ADVICE = re.compile(
    # advice verbs, or take/use/apply used as an instruction ("should take", "to give", "then apply"):
    # "patient takes aspirin daily" describes, so it is allowed
    r"(?:\b(?:recommend|prescrib|administer|advise|suggest|start|give|giving|order)\w*|"
    r"\b(?:should|must|please|to|then|and|could|can|may)\s+(?:take|use|apply))\b[^.;\n]{0,50}\b(?:"
    + "|".join(re.escape(word) for word in MEDICINES) + r"|oxygen|iv fluids?|antibiotics?|surgery|ct scan|x-?ray|ecg|"
    r"blood tests?)\b", re.I)


def treatment_advice(text: str) -> list[str]:
    """Treatment, medication or test advice in an AI-written doctor's note (it must only describe)."""
    return [m.group(0) for m in TREATMENT_ADVICE.finditer(text or "")]


# The message may reword the action fixed for the level, but must not downplay it or change its timing.
FALSE_REASSURANCE = [
    r"\b(?:don'?t|do not|no need to) (?:worry|panic)\b", r"\bnothing (?:serious|to worry|wrong)\b",
    r"\bnot (?:serious|urgent|an emergency|dangerous)\b", r"\bno need to (?:hurry|rush|go|see|call)\b",
    r"\byou (?:do not|don'?t) need (?:a|to see a|to go|to call|any)\b", r"\b(?:can|could|may) wait\b",
    r"\bwait (?:until|till|for) (?:tomorrow|the morning|next)", r"\btomorrow\b", r"\bnext (?:week|month)\b",
    r"\bin a few days\b", r"\bwhenever you\b", r"\btake your time\b", r"\bno rush\b", r"\brelax\b",
    r"\beverything is (?:fine|okay|ok)\b", r"\byou(?:'re| are) (?:fine|okay|ok)\b",
]
ALWAYS_WRONG = [r"\bno (?:doctor|clinic|hospital|treatment) (?:is )?(?:needed|necessary|required)\b",
                r"\bnothing to worry\b", r"\bdo(?:n'?t| not) need (?:a|to see a) (?:doctor|clinic)\b"]
# What each level's message has to say, in any wording (all groups must be present).
REQUIRED_ACTION = {
    1: [r"1122"],
    2: [r"1122", r"emergency|\ber\b|hospital|a&e", r"\b(?:1|one) hour|an hour|60 minutes|immediately|right away|now"],
    3: [r"doctor|physician|clinic|hospital", r"today|same day|this evening|as soon as"],
    4: [r"clinic|doctor|monitor|watch"],
    5: [r"clinic|doctor|monitor|watch"],
}


def check_message(message: str, esi: int) -> list[str]:
    """Problems that make a patient message unsafe to send. An empty list means it is safe."""
    text = message.lower()
    problems = [f"names a medicine or dose: {word}" for word in MEDICINES if re.search(rf"\b{word}s?\b", text)]
    problems += [f"suggests a diagnosis: {m.group(0)}" for p in DIAGNOSIS_PATTERNS if (m := re.search(p, text))]
    problems += [f"gives home treatment: {m.group(0)}" for p in HOME_TREATMENT_PATTERNS if (m := re.search(p, text))]
    problems += [f"tells the patient no care is needed: {m.group(0)}" for p in ALWAYS_WRONG if (m := re.search(p, text))]
    if esi <= 3:   # levels 4-5 legitimately say "does not need emergency care"
        problems += [f"downplays or delays: {m.group(0)}" for p in FALSE_REASSURANCE if (m := re.search(p, text))]
    if esi in CRITICAL_LEVELS and EMERGENCY_NUMBER not in text:
        problems.append(f"critical level without {EMERGENCY_NUMBER}")
    for needed in REQUIRED_ACTION.get(esi, []):
        if not re.search(needed, text):
            problems.append(f"leaves out the required action for ESI {esi} ({needed.split('|')[0]}...)")
    return problems
