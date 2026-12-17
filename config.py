"""Central configuration: data location, labels, metrics and the gating (monetization) structure."""
from __future__ import annotations

import json
import os
import re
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
# Month-aware labels (BADGE_* are filled in after the enrollment month is resolved, see bottom of file).
BADGE_2027 = ""
BADGE_2026 = ""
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


# --------------------------------------------------------------------------------------
# Enrollment month + data-file resolution
#
# The Analyst suffixes enrollment-weighted outputs with the CPSC month, e.g.
#   summary/enrollment_weighted_2026_enr2026_11.csv          (2026 actual)
#   summary/enrollment_weighted_2027_enr2026_11_approx.csv   (2027 approx. via crosswalk)
# Nothing below hardcodes "11": the month is resolved at import time.
# --------------------------------------------------------------------------------------
MANIFEST_NAME = "DATA_MANIFEST.json"
_MONTH_RE = re.compile(r"enr(\d{4}_\d{2})")

# logical key -> (subdir, stem template).  ``{m}`` = enrollment month YYYY_MM.
# For 2027 the resolver prefers the ``_approx`` variant but also accepts a non-approx name.
_TEMPLATES: dict[str, tuple[str, str]] = {
    "ew_2026":            ("summary", "enrollment_weighted_2026_enr{m}.csv"),
    "ew_2027":            ("summary", "enrollment_weighted_2027_enr{m}{a}.csv"),
    "org_2026":           ("summary", "enrollment_weighted_2026_enr{m}_by_parent_org.csv"),
    "org_2027":           ("summary", "enrollment_weighted_2027_enr{m}{a}_by_parent_org.csv"),
    "plan_2026":          ("summary", "plan_level_enrollment_2026_enr{m}.csv"),
    "plan_2027":          ("summary", "plan_level_enrollment_2027_enr{m}{a}.csv"),
    "national_2026":      ("geo", "rollup_national_2026_enr{m}.csv"),
    "national_2027":      ("geo", "rollup_national_2027_enr{m}{a}.csv"),
    "state_2026":         ("geo", "rollup_state_2026_enr{m}.csv"),
    "state_2027":         ("geo", "rollup_state_2027_enr{m}{a}.csv"),
    "county_2026":        ("geo", "rollup_county_2026_enr{m}.csv"),
    "county_2027":        ("geo", "rollup_county_2027_enr{m}{a}.csv"),
}
# files that may or may not carry a month suffix (the Dec 2026 refresh added suffixes)
STATIC_FILES: dict[str, str] = {
    "county_master": "geo/county_master_ssa_fips.csv",
}
LEGACY_UNSUFFIXED_MONTH = "2026_11"   # unsuffixed trend / plan-county parquet belong to the Nov 2026 build


def normalize_month(value: str) -> str:
    """Accept '2026_12', '2026-12', 'enr2026_12', '202612' -> '2026_12'. Returns '' if not parseable."""
    v = (value or "").strip().lower().replace("enr", "").replace("-", "_").replace("/", "_")
    m = re.fullmatch(r"(\d{4})_?(\d{2})", v)
    if not m or not (1 <= int(m.group(2)) <= 12):
        return ""
    return f"{m.group(1)}_{m.group(2)}"


def available_months(data_dir: Path | None = None) -> list[str]:
    """All enrYYYY_MM suffixes present in the data dir, oldest -> newest."""
    d = Path(data_dir or DATA_DIR)
    months: set[str] = set()
    for sub in ("summary", "geo"):
        if (d / sub).is_dir():
            for p in (d / sub).iterdir():
                for mm in _MONTH_RE.findall(p.name):
                    months.add(mm)
    return sorted(months)


def _candidates(key: str, month: str) -> list[str]:
    sub, tmpl = _TEMPLATES[key]
    if "{a}" in tmpl:
        return [f"{sub}/{tmpl.format(m=month, a='_approx')}", f"{sub}/{tmpl.format(m=month, a='')}"]
    return [f"{sub}/{tmpl.format(m=month)}"]


def trend_candidates(month: str) -> list[str]:
    base = "summary/trend_by_year_2020_2027_enrollment_weighted"
    c = [f"{base}_enr{month}_approx.csv", f"{base}_enr{month}.csv"]
    if month == LEGACY_UNSUFFIXED_MONTH:
        c.append(f"{base}.csv")
    return c


def find_trend(month: str, data_dir: Path | None = None) -> str | None:
    d = Path(data_dir or DATA_DIR)
    return next((c for c in trend_candidates(month) if (d / c).is_file()), None)


def _trend_month_for_year(trend_rel: str | None, year: int, data_dir: Path) -> str:
    """Enrollment month the trend file records for a plan year (e.g. 2026 -> '2026_11')."""
    if not trend_rel:
        return ""
    try:
        import csv
        with open(Path(data_dir) / trend_rel, newline="") as fh:
            for r in csv.DictReader(fh):
                if int(r["year"]) == year:
                    return normalize_month(r.get("enrollment_month", ""))
    except Exception:
        pass
    return ""


