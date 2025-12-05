"""Player rating computation functions."""

from __future__ import annotations

from typing import Optional

import math
import numpy as np
import pandas as pd


def _zero_series(df: pd.DataFrame) -> pd.Series:
    """Convenience: return a zero-valued series with the same index as df."""
    return pd.Series(0.0, index=df.index)


def _per60(df: pd.DataFrame, col: str, toi_col: str = "TOI") -> pd.Series:
    """
    Convert a counting stat to per-60 using TOI in minutes.
    If TOI is zero or missing, returns NaN for that row.
    """
    if col not in df.columns or toi_col not in df.columns:
        return _zero_series(df)

    toi = pd.to_numeric(df[toi_col], errors="coerce")
    vals = pd.to_numeric(df[col], errors="coerce")

    with np.errstate(divide="ignore", invalid="ignore"):
        per60 = vals * 60.0 / toi
    per60[~np.isfinite(per60)] = np.nan
    return per60


def _zscore_series(series: pd.Series) -> pd.Series:
    """
    Turn a series into standardized scores in roughly [-1, 1] using tanh(z/2).
    If variance is zero or NaN, returns zeros.
    """
    s = pd.to_numeric(series, errors="coerce")
    mean = s.mean(skipna=True)
    std = s.std(skipna=True)

    if not np.isfinite(std) or std == 0:
        return pd.Series(0.0, index=s.index)

    z = (s - mean) / std
    # squash extremes so one crazy outlier doesn't dominate
    return pd.Series(np.tanh(z / 2.0), index=s.index)


def _get_col(df: pd.DataFrame, *names: str) -> pd.Series:
    """
    Try multiple possible column names and return the first that exists,
    coerced to numeric where possible. If none exist, return zeros.
    """
    for n in names:
        if n in df.columns:
            return pd.to_numeric(df[n], errors="coerce").fillna(0.0)
    return _zero_series(df)


def add_game_ratings(skater_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute a FotMob-style 0–10 rating for each skater in a single game.

    Assumptions:
    - skater_df contains one game's worth of skater rows (one row per player).
    - Columns from NST like: TOI, xGF, xGA, SCF, SCA, GF, GA, etc.
    - Optionally, individual stats like Goals, Assists, Shots, PIM, Penalties Drawn.

    Returns:
    - A copy of skater_df with an added 'rating' column on [1.0, 10.0].
    """

    df = skater_df.copy()

    # --- Core play-driving metrics (all situations) -------------------------
    xgf60 = _per60(df, "xGF")
    xga60 = _per60(df, "xGA")
    scf60 = _per60(df, "SCF")
    sca60 = _per60(df, "SCA")
    gf60 = _per60(df, "GF")
    ga60 = _per60(df, "GA")

    s_xgf60 = _zscore_series(xgf60)
    s_xga60 = _zscore_series(xga60)
    s_scf60 = _zscore_series(scf60)
    s_sca60 = _zscore_series(sca60)
    s_gf60 = _zscore_series(gf60)
    s_ga60 = _zscore_series(ga60)

    # Offensive & defensive impact at (all-strengths, approximating EV for now)
    EV_off = (
        0.6 * s_xgf60 +
        0.3 * s_scf60 +
        0.1 * s_gf60
    )

    EV_def = (
        0.7 * (-s_xga60) +
        0.3 * (-s_sca60)
    )

    EV_raw = 0.6 * EV_off + 0.4 * EV_def  # roughly [-1, 1]
    d_EV = 1.5 * EV_raw                    # rating delta: about -1.5 to +1.5

    # --- Finishing & boxscore contribution ---------------------------------
    # Try multiple naming schemes for goals/assists/shots
    goals = _get_col(df, "G", "Goals")
    a1 = _get_col(df, "A1", "First Assists")
    a2 = _get_col(df, "A2", "Second Assists")
    # Fallback: total assists if no split available
    if (a1 == 0).all() and (a2 == 0).all():
        total_assists = _get_col(df, "A", "Assists", "Total Assists")
        a1 = total_assists
        a2 = _zero_series(df)

    shots = _get_col(df, "Shots", "S", "iCF")

    s_shots = _zscore_series(shots)

    d_FINISH = (
        0.6 * goals +
        0.35 * a1 +
        0.2 * a2 +
        0.3 * s_shots
    )

    # Cap finishing impact so hat tricks / big nights boost but don't dominate
    d_FINISH = d_FINISH.clip(lower=-1.0, upper=1.5)

    # --- Discipline ---------------------------------------------------------
    pim = _get_col(df, "PIM")
    minor = _get_col(df, "Minor", "Minor Penalties")
    major = _get_col(df, "Major", "Major Penalties")
    drawn = _get_col(df, "Penalties Drawn", "Penalties_Drawn")

    # If we don't have minors / majors, approximate from total penalties
    if (minor == 0).all() and (major == 0).all():
        total_pen = _get_col(df, "Total Penalties", "Penalties")
        minor = total_pen

    d_DISCIPLINE = (
        0.15 * drawn -
        0.2 * minor -
        0.5 * major
    )
    d_DISCIPLINE = d_DISCIPLINE.clip(lower=-1.0, upper=0.5)

    # --- Usage / context bonus ---------------------------------------------
    toi_all = _get_col(df, "TOI")
    s_toi = _zscore_series(toi_all)

    impact_sum = EV_raw  # base: play-driving; expand later with PP/PK if needed

    # Only give usage bonus if impact is positive
    usage_bonus = np.where(
        impact_sum > 0,
        np.maximum(0.0, s_toi) * 0.3,
        0.0,
    )
    d_USAGE = pd.Series(usage_bonus, index=df.index)

    # --- Combine into final rating -----------------------------------------
    rating = (
        6.0 +          # baseline
        d_EV +
        d_FINISH +
        d_DISCIPLINE +
        d_USAGE
    )

    rating = rating.clip(lower=1.0, upper=10.0)
    df["rating"] = rating.round(2)

    return df
