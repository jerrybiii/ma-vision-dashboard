"""Central configuration: data location, labels, metrics and the gating (monetization) structure."""
from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------------------
# Data location (strictly read-only consumer of the MA Vision Analyst output)
# --------------------------------------------------------------------------------------
APP_ROOT = Path(__file__).resolve().parent
BUNDLED_DATA_DIR = APP_ROOT / "data"          # self-contained copy shipped with the repo (Streamlit Cloud)
ANALYST_DATA_DIR = Path("/workspace/ma-vision")  # MA Vision Analyst pipeline output (local fallback)


def _resolve_data_dir() -> Path:
    """1) ``MA_VISION_DATA_DIR`` env var, 2) bundled ``./data`` next to app.py, 3) ``/workspace/ma-vision``."""
    env = os.environ.get("MA_VISION_DATA_DIR", "").strip()
    if env:
        return Path(env).expanduser()
    if (BUNDLED_DATA_DIR / "summary").is_dir() or (BUNDLED_DATA_DIR / "geo").is_dir():
        return BUNDLED_DATA_DIR
    return ANALYST_DATA_DIR


DATA_DIR = _resolve_data_dir()

# --------------------------------------------------------------------------------------
# Labels
# --------------------------------------------------------------------------------------
APP_TITLE = "Medicare Advantage Vision Benefits Explorer"
BADGE_2027 = "2027 (approx. — Nov 2026 weights via CMS crosswalk)"
LABEL_2026 = "2026 (Actual)"
LABEL_2027 = "2027 (Approx.)"
LABEL_CHANGE = "2026 → 2027 Change"
YEAR_MODES = [LABEL_2026, LABEL_2027, LABEL_CHANGE]

COLOR_2026 = "#0E7C86"   # teal
COLOR_2027 = "#E08A00"   # amber (approximation)
COLOR_MUTED = "#8FA3AD"
COLOR_NEG = "#C0392B"
COLOR_POS = "#1E8E5A"

# --------------------------------------------------------------------------------------
# Filters shared across views (sidebar)
# --------------------------------------------------------------------------------------
COVERAGE_ANY = "Any supplemental vision"
COVERAGE_EYE = "Supplemental eyewear"
COVERAGE_TYPES = [COVERAGE_ANY, COVERAGE_EYE]

M_COVERAGE = "Coverage %"
M_MEAN = "Mean annualized allowance"
M_MEDIAN = "Median annualized allowance"
M_ZERO = "$0 exam copay share"
M_ENROLL = "Total enrollment"
METRICS = [M_COVERAGE, M_MEAN, M_MEDIAN, M_ZERO, M_ENROLL]

# canonical column names used everywhere (identical to the Analyst's rollup columns)
COL_ANY = "pct_any_supp_vision"
COL_EYE = "pct_supp_eyewear"
COL_ZERO = "pct_zero_copay_routine_exam_of_exam_covered"
COL_MEAN = "allowance_annualized_mean"
COL_MEDIAN = "allowance_annualized_median"
COL_ENR = "enrollment"

KIND = {COL_ANY: "pct", COL_EYE: "pct", COL_ZERO: "pct", COL_MEAN: "money", COL_MEDIAN: "money0", COL_ENR: "int"}


def metric_column(metric: str, coverage: str) -> str:
    """Map (sidebar metric, coverage type) -> canonical data column."""
    if metric == M_COVERAGE:
        return COL_ANY if coverage == COVERAGE_ANY else COL_EYE
    return {M_MEAN: COL_MEAN, M_MEDIAN: COL_MEDIAN, M_ZERO: COL_ZERO, M_ENROLL: COL_ENR}[metric]


def metric_label(metric: str, coverage: str) -> str:
    if metric == M_COVERAGE:
        return "Any supplemental vision coverage %" if coverage == COVERAGE_ANY else "Supplemental eyewear coverage %"
    return {
        M_MEAN: "Mean annualized eyewear allowance ($/yr)",
        M_MEDIAN: "Median annualized eyewear allowance ($/yr)",
        M_ZERO: "$0 routine-exam copay share (of exam-covered enrollment)",
        M_ENROLL: "Total enrollment (headline universe)",
    }[metric]


# --------------------------------------------------------------------------------------
# Monetization / gating structure
# --------------------------------------------------------------------------------------
VIEW_FULL = "Full Access"
VIEW_PUBLIC = "Public Preview — Gated Granular Views"
VIEW_MODES = [VIEW_FULL, VIEW_PUBLIC]
def _setting(name: str, default: str = "") -> str:
    """Read a setting from the environment first, then Streamlit secrets (if a secrets file exists), else default."""
    val = os.environ.get(name)
    if val is not None and val.strip() != "":
        return val.strip()
    try:
        import streamlit as st  # local import keeps config importable without Streamlit

        if name in st.secrets:
            sval = str(st.secrets[name]).strip()
            if sval:
                return sval
    except Exception:  # no secrets.toml locally, secrets unavailable, etc.
        pass
    return default


# Public-deploy default: Public Preview, so granular county/contract/plan tables start gated out of the box.
# Override with env var or Streamlit secret MA_VISION_DEFAULT_VIEW_MODE = "Full Access" (or "public"/"full").
_VIEW_ALIASES = {"public": VIEW_PUBLIC, "preview": VIEW_PUBLIC, "full": VIEW_FULL}
DEFAULT_VIEW_MODE = _setting("MA_VISION_DEFAULT_VIEW_MODE", VIEW_PUBLIC)
DEFAULT_VIEW_MODE = _VIEW_ALIASES.get(DEFAULT_VIEW_MODE.lower(), DEFAULT_VIEW_MODE)
if DEFAULT_VIEW_MODE not in VIEW_MODES:
    DEFAULT_VIEW_MODE = VIEW_PUBLIC
UPGRADE_URL = _setting("MA_VISION_UPGRADE_URL", "")  # placeholder CTA target (set when a paywall exists)

FREE, GATED = "free", "gated"

# feature key -> (tier, human label, preview rows shown in Public mode)
FEATURES: dict[str, dict] = {
    # ---- free, high-level ----
    "national_trends":    {"tier": FREE,  "label": "National trends 2020–2027"},
    "state_summary":      {"tier": FREE,  "label": "State map & state summary table"},
    "state_kpis":         {"tier": FREE,  "label": "State KPI cards (2026 vs 2027 approx.)"},
    "org_summary":        {"tier": FREE,  "label": "Parent-organization leaderboard & comparison"},
    "org_kpis":           {"tier": FREE,  "label": "Parent-organization KPI cards"},
    # ---- gated, granular ----
    "county_table":       {"tier": GATED, "label": "County-level rollup table",           "preview_rows": 5},
    "county_charts":      {"tier": GATED, "label": "Top / bottom county chart",           "preview_rows": 3},
    "county_kpis":        {"tier": GATED, "label": "County KPI cards"},
    "county_plans":       {"tier": GATED, "label": "County plan-level table",             "preview_rows": 5},
    "contract_table":     {"tier": GATED, "label": "Contract-level rollup table",         "preview_rows": 3},
    "plan_table":         {"tier": GATED, "label": "Plan-level benefit detail table",     "preview_rows": 5},
    "downloads":          {"tier": GATED, "label": "CSV downloads of any table"},
}


def is_gated(feature: str, view_mode: str) -> bool:
    return view_mode == VIEW_PUBLIC and FEATURES[feature]["tier"] == GATED


def preview_rows(feature: str) -> int:
    return int(FEATURES[feature].get("preview_rows", 3))
