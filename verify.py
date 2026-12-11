"""Verification: loads every view's data functions and checks key numbers vs the verified briefing figures.
Run:  venv/bin/python verify.py
"""
import logging
import sys
import time
import traceback

logging.disable(logging.CRITICAL)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import analytics as A  # noqa: E402
import config as C  # noqa: E402
import data_loader as L  # noqa: E402
from views import carrier, geographic, national  # noqa: E402

results, errors = [], []


def check(name, got, expect, tol=0.005):
    ok = abs(got - expect) <= tol
    results.append((name, got, expect, ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: got {got:.4f} expected {expect}")
    return ok


def truth(name, cond, detail=""):
    results.append((name, detail, True, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")


def guard(name, fn):
    try:
        return fn()
    except Exception:
        errors.append(name)
        print(f"[EXC ] {name}\n{traceback.format_exc()}")


print("DATA_DIR =", C.DATA_DIR)
t0 = time.time()
# ------------------------------------------------------------------ national
tr = L.load_trend().set_index("year")
check("2026 national eyewear % (trend file)", tr.loc[2026, C.COL_EYE], 94.71)
check("2026 national mean annualized $ (trend file)", tr.loc[2026, C.COL_MEAN], 229.89)
check("2027 approx eyewear % (trend file)", tr.loc[2027, C.COL_EYE], 91.24)
check("2027 approx mean annualized $ (trend file)", tr.loc[2027, C.COL_MEAN], 195.78)
truth("trend covers 2020..2027", list(tr.index) == list(range(2020, 2028)), str(list(tr.index)))
# independent recomputation from plan-level data (dashboard's own aggregation)
for y, eye, mean in [(2026, 94.71, 229.89), (2027, 91.24, 195.78)]:
    agg = A.aggregate_plans(L.load_plan_level(y)).iloc[0]
    check(f"{y} eyewear % recomputed from plan-level", agg[C.COL_EYE], eye)
    check(f"{y} mean allowance recomputed from plan-level", agg[C.COL_MEAN], mean)
    check(f"{y} any-vision % recomputed vs trend", agg[C.COL_ANY], tr.loc[y, C.COL_ANY])
    check(f"{y} $0 exam % recomputed vs trend", agg[C.COL_ZERO], tr.loc[y, C.COL_ZERO])
    check(f"{y} median recomputed vs trend", agg[C.COL_MEDIAN], tr.loc[y, C.COL_MEDIAN], 1e-9)
    check(f"{y} enrollment recomputed vs trend", agg[C.COL_ENR], tr.loc[y, C.COL_ENR], 1)
k = guard("national_kpis", national.national_kpis)
truth("national KPI years 2025/2026/2027 present", set(k) == {2025, 2026, 2027})
for y0, y1 in [(2020, 2027), (2023, 2026), (2025, 2027)]:
    guard(f"trend_range {y0}-{y1}", lambda: national.trend_range(y0, y1))
df = national.trend_range(2020, 2027)
for cov in C.COVERAGE_TYPES:
    guard("coverage_chart " + cov, lambda: national.coverage_chart(df, cov).to_json())
    for m in C.METRICS:
        guard(f"metric_chart {m}/{cov}", lambda: national.metric_chart(df, m, cov).to_json())
guard("allowance_chart", lambda: national.allowance_chart(df).to_json())

# ------------------------------------------------------------------ geography
st_df = geographic.state_compare()
srow = st_df.set_index("state")
check("OH 2026 mean annualized $", srow.loc["OH", f"{C.COL_MEAN}_2026"], 339.68)
check("PR 2026 mean annualized $", srow.loc["PR", f"{C.COL_MEAN}_2026"], 600.96)
truth("PR flagged territory", bool(srow.loc["PR", "territory"]))
truth("51 state/territory rows (49 states + DC + PR)", len(st_df) == 51, str(len(st_df)))
print(f"       (info) OH 2027 approx mean ${srow.loc['OH', f'{C.COL_MEAN}_2027']:.2f}; PR 2027 approx mean ${srow.loc['PR', f'{C.COL_MEAN}_2027']:.2f}")
# cross-check state rollup against recomputation from plan x county data (county-enrollment weights)
pc = L.load_plan_county(2026)
for stt in ["OH", "PR"]:
    d = pc[(pc.state == stt) & (pc.enr_county > 0) & pc.eyewear_allowance_annualized.notna()]
    mean = (d.enr_county * d.eyewear_allowance_annualized).sum() / d.enr_county.sum()
    check(f"{stt} mean recomputed from vision_plan_county_2026.parquet", mean, srow.loc[stt, f"{C.COL_MEAN}_2026"], 0.01)
# every state: county table, ranking, county plan tables, map for each metric/mode
n_counties = n_plan_tables = n_rows = 0
for stt in st_df["state"]:
    cdf = guard(f"county_compare {stt}", lambda: geographic.county_compare(stt))
    if cdf is None or cdf.empty:
        continue
    for mode in C.YEAR_MODES:
        for col in geographic.LEVEL_COLS:
            guard(f"top_bottom {stt}/{mode}/{col}", lambda: geographic.top_bottom(cdf, col, mode, 8, 1000))
        guard(f"display_frame {stt}/{mode}", lambda: geographic.display_frame(cdf, mode, {"county": "County"}))
    n_counties += len(cdf)
    for _, r in cdf.head(3).iterrows():
        for y in (2026, 2027):
            t = guard(f"plan_county_table {stt}/{r.county_code}/{y}", lambda: geographic.plan_county_table(stt, r.county_code, y))
            if t is not None:
                n_plan_tables += 1
                n_rows += len(t)
for mode in C.YEAR_MODES:
    for m in C.METRICS:
        for cov in C.COVERAGE_TYPES:
            guard(f"state_map {mode}/{m}/{cov}", lambda: geographic.state_map(st_df, C.metric_column(m, cov), mode, "x").to_json())
truth("geographic drill-down ran", n_counties > 3000, f"{n_counties:,} county rows, {n_plan_tables} county plan tables ({n_rows:,} plan rows)")
# gold: biggest OH county has plans
oh = geographic.county_compare("OH")
pt = geographic.plan_county_table("OH", oh.iloc[0].county_code, 2026)
truth("OH top county has plan rows", len(pt) > 10, f"{oh.iloc[0].county} -> {len(pt)} plans")

# ------------------------------------------------------------------ carrier
orgs = carrier.org_compare([], [])
top3 = list(orgs.head(3)["parent_org"])
print("       top-3 parent orgs 2026:", top3, [round(x) for x in orgs.head(3)[f"{C.COL_ENR}_2026"]])
truth("top-3 = UnitedHealth, Humana, CVS", "UnitedHealth" in top3[0] and "Humana" in top3[1] and "CVS" in top3[2], str(top3))
top27 = list(orgs.sort_values(f"{C.COL_ENR}_2027", ascending=False).head(3)["parent_org"])
truth("2027 approx top-3 = UnitedHealth, Humana, CVS", "UnitedHealth" in top27[0] and "Humana" in top27[1] and "CVS" in top27[2], str(top27))
# cross-check vs the Analyst's own parent-org tables
for y in (2026, 2027):
    ref = L.load_org_summary(y)
    ref = ref[ref.universe.str.contains("headline")].set_index("value")
    mine = orgs.set_index("parent_org")
    common = ref.index.intersection(mine.index)
    d_any = (mine.loc[common, f"{C.COL_ANY}_{y}"] - ref.loc[common, "pct_enr_any_supp_vision"]).abs().max()
    d_eye = (mine.loc[common, f"{C.COL_EYE}_{y}"] - ref.loc[common, "pct_enr_supp_eyewear"]).abs().max()
    d_mean = (mine.loc[common, f"{C.COL_MEAN}_{y}"] - ref.loc[common, "allowance_annualized_wtd_mean"]).abs().max()
    d_enr = (mine.loc[common, f"{C.COL_ENR}_{y}"] - ref.loc[common, "enrollment_in_universe"]).abs().max()
    truth(f"{y} org table matches Analyst by_parent_org ({len(common)} orgs)", d_any < 0.01 and d_eye < 0.01 and d_mean < 0.01 and d_enr < 1,
          f"max|Δ| any={d_any:.4f} eye={d_eye:.4f} mean={d_mean:.4f} enr={d_enr:.2f}")
# filters + drill-down across contract and plan
combos = [([], []), (["HMO"], []), ([], ["D-SNP"]), (["Local PPO", "HMOPOS"], ["Non-SNP"]), ([], ["C-SNP", "I-SNP"])]
nc = npl = 0
for pts, snps in combos:
    o = guard(f"org_compare {pts}/{snps}", lambda: carrier.org_compare(pts, snps))
    if o is None:
        continue
    for mode in C.YEAR_MODES:
        guard("apply_min_enr", lambda: carrier.apply_min_enr(o, mode, 10_000))
        guard("display_frame org", lambda: geographic.display_frame(o, mode, {"parent_org": "Parent"}))
    for col in geographic.LEVEL_COLS:
        guard("org chart", lambda: carrier.org_compare_chart(o, col, "x", 10).to_json())
    for org in list(o.head(12)["parent_org"]):
        cm = guard(f"contract_compare {org}", lambda: carrier.contract_compare(org, pts, snps))
        if cm is None:
            continue
        nc += len(cm)
        for c in cm["contract_id"]:
            for y in (2026, 2027):
                guard(f"plan_table {c}/{y}", lambda: carrier.plan_table(carrier.plan_detail(c, y, pts, snps)))
            guard(f"plan_change_table {c}", lambda: carrier.plan_change_table(c, pts, snps))
            npl += 1
truth("carrier drill-down ran", nc > 50 and npl > 50, f"{nc} contract rows, {npl} contract plan tables x3 variants")
uh = carrier.contract_compare(orgs.iloc[0].parent_org, [], [])
truth("UnitedHealth has multiple contracts", len(uh) > 10, f"{len(uh)} contracts")
c0 = uh.iloc[0].contract_id
p0 = carrier.plan_table(carrier.plan_detail(c0, 2026, [], []))
truth("plan table has expected columns", {"Plan name", "Enrollment", "Exam copay", "Allowance/yr", "Frequency", "Shared allowance", "Counties", "States"} <= set(p0.columns), f"{c0}: {len(p0)} plans")

# ------------------------------------------------------------------ gating config
truth("Full Access = nothing gated", not any(C.is_gated(f, C.VIEW_FULL) for f in C.FEATURES))
gated = [f for f in C.FEATURES if C.is_gated(f, C.VIEW_PUBLIC)]
free = [f for f in C.FEATURES if not C.is_gated(f, C.VIEW_PUBLIC)]
truth("Public mode gates county/contract/plan detail", {"county_table", "county_plans", "contract_table", "plan_table"} <= set(gated), str(gated))
truth("Public mode keeps trends/state/org summary free", {"national_trends", "state_summary", "org_summary"} <= set(free), str(free))

print(f"\nElapsed {time.time() - t0:.1f}s")
bad = [r for r in results if not r[3]]
print(f"CHECKS: {len(results) - len(bad)}/{len(results)} passed; exceptions: {len(errors)}")
sys.exit(1 if bad or errors else 0)
