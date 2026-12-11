"""Read-only loaders for the cleaned MA vision data (MA Vision Analyst output).

Every loader is wrapped in ``@st.cache_data`` so reruns are instant. Nothing under
``MA_VISION_DATA_DIR`` is ever written to.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import config as C

D = C.DATA_DIR
_STATE_FILES = {2026: "geo/rollup_state_2026_enr2026_11.csv", 2027: "geo/rollup_state_2027_enr2026_11_approx.csv"}
_COUNTY_FILES = {2026: "geo/rollup_county_2026_enr2026_11.csv", 2027: "geo/rollup_county_2027_enr2026_11_approx.csv"}
_NATIONAL_FILES = {2026: "geo/rollup_national_2026_enr2026_11.csv", 2027: "geo/rollup_national_2027_enr2026_11_approx.csv"}
_PLAN_ENR_FILES = {2026: "summary/plan_level_enrollment_2026_enr2026_11.csv", 2027: "summary/plan_level_enrollment_2027_enr2026_11_approx.csv"}
_PLAN_COUNTY_FILES = {2026: "geo/vision_plan_county_2026.parquet", 2027: "geo/vision_plan_county_2027.parquet"}
_ORG_SUMMARY_FILES = {2026: "summary/enrollment_weighted_2026_enr2026_11_by_parent_org.csv", 2027: "summary/enrollment_weighted_2027_enr2026_11_approx_by_parent_org.csv"}
_EW_FILES = {2026: "summary/enrollment_weighted_2026_enr2026_11.csv", 2027: "summary/enrollment_weighted_2027_enr2026_11_approx.csv"}
TREND_FILE = "summary/trend_by_year_2020_2027_enrollment_weighted.csv"

UNASSIGNED = "(Unassigned — new CY2027 contract)"


def _p(rel: str):
    p = D / rel
    if not p.exists():
        raise FileNotFoundError(f"Missing data file: {p} (set MA_VISION_DATA_DIR)")
    return p


def _bool(s: pd.Series) -> pd.Series:
    """CSV/parquet 'object' booleans with NaN -> strict bool (NaN -> False)."""
    return s.map({True: True, "True": True, "true": True, 1: True}).fillna(False).astype(bool)


# ---------------------------------------------------------------------------------------
# National trend + national summary
# ---------------------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_trend() -> pd.DataFrame:
    df = pd.read_csv(_p(TREND_FILE))
    df = df.rename(columns={"enrollment_headline": C.COL_ENR})
    df["is_approx"] = df["year"] >= 2027
    return df


@st.cache_data(show_spinner=False)
def load_enrollment_weighted(year: int) -> pd.DataFrame:
    """Analyst's enrollment-weighted summary (headline + sensitivity + by plan_type/SNP slices)."""
    return pd.read_csv(_p(_EW_FILES[year]))


@st.cache_data(show_spinner=False)
def load_national_rollup(year: int) -> pd.DataFrame:
    return pd.read_csv(_p(_NATIONAL_FILES[year]))


@st.cache_data(show_spinner=False)
def load_org_summary(year: int) -> pd.DataFrame:
    """Analyst's parent-org table (used as a cross-check for the plan-level computation)."""
    return pd.read_csv(_p(_ORG_SUMMARY_FILES[year]))


# ---------------------------------------------------------------------------------------
# Geography roll-ups
# ---------------------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_state_rollup(year: int) -> pd.DataFrame:
    df = pd.read_csv(_p(_STATE_FILES[year]))
    df["territory"] = _bool(df["territory"])
    return df


@st.cache_data(show_spinner=False)
def load_county_rollup(year: int) -> pd.DataFrame:
    df = pd.read_csv(_p(_COUNTY_FILES[year]), dtype={"county_code": str, "fips": str})
    return df


@st.cache_data(show_spinner=False)
def load_county_master() -> pd.DataFrame:
    return pd.read_csv(_p("geo/county_master_ssa_fips.csv"), dtype=str)


