"""Read age, sex and vital signs out of a case description.

The text can be a Phase 1 case text, a patient's own WhatsApp message, or an interview
transcript ending in "Details gathered: ...". Anything not stated is left as None.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

NUMBER = r"(\d{2,3}(?:\.\d+)?)"

AGE_PATTERNS = [
    (r"\b(\d{1,3})[- ](?:year|yr)s?[- ]old\b", 1.0),
    (r"\b(?:age|aged)[: ]+(\d{1,3})\b", 1.0),
    (r"\b(\d{1,3})\s*(?:y/o|yo|years? of age)\b", 1.0),
    (r"\b(\d{1,2})[- ](?:month|mo)s?[- ]old\b", 1 / 12),
    (r"\b(\d{1,2})[- ](?:week|wk)s?[- ]old\b", 7 / 365),
    (r"\b(\d{1,2})[- ]days?[- ]old\b", 1 / 365),
]

VITAL_PATTERNS = {
    "hr": [rf"\b(?:heart rate|pulse|hr)\b[^0-9\n]{{0,12}}{NUMBER}"],
    "rr": [
        rf"\b(?:respiratory rate|resp\.? rate|rr)\b[^0-9\n]{{0,12}}{NUMBER}",
        rf"\bbreathing\D{{0,12}}{NUMBER}\s*(?:times|breaths)",
    ],
    "spo2": [rf"\b(?:oxygen saturation|oxygen level|oxygen|spo2|sao2|sats?)\b[^0-9\n]{{0,12}}{NUMBER}"],
    "temp": [rf"\b(?:temperature|temp|fever of|fever)\b[^0-9\n]{{0,12}}{NUMBER}"],
}
BLOOD_PRESSURE = r"\b(?:blood pressure|bp)\b[^0-9\n]{0,12}(\d{2,3})\s*/\s*(\d{2,3})"
AVPU = r"\bavpu[: ]+([avpu])\b"

FEMALE_WORDS = r"\b(woman|female|girl|lady|she|her|mother|wife|pregnant)\b"
MALE_WORDS = r"\b(man|male|boy|he|him|his|father|husband)\b"


@dataclass
class CaseFacts:
    age: float | None = None
    sex: str = "Unknown"
    vitals: dict[str, float] = field(default_factory=dict)
    systolic: float | None = None
    diastolic: float | None = None
    avpu: str | None = None


def find_age(text: str) -> float | None:
    for pattern, scale in AGE_PATTERNS:
        match = re.search(pattern, text, flags=re.I)
        if match:
            return float(match.group(1)) * scale
    return None


def find_sex(text: str) -> str:
    female = len(re.findall(FEMALE_WORDS, text, flags=re.I))
    male = len(re.findall(MALE_WORDS, text, flags=re.I))
    if female > male:
        return "F"
    if male > female:
        return "M"
    return "Unknown"


def find_vital(text: str, patterns: list[str]) -> float | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I)
        if match:
            return float(match.group(1))
    return None


def plausible(name: str, value: float) -> float | None:
    if name == "temp" and value > 50:
        value = round((value - 32) * 5 / 9, 1)
    limits = {"hr": (20, 300), "rr": (4, 80), "spo2": (40, 100), "temp": (25, 45)}
    low, high = limits[name]
    return value if low <= value <= high else None


def extract(text: str) -> CaseFacts:
    facts = CaseFacts(age=find_age(text), sex=find_sex(text))
    for name, patterns in VITAL_PATTERNS.items():
        value = find_vital(text, patterns)
        value = plausible(name, value) if value is not None else None
        if value is not None:
            facts.vitals[name] = value
    pressure = re.search(BLOOD_PRESSURE, text, flags=re.I)
    if pressure:
        facts.systolic, facts.diastolic = float(pressure.group(1)), float(pressure.group(2))
    avpu = re.search(AVPU, text, flags=re.I)
    if avpu:
        facts.avpu = avpu.group(1).upper()
    return facts
