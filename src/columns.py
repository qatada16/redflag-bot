"""Column groups in the raw file, and the columns this project works with."""

from __future__ import annotations

import re

# Known at triage, before the clinician assigns ESI or the visit ends.
TRIAGE_CONTEXT = [
    "dep_name", "age", "gender", "ethnicity", "race", "lang", "religion",
    "maritalstatus", "employstatus", "insurance_status", "arrivalmode",
    "arrivalmonth", "arrivalday", "arrivalhour_bin", "previousdispo",
]
TARGET = "esi"
# Only known after the visit. Kept for EDA, never allowed in a case description.
AFTER_TRIAGE = ["disposition"]
PRIOR_USE = ["n_edvisits", "n_admissions", "n_surgeries"]
VITALS_RAW = [
    "triage_vital_hr", "triage_vital_sbp", "triage_vital_dbp", "triage_vital_rr",
    "triage_vital_o2", "triage_vital_o2_device", "triage_vital_temp",
]


def column_group(name: str, position: int) -> str:
    """Return the group a raw column belongs to.

    Past-diagnosis flags have no shared prefix, so they are identified by their
    place in the file: they sit directly after the 17 demographic and triage
    columns and before the prior-use counts.
    """
    if position < 17:
        return "Demographics and triage context"
    if 17 <= position <= 297:
        return "Past diagnoses (flags)"
    if name.startswith("n_"):
        return "Prior hospital use (counts)"
    if name.startswith("triage_vital"):
        return "Triage vital signs"
    if name.startswith("cc_"):
        return "Chief complaint (flags)"
    if name.startswith("meds_"):
        return "Outpatient medications (counts)"
    if 686 <= position <= 713:
        return "Past vital signs"
    if 714 <= position <= 722:
        return "Past imaging and EKG (counts)"
    if re.search(r"_(last|min|max|median|npos|count)$", name):
        return "Past lab results"
    raise ValueError(f"Column not assigned to a group: {name}")
