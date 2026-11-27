"""High-risk vital signs from the WHO/ICRC/MSF Interagency Integrated Triage Tool, age 12 and over.

A value outside the safe range sends the patient up a triage level. Temperature is in °C.
"""

from __future__ import annotations

import pandas as pd

HIGH_RISK_VITALS = {
    "hr": (60, 130),
    "rr": (10, 30),
    "temp_c": (36, 39),
    "spo2": (92, None),
}

VITAL_STATUS_ORDER = ["High-risk vital", "Recorded, none high-risk", "No vitals recorded"]


def high_risk_flags(df: pd.DataFrame) -> pd.DataFrame:
    flags = {}
    for vital, (low, high) in HIGH_RISK_VITALS.items():
        below = df[vital] < low
        above = df[vital] > high if high is not None else False
        flags[vital] = below | above
    return pd.DataFrame(flags, index=df.index)


def has_high_risk_vital(df: pd.DataFrame) -> pd.Series:
    return high_risk_flags(df).any(axis=1)


def vital_status(df: pd.DataFrame) -> pd.Series:
    no_vitals = df[list(HIGH_RISK_VITALS)].isna().all(axis=1)
    status = pd.Series(VITAL_STATUS_ORDER[1], index=df.index)
    status[has_high_risk_vital(df)] = VITAL_STATUS_ORDER[0]
    status[no_vitals] = VITAL_STATUS_ORDER[2]
    return pd.Categorical(status, categories=VITAL_STATUS_ORDER, ordered=True)
