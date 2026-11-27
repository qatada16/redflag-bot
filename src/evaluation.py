"""The fixed, balanced evaluation sample shared by every Phase 2 experiment."""

from __future__ import annotations

import pandas as pd

SEED = 42
PER_LEVEL = 100
CRITICAL_LEVELS = (1, 2)


def other_only(df: pd.DataFrame) -> pd.Series:
    return (df["cc_other"] == 1) & (df["n_complaints"] == 1)


def eligible(df: pd.DataFrame) -> pd.DataFrame:
    return df[~other_only(df)]


def draw(df: pd.DataFrame, per_level: int = PER_LEVEL, seed: int = SEED) -> pd.DataFrame:
    pool = eligible(df)
    shortfall = pool["esi"].value_counts().lt(per_level)
    if shortfall.any():
        raise ValueError(f"Not enough visits for ESI levels {shortfall[shortfall].index.tolist()}")
    sample = pool.groupby("esi", group_keys=False).sample(n=per_level, random_state=seed)
    return sample.sort_values(["esi", "row_id"])


def is_critical(esi: pd.Series) -> pd.Series:
    return esi.isin(CRITICAL_LEVELS)
