"""Pure-pandas analytics: enrollment-weighted aggregation, year comparison and formatting helpers."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

import config as C

METRIC_COLS = [C.COL_ENR, C.COL_ANY, C.COL_EYE, C.COL_ZERO, C.COL_MEAN, C.COL_MEDIAN]


# ---------------------------------------------------------------------------------------
# Weighted aggregation of plan-level data (carrier pathway)
# ---------------------------------------------------------------------------------------
def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    """First value where cumulative weight reaches 50% (Analyst's definition)."""
    m = ~np.isnan(values) & (weights > 0)
    if not m.any():
        return float("nan")
    v, w = values[m], weights[m]
    o = np.argsort(v, kind="stable")
    cw = np.cumsum(w[o])
    return float(v[o][np.searchsorted(cw, 0.5 * cw[-1], side="left")])


def aggregate_plans(df: pd.DataFrame, by: list[str] | None = None) -> pd.DataFrame:
    """Enrollment-weighted vision metrics, using the Analyst's definitions (same columns as the geo rollups)."""
    d = df.copy()
    w = d["enr"].astype(float)
    a = d["eyewear_allowance_annualized"]
    has_a = a.notna()
    d["_w"] = w
    d["_any"] = w * d["any_supp_vision"]
    d["_eye"] = w * d["eyewear_supp_yn"]
    d["_exam"] = w * d["exam_routine_covered"]
    d["_zero"] = w * d["exam_zero_copay"]
    d["_wa"] = np.where(has_a, w, 0.0)
    d["_wav"] = np.where(has_a, w * a.fillna(0), 0.0)
    d["_one"] = 1
    key = by if by else ["_all"]
    if not by:
        d["_all"] = 1
    g = d.groupby(key, sort=False)
    s = g[["_w", "_any", "_eye", "_exam", "_zero", "_wa", "_wav", "_one"]].sum()
    out = pd.DataFrame(index=s.index)
    out["n_plans"] = s["_one"].astype(int)
    out[C.COL_ENR] = s["_w"]
    out[C.COL_ANY] = 100 * s["_any"] / s["_w"]
    out[C.COL_EYE] = 100 * s["_eye"] / s["_w"]
    out[C.COL_ZERO] = 100 * s["_zero"] / s["_exam"].replace(0, np.nan)
    out[C.COL_MEAN] = s["_wav"] / s["_wa"].replace(0, np.nan)
    med = g.apply(lambda x: weighted_median(x["eyewear_allowance_annualized"].to_numpy(float), x["enr"].to_numpy(float)),
                  include_groups=False)
    out[C.COL_MEDIAN] = med
    out = out.reset_index()
    if not by:
        out = out.drop(columns="_all")
    return out


# ---------------------------------------------------------------------------------------
# Year comparison
# ---------------------------------------------------------------------------------------
def compare_years(a: pd.DataFrame, b: pd.DataFrame, keys: list[str], cols: list[str] | None = None, extra: list[str] | None = None) -> pd.DataFrame:
    """Outer-merge 2026 (a) and 2027 (b) metric tables -> ``<col>_2026``, ``<col>_2027``, ``<col>_chg``."""
    cols = cols or METRIC_COLS
    extra = extra or []
    keep_a = keys + extra + [c for c in cols if c in a.columns]
    keep_b = keys + [c for c in cols if c in b.columns]
    m = a[keep_a].merge(b[keep_b], on=keys, how="outer", suffixes=("_2026", "_2027"))
    for c in cols:
        if f"{c}_2026" in m and f"{c}_2027" in m:
            m[f"{c}_chg"] = m[f"{c}_2027"] - m[f"{c}_2026"]
    return m


def pick(df: pd.DataFrame, col: str, mode: str) -> pd.Series:
    """Series for the chosen year-mode: actual 2026, approx 2027, or the 2026→2027 change."""
    suffix = {C.LABEL_2026: "_2026", C.LABEL_2027: "_2027", C.LABEL_CHANGE: "_chg"}[mode]
    return df[f"{col}{suffix}"]


# ---------------------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------------------
def _nan(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (v is pd.NA)


def fmt(v, kind: str, signed: bool = False) -> str:
    if _nan(v) or pd.isna(v):
        return "—"
    sign = "+" if signed and v > 0 else ("−" if v < 0 else "")
    av = abs(v) if signed else v
    if kind == "pct":
        return f"{sign}{av:.1f}%" if not signed else f"{sign}{av:.1f} pp"
    if kind == "money":
        return f"{sign}${av:,.2f}"
    if kind == "money0":
        return f"{sign}${av:,.0f}"
    if kind == "int":
        return f"{sign}{av:,.0f}"
    return str(v)


def fmt_delta(v0, v1, kind: str) -> tuple[str, str]:
    """(text, direction) for the change v0 -> v1. Enrollment uses relative %, others absolute."""
    if _nan(v0) or _nan(v1) or pd.isna(v0) or pd.isna(v1):
        return "—", "flat"
    d = v1 - v0
    if kind == "int":
        txt = f"{d / v0 * 100:+.1f}%" if v0 else "—"
    elif kind == "pct":
        txt = f"{d:+.1f} pp"
    elif kind == "money":
        txt = f"{'+' if d >= 0 else '−'}${abs(d):,.2f}"
    else:
        txt = f"{'+' if d >= 0 else '−'}${abs(d):,.0f}"
    direction = "flat" if abs(d) < 1e-9 else ("up" if d > 0 else "down")
    if kind == "int":
        direction = "flat"  # enrollment change is not "good/bad" (and 2027 is approximate)
    return txt, direction


def exam_cost_label(covered, copay_max, coins_pct) -> str:
    if not covered:
        return "Not covered"
    cop = 0 if pd.isna(copay_max) else copay_max
    coi = 0 if pd.isna(coins_pct) else coins_pct
    if cop == 0 and coi == 0:
        return "$0"
    parts = []
    if cop:
        parts.append(f"${cop:,.0f}")
    if coi:
        parts.append(f"{coi:.0f}% coins")
    return " + ".join(parts)