def _plan_county_candidates(year: int, month: str) -> list[str]:
    c = [f"geo/vision_plan_county_{year}_enr{month}.parquet", f"geo/vision_plan_county_{year}_enr{month}_approx.parquet",
         ]
    if month == LEGACY_UNSUFFIXED_MONTH:
        c.append(f"geo/vision_plan_county_{year}.parquet")
    return list(dict.fromkeys(c))


def resolve_files(month: str, data_dir: Path | None = None) -> tuple[dict[str, str], list[str]]:
    """Return ({logical key: relative path}, [missing files]) for a refresh vintage (enrollment month suffix).

    The vintage is the suffix of the refresh (e.g. 2026_12). Within a vintage the Analyst may weight the
    2026 plan year with a different CPSC month than 2027: the Dec 2026 refresh keeps 2026 on Nov 2026
    weights (trend row 2026 = 2026-11) and weights 2027 (approx.) with Dec 2026. So each plan year's files
    are resolved with the enrollment month the vintage's trend file records for that year.
    """
    d = Path(data_dir or DATA_DIR)
    files: dict[str, str] = {}
    missing: list[str] = []
    trend = find_trend(month, d)
    if trend:
        files["trend"] = trend
    else:
        missing.append(trend_candidates(month)[0])
    year_month = {y: (_trend_month_for_year(trend, y, d) or month) for y in (2026, 2027)}
    for key in _TEMPLATES:
        ym = year_month[2027 if key.endswith("_2027") else 2026]
        hit = next((c for c in _candidates(key, ym) if (d / c).is_file()), None)
        if hit is None:
            missing.append(_candidates(key, ym)[0])
        else:
            files[key] = hit
    for year in (2026, 2027):
        cands = _plan_county_candidates(year, year_month[year])
        hit = next((c for c in cands if (d / c).is_file()), None)
        if hit is None:
            missing.append(cands[0])
        else:
            files[f"plan_county_{year}"] = hit
    for key, rel in STATIC_FILES.items():
        if (d / rel).is_file():
            files[key] = rel
        else:
            missing.append(rel)
    files["_year_month_2026"] = year_month[2026]  # metadata, stripped by callers that iterate files
    files["_year_month_2027"] = year_month[2027]
    return files, missing


def split_meta(files: dict[str, str]) -> tuple[dict[str, str], dict[int, str]]:
    ym = {2026: files.get("_year_month_2026", ""), 2027: files.get("_year_month_2027", "")}
    return {k: v for k, v in files.items() if not k.startswith("_")}, ym


def month_is_complete(month: str, data_dir: Path | None = None) -> bool:
    return not resolve_files(month, data_dir)[1]


def load_manifest(data_dir: Path | None = None) -> dict:
    p = Path(data_dir or DATA_DIR) / MANIFEST_NAME
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def _resolve_month() -> tuple[str, str]:
    """(month, how).  1) MA_VISION_ENROLLMENT_MONTH (env / st.secrets),
    2) newest *complete* month in the data dir, 3) manifest month, 4) newest month present."""
    override = _setting("MA_VISION_ENROLLMENT_MONTH", "")
    if override:
        nm = normalize_month(override)
        if nm:
            return nm, "override (MA_VISION_ENROLLMENT_MONTH)"
    months = available_months()
    complete = [m for m in months if month_is_complete(m)]
    if complete:
        return complete[-1], "newest complete month in data dir"
    man = normalize_month(str(load_manifest().get("enrollment_month", "")))
    if man:
        return man, "manifest"
    if months:
        return months[-1], "newest month in data dir (incomplete)"
    return "2026_11", "fallback"


# --------------------------------------------------------------------------------------
# Resolved enrollment month, files and "Data as of" metadata
# --------------------------------------------------------------------------------------
_MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def month_label(month: str, short: bool = False) -> str:
    """'2026_12' -> 'Dec 2026' (or 'December 2026')."""
    nm = normalize_month(month)
    if not nm:
        return month or "unknown"
    y, m = nm.split("_")
    name = _MONTH_NAMES[int(m) - 1]
    if not short:
        name = {"Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April", "Jun": "June", "Jul": "July",
                "Aug": "August", "Sep": "September", "Oct": "October", "Nov": "November", "Dec": "December"}.get(name, name)
    return f"{name} {y}"


ENROLLMENT_MONTH, ENROLLMENT_MONTH_SOURCE = _resolve_month()
DATA_FILES, MISSING_DATA_FILES = resolve_files(ENROLLMENT_MONTH)
DATA_FILES, YEAR_ENROLLMENT_MONTH = split_meta(DATA_FILES)
MANIFEST = load_manifest()
# Ignore a stale manifest that describes a different month than the one resolved.
if MANIFEST and normalize_month(str(MANIFEST.get("enrollment_month", ""))) != ENROLLMENT_MONTH:
    MANIFEST = {}


def data_file(key: str) -> str:
    """Relative path of a logical data file for the resolved enrollment month."""
    if key in DATA_FILES:
        return DATA_FILES[key]
    if key in _TEMPLATES:
        return _candidates(key, ENROLLMENT_MONTH)[0]
    return STATIC_FILES.get(key, key)


