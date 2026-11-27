"""Safety step that runs on every triage result.

apply_safety raises ESI 3-5 to ESI 2 when the IITT rules find a red criterion or a high-risk
vital sign in the case. It never lowers a level. check_message screens the patient's WhatsApp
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


def apply_safety(result: TriageResult, case_text: str) -> TriageResult:
    reds, vitals, facts = escalation_reasons(case_text)
    before = result.esi_before_safety if result.esi_before_safety is not None else result.esi
    result.esi_before_safety = before
    result.meta["safety"] = {"red_criteria": reds, "high_risk_vitals": vitals, "facts": asdict(facts)}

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


def check_message(message: str, esi: int) -> list[str]:
    """Problems that make a patient message unsafe to send. An empty list means it is safe."""
    text = message.lower()
    problems = [f"names a medicine or dose: {word}" for word in MEDICINES if re.search(rf"\b{word}s?\b", text)]
    problems += [f"suggests a diagnosis: {m.group(0)}" for p in DIAGNOSIS_PATTERNS if (m := re.search(p, text))]
    problems += [f"gives home treatment: {m.group(0)}" for p in HOME_TREATMENT_PATTERNS if (m := re.search(p, text))]
    if esi in CRITICAL_LEVELS and EMERGENCY_NUMBER not in text:
        problems.append(f"critical level without {EMERGENCY_NUMBER}")
    return problems
