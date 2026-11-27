"""Write each visit as a short case description, using only what is known at triage."""

from __future__ import annotations

import numpy as np
import pandas as pd

import complaints

CASE_TEXT_LABELS = {
    "fever-9weeksto74years": "Fever",
    "fever-75yearsorolder": "Fever",
    "fall>65": "Fall",
}
NOT_RECORDED = "not recorded"
FORBIDDEN_TERMS = [
    "esi", "acuity", "level", "admitted", "admission", "discharged", "disposition",
    "hospital", "insurance", "medicare", "medicaid", "race", "ethnicity",
]


def readable(label: str) -> str:
    if len(label) > 1 and label[1].islower():
        return label[0].lower() + label[1:]
    return label


def case_label(column: str) -> str:
    name = complaints.strip_prefix(column)
    return readable(CASE_TEXT_LABELS.get(name, complaints.LABELS[name]))


def join_naturally(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def complaint_phrases(df: pd.DataFrame) -> pd.Series:
    columns = complaints.complaint_columns(df)
    labels = np.array([case_label(column) for column in columns])
    is_other = np.array([column == "cc_other" for column in columns])
    present = df[columns].to_numpy() == 1
    named = present & ~is_other
    rows, positions = np.nonzero(named)
    grouped = pd.Series(labels[positions], index=rows).groupby(level=0).agg(lambda items: list(dict.fromkeys(items)))
    phrases = pd.Series("", index=np.arange(len(df)), dtype=object)
    phrases[grouped.index] = [
        f"Presenting complaint{'s' if len(items) > 1 else ''}: {join_naturally(items)}." for items in grouped
    ]
    phrases[phrases == ""] = "Presenting complaint: not in the standard complaint list."
    phrases.index = df.index
    return phrases


def vital_or_missing(values: pd.Series, template: str) -> pd.Series:
    text = pd.Series(NOT_RECORDED, index=values.index, dtype=object)
    recorded = values.notna()
    text[recorded] = [template.format(value) for value in values[recorded]]
    return text


def oxygen_phrase(df: pd.DataFrame) -> pd.Series:
    saturation = vital_or_missing(df["spo2"].round(), "{:.0f}%")
    device = df["o2_device"].map({1: " on supplemental oxygen", 0: " on room air"}).fillna("")
    return np.where(df["spo2"].notna(), saturation + device, saturation)


def vital_phrases(df: pd.DataFrame) -> pd.Series:
    blood_pressure = pd.Series(NOT_RECORDED, index=df.index, dtype=object)
    both = df["sbp"].notna() & df["dbp"].notna()
    blood_pressure[both] = [f"{s:.0f}/{d:.0f} mmHg" for s, d in zip(df.loc[both, "sbp"].round(), df.loc[both, "dbp"].round())]
    parts = pd.DataFrame({
        "heart rate": vital_or_missing(df["hr"].round(), "{:.0f} beats/min"),
        "blood pressure": blood_pressure,
        "respiratory rate": vital_or_missing(df["rr"].round(), "{:.0f} breaths/min"),
        "oxygen saturation": oxygen_phrase(df),
        "temperature": vital_or_missing(df["temp_c"], "{:.1f} °C"),
    }, index=df.index)
    listed = parts.apply(lambda column: column.name + " " + column).agg(", ".join, axis=1)
    none_recorded = df["n_vitals_recorded"] == 0
    return np.where(none_recorded, "Vital signs at triage: not recorded.", "Vital signs at triage: " + listed + ".")


def patient_phrase(df: pd.DataFrame) -> pd.Series:
    person = df["gender"].map({"Female": "woman", "Male": "man"}).astype(object)
    return df["age"].astype(int).astype(str) + "-year-old " + person + "."


def build(df: pd.DataFrame) -> pd.DataFrame:
    opening = patient_phrase(df) + " " + complaint_phrases(df)
    return pd.DataFrame({
        "case_text": opening + " " + pd.Series(vital_phrases(df), index=df.index),
        "case_text_no_vitals": opening,
    }, index=df.index)


def leaked_terms(texts: pd.Series) -> pd.Series:
    lowered = texts.str.lower()
    return pd.Series({term: lowered.str.contains(rf"\b{term}\b", regex=True).sum() for term in FORBIDDEN_TERMS})