def _trend_rows() -> dict[int, dict]:
    try:
        import csv
        with open(DATA_DIR / data_file("trend"), newline="") as fh:
            return {int(r["year"]): r for r in csv.DictReader(fh)}
    except Exception:
        return {}


def _fmt_date(ts: str) -> str:
    try:
        from datetime import datetime
        return datetime.fromisoformat(ts).strftime("%b %-d, %Y")
    except Exception:
        return ts


def data_as_of() -> dict:
    """Everything the UI shows in the 'Data as of' block, derived from DATA_MANIFEST.json and the data itself."""
    from datetime import datetime

    trend = _trend_rows()
    man_years = {int(y["year"]): y for y in MANIFEST.get("plan_years", []) if "year" in y} if MANIFEST else {}
    years = []
    for y in sorted(set(trend) | set(man_years)):
        t, my = trend.get(y, {}), man_years.get(y, {})
        em = str(t.get("enrollment_month") or my.get("enrollment_month") or "")
        basis = str(t.get("enrollment_basis") or my.get("enrollment_basis") or "")
        years.append({
            "year": y,
            "pbp_release": my.get("pbp_release") or PBP_RELEASE_DEFAULTS.get(y, f"CMS PBP Benefits {y}"),
            "enrollment_month": em,
            "enrollment_label": f"CPSC enrollment, {month_label(em.replace('-', '_'))}" if normalize_month(em) else em,
            "approx": ("approx" in basis.lower()) or y >= 2027,
            "basis": basis,
        })
    basis27 = str(trend.get(2027, {}).get("enrollment_basis", ""))
    approx27 = ("approx" in basis27.lower()) if basis27 else bool(MANIFEST.get("weights_2027_approximated", True))
    snap = MANIFEST.get("snapshot_date") or MANIFEST.get("synced_at") or ""
    if not snap:
        try:
            newest = max((DATA_DIR / rel).stat().st_mtime for rel in DATA_FILES.values())
            snap = datetime.fromtimestamp(newest).astimezone().isoformat(timespec="seconds")
        except Exception:
            snap = ""
    ym26 = YEAR_ENROLLMENT_MONTH.get(2026) or ENROLLMENT_MONTH
    ym27 = YEAR_ENROLLMENT_MONTH.get(2027) or ENROLLMENT_MONTH
    return {
        "enrollment_month": ENROLLMENT_MONTH,
        "year_months": {2026: ym26, 2027: ym27},
        "short_2026": month_label(ym26, short=True),
        "short_2027": month_label(ym27, short=True),
        "long_2026": month_label(ym26),
        "long_2027": month_label(ym27),
        "label_2026": f"CPSC enrollment, {month_label(ym26, short=True)}",
        "label_2027": f"CPSC enrollment, {month_label(ym27, short=True)}",
        "enrollment_label": f"CPSC enrollment, {month_label(ENROLLMENT_MONTH, short=True)}",
        "enrollment_short": month_label(ENROLLMENT_MONTH, short=True),
        "weights_2027_approximated": approx27,
        "snapshot_date": _fmt_date(snap) if snap else "unknown",
        "snapshot_iso": snap,
        "manifest_present": bool(MANIFEST),
        "plan_years": years,
    }


# Known CMS PBP release notes (Analyst README: 2027 files dated 2026-10-01). The manifest can override per year.
PBP_RELEASE_DEFAULTS: dict[int, str] = {
    2020: "CMS PBP Benefits 2020 (Q4 update)",
    2021: "CMS PBP Benefits 2021 (updated Aug 2021)",
    2022: "CMS PBP Benefits 2022 (updated Jul 2022)",
    2023: "CMS PBP Benefits 2023 (Q4 update)",
    2024: "CMS PBP Benefits 2024 (Q4 update)",
    2025: "CMS PBP Benefits 2025 (initial release)",
    2026: "CMS PBP Benefits 2026 (initial release)",
    2027: "CMS PBP Benefits 2027 (Oct 2026 release)",
}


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


# --------------------------------------------------------------------------------------
# Month-aware badges (depend on the resolved enrollment month above)
# --------------------------------------------------------------------------------------
_DAO = data_as_of()
ENROLLMENT_SHORT = _DAO["enrollment_short"]          # vintage, e.g. "Dec 2026"
ENROLLMENT_LONG = month_label(ENROLLMENT_MONTH)
SHORT_2026, SHORT_2027 = _DAO["short_2026"], _DAO["short_2027"]   # month actually weighting each plan year
LONG_2026, LONG_2027 = _DAO["long_2026"], _DAO["long_2027"]
ENROLLMENT_SHORT = SHORT_2027  # captions about 2027 weights use the 2027 weighting month
APPROX_2027 = _DAO["weights_2027_approximated"]
BADGE_2026 = f"2026 (actual — {SHORT_2026} CPSC)"
BADGE_2027 = (f"2027 (approx. — {SHORT_2027} weights via CMS crosswalk)" if APPROX_2027
              else f"2027 ({SHORT_2027} weights)")