# ---------------------------------------------------------------------------------------
# Plan-level (carrier pathway)
# ---------------------------------------------------------------------------------------
_PLAN_COLS = [
    "contract_id", "plan_id", "segment_id", "plan_name", "org_marketing_name", "parent_org", "plan_type", "snp_type",
    "eghp", "b17_answered", "any_supp_vision", "exam_routine_covered", "exam_routine_num", "exam_routine_period",
    "exam_copay_routine_min", "exam_copay_routine_max", "exam_coins_routine_max_pct", "eyewear_supp_yn",
    "eyewear_covers_contacts", "eyewear_covers_eyeglasses", "eyewear_covers_lenses", "eyewear_covers_frames",
    "eyewear_covers_upgrades", "eyewear_allowance_basis", "eyewear_allowance_amt", "eyewear_allowance_period",
    "eyewear_allowance_annualized", "vision_in_combined_allowance", "combo_other_cats", "plan_category", "enr_weight",
]


@st.cache_data(show_spinner=False)
def load_plan_level(year: int) -> pd.DataFrame:
    """Headline universe (non-EGHP, B17 answered, enrollment weight > 0) with plan-level enrollment.

    Enrollment = Analyst's ``enr_weight`` (CY2026 actual Nov-2026 CPSC; CY2027 = crosswalk approximation).
    """
    df = pd.read_csv(_p(_PLAN_ENR_FILES[year]), usecols=_PLAN_COLS, dtype={"plan_id": str, "segment_id": str, "contract_id": str})
    for c in ["eghp", "b17_answered", "any_supp_vision", "exam_routine_covered", "eyewear_supp_yn", "vision_in_combined_allowance",
              "eyewear_covers_contacts", "eyewear_covers_eyeglasses", "eyewear_covers_lenses", "eyewear_covers_frames", "eyewear_covers_upgrades"]:
        df[c] = _bool(df[c])
    df = df[(~df["eghp"]) & df["b17_answered"] & (df["enr_weight"] > 0)].copy()
    df = df.rename(columns={"enr_weight": "enr"})
    df["parent_org"] = df["parent_org"].fillna(UNASSIGNED)
    df["snp_type"] = df["snp_type"].fillna("Non-SNP")
    # $0 routine exam copay = covers routine exam AND copay max 0/blank AND coinsurance max 0/blank (Analyst definition)
    cop = df["exam_copay_routine_max"].fillna(0) == 0
    coi = df["exam_coins_routine_max_pct"].fillna(0) == 0
    df["exam_zero_copay"] = df["exam_routine_covered"] & cop & coi
    df["year"] = year
    return df.reset_index(drop=True)


@st.cache_data(show_spinner=False)
def load_plan_county(year: int) -> pd.DataFrame:
    """Headline plan x county rows (with county enrollment). Used for county plan tables + service-area counts."""
    cols = [
        "contract_id", "plan_id", "segment_id", "county_code", "partial_county", "county", "state", "enr_county", "suppressed",
        "fips", "plan_name", "org_marketing_name", "parent_org", "plan_type", "snp_type", "eyewear_supp_yn", "exam_routine_covered",
        "exam_copay_routine_max", "exam_coins_routine_max_pct", "eyewear_allowance_amt", "eyewear_allowance_period",
        "eyewear_allowance_annualized", "vision_in_combined_allowance", "headline", "in_service_area",
    ]
    df = pd.read_parquet(_p(_PLAN_COUNTY_FILES[year]), columns=cols)
    df = df[df["headline"].astype(bool)].copy()
    for c in ["eyewear_supp_yn", "exam_routine_covered", "vision_in_combined_allowance"]:
        df[c] = _bool(df[c])
    df["snp_type"] = df["snp_type"].fillna("Non-SNP")
    df["parent_org"] = df["parent_org"].fillna(UNASSIGNED)
    df["enr_county"] = df["enr_county"].fillna(0)
    return df.reset_index(drop=True)


@st.cache_data(show_spinner=False)
def load_service_area(year: int) -> pd.DataFrame:
    """Per plan-segment: number of counties / states served and a compact state list."""
    pc = load_plan_county(year)
    g = pc.groupby(["contract_id", "plan_id", "segment_id"], sort=False)
    out = g.agg(n_counties=("county_code", "nunique"), n_states=("state", "nunique"),
                states=("state", lambda s: ", ".join(sorted(s.dropna().unique())))).reset_index()
    out["states"] = out["states"].where(out["n_states"] <= 8, out["n_states"].astype(str) + " states")
    return out


@st.cache_data(show_spinner=False)
def plan_type_options() -> list[str]:
    return sorted(set(load_plan_level(2026)["plan_type"]) | set(load_plan_level(2027)["plan_type"]))


SNP_OPTIONS = ["Non-SNP", "C-SNP", "D-SNP", "I-SNP"]
