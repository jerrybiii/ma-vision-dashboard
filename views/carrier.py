"""Tab 3 — Carrier drill-down: Parent Organization → Contract → Plan."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analytics as A
import config as C
import data_loader as L
import ui
from views.geographic import FRIENDLY, LEVEL_COLS, display_frame
from views.national import LAYOUT

MIN_ENR_OPTIONS = [0, 1_000, 5_000, 10_000, 25_000, 50_000, 100_000, 250_000, 500_000, 1_000_000]


# ------------------------------- data functions -------------------------------------
def filtered_plans(year: int, plan_types: list[str], snps: list[str]) -> pd.DataFrame:
    d = L.load_plan_level(year)
    if plan_types:
        d = d[d["plan_type"].isin(plan_types)]
    if snps:
        d = d[d["snp_type"].isin(snps)]
    return d


def org_compare(plan_types: list[str], snps: list[str]) -> pd.DataFrame:
    a = A.aggregate_plans(filtered_plans(2026, plan_types, snps), ["parent_org"])
    b = A.aggregate_plans(filtered_plans(2027, plan_types, snps), ["parent_org"])
    m = A.compare_years(a, b, ["parent_org"], LEVEL_COLS + ["n_plans"])
    tot26, tot27 = m[f"{C.COL_ENR}_2026"].sum(), m[f"{C.COL_ENR}_2027"].sum()
    m["share_2026"] = 100 * m[f"{C.COL_ENR}_2026"] / tot26 if tot26 else float("nan")
    m["share_2027"] = 100 * m[f"{C.COL_ENR}_2027"] / tot27 if tot27 else float("nan")
    return m.sort_values(f"{C.COL_ENR}_2026", ascending=False, na_position="last").reset_index(drop=True)


def apply_min_enr(m: pd.DataFrame, mode: str, min_enr: float) -> pd.DataFrame:
    ref = f"{C.COL_ENR}_2027" if mode == C.LABEL_2027 else f"{C.COL_ENR}_2026"
    d = m[m[ref].fillna(0) >= min_enr]
    if mode == C.LABEL_2027:
        d = d.sort_values(ref, ascending=False)
    return d.reset_index(drop=True)


def contract_compare(org: str, plan_types: list[str], snps: list[str]) -> pd.DataFrame:
    frames = {}
    for y in (2026, 2027):
        d = filtered_plans(y, plan_types, snps)
        d = d[d["parent_org"] == org]
        frames[y] = A.aggregate_plans(d, ["contract_id"]) if len(d) else pd.DataFrame(columns=["contract_id", "n_plans"] + LEVEL_COLS)
    names = pd.concat([filtered_plans(y, plan_types, snps).query("parent_org == @org")[["contract_id", "org_marketing_name"]] for y in (2026, 2027)])
    names = names.drop_duplicates("contract_id")
    m = A.compare_years(frames[2026], frames[2027], ["contract_id"], LEVEL_COLS + ["n_plans"])
    m = m.merge(names, on="contract_id", how="left")
    return m.sort_values(f"{C.COL_ENR}_2026", ascending=False, na_position="last").reset_index(drop=True)


def plan_detail(contract: str, year: int, plan_types: list[str], snps: list[str]) -> pd.DataFrame:
    d = filtered_plans(year, plan_types, snps)
    d = d[d["contract_id"] == contract].copy()
    sa = L.load_service_area(year)
    d = d.merge(sa, on=["contract_id", "plan_id", "segment_id"], how="left")
    d["exam_copay"] = [A.exam_cost_label(c, m, p) for c, m, p in zip(d["exam_routine_covered"], d["exam_copay_routine_max"], d["exam_coins_routine_max_pct"])]
    d["freq"] = d["eyewear_allowance_period"].fillna("—")
    d["shared"] = d["vision_in_combined_allowance"].map({True: "Yes", False: ""})
    return d.sort_values("enr", ascending=False).reset_index(drop=True)


def plan_table(d: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "Plan ID": d["plan_id"], "Seg": d["segment_id"], "Plan name": d["plan_name"], "Plan type": d["plan_type"], "SNP": d["snp_type"],
        "Enrollment": d["enr"].round(0), "Exam copay": d["exam_copay"], "Eyewear covered": d["eyewear_supp_yn"].map({True: "Yes", False: "No"}),
        "Allowance/yr": d["eyewear_allowance_annualized"], "Filed allowance": d["eyewear_allowance_amt"], "Frequency": d["freq"],
        "Shared allowance": d["shared"], "Counties": d["n_counties"], "States": d["states"],
    })


def plan_change_table(contract: str, plan_types: list[str], snps: list[str]) -> pd.DataFrame:
    a, b = plan_detail(contract, 2026, plan_types, snps), plan_detail(contract, 2027, plan_types, snps)
    cols = ["plan_id", "segment_id", "plan_name", "plan_type", "snp_type", "enr", "eyewear_supp_yn", "eyewear_allowance_annualized", "freq", "exam_copay"]
    m = a[cols].merge(b[cols], on=["plan_id", "segment_id"], how="outer", suffixes=("_26", "_27"), indicator=True)
    m["Status"] = m["_merge"].map({"both": "Both years", "left_only": "2026 only (ended / renumbered)", "right_only": "2027 only (new / renumbered)"})
    name = m["plan_name_27"].fillna(m["plan_name_26"])
    out = pd.DataFrame({
        "Plan ID": m["plan_id"], "Seg": m["segment_id"], "Plan name": name, "Plan type": m["plan_type_27"].fillna(m["plan_type_26"]),
        "SNP": m["snp_type_27"].fillna(m["snp_type_26"]), "Status": m["Status"],
        "Enrollment 2026": m["enr_26"].round(0), "Enrollment 2027≈": m["enr_27"].round(0),
        "Allowance/yr 2026": m["eyewear_allowance_annualized_26"], "Allowance/yr 2027": m["eyewear_allowance_annualized_27"],
        "Δ Allowance ($)": m["eyewear_allowance_annualized_27"] - m["eyewear_allowance_annualized_26"],
        "Exam copay 2026": m["exam_copay_26"], "Exam copay 2027": m["exam_copay_27"],
        "Frequency 2026": m["freq_26"], "Frequency 2027": m["freq_27"],
    })
    return out.sort_values("Enrollment 2026", ascending=False, na_position="last").reset_index(drop=True)


# ------------------------------- charts ---------------------------------------------
def org_compare_chart(m: pd.DataFrame, col: str, label: str, n: int) -> go.Figure:
    kind = C.KIND[col]
    top = m.sort_values(f"{C.COL_ENR}_2026", ascending=False).head(n).iloc[::-1]
    short = top["parent_org"].str.replace(r",? (Inc\.?|Corporation|Corp\.?|Company|Co\.?|LLC)$", "", regex=True).str.slice(0, 34)
    fig = go.Figure()
    fig.add_bar(y=short, x=top[f"{col}_2026"], orientation="h", name="2026 (Actual)", marker_color=C.COLOR_2026,
                text=top[f"{col}_2026"].map(lambda v: A.fmt(v, kind)), textposition="outside", cliponaxis=False)
    fig.add_bar(y=short, x=top[f"{col}_2027"], orientation="h", name=C.LABEL_2027, marker=dict(color="rgba(224,138,0,.55)", line=dict(color=C.COLOR_2027, width=1.5), pattern_shape="/"),
                text=top[f"{col}_2027"].map(lambda v: A.fmt(v, kind)), textposition="outside", cliponaxis=False)
    fig.update_layout(**{**LAYOUT, "hovermode": "closest", "legend": dict(orientation="h", y=-0.08)},
                      title=f"Top {n} carriers by 2026 enrollment — {label}", barmode="group", height=max(420, 52 * n + 130))
    if kind == "pct":
        fig.update_xaxes(range=[max(0, float(min(top[f"{col}_2026"].min(), top[f"{col}_2027"].min(skipna=True) if top[f"{col}_2027"].notna().any() else 100)) - 10), 105])
    fig.update_xaxes(tickformat="~s" if kind == "int" else None, tickprefix="$" if kind.startswith("money") else "", ticksuffix="%" if kind == "pct" else "")
    return fig


# ------------------------------- render ---------------------------------------------
def render(coverage: str, metric: str) -> None:
    ui.data_as_of_note("carrier")
    mode_view = ui.view_mode()
    col = C.metric_column(metric, coverage)
    label = C.metric_label(metric, coverage)

    f1, f2, f3, f4 = st.columns([1.6, 1.4, 1.2, 1.2])
    mode = f1.radio("Year / mode", C.YEAR_MODES, key="car_mode")
    ptypes = f2.multiselect("Plan type", L.plan_type_options(), key="car_types", placeholder="All plan types")
    snps = f3.multiselect("SNP", L.SNP_OPTIONS, key="car_snp", placeholder="All (SNP + non-SNP)")
    min_enr = f4.select_slider("Min. org enrollment", MIN_ENR_OPTIONS, value=10_000, format_func=lambda v: f"{v:,}", key="car_minenr")
    if mode != C.LABEL_2026:
        st.markdown(ui.badge("approx"), unsafe_allow_html=True)
    else:
        st.markdown(ui.badge("actual"), unsafe_allow_html=True)
    st.caption("Filters apply to every table, KPI and chart below. Carriers with no 2027 parent-org assignment (new 2027 contracts) appear as “(Unassigned …)”.")

    all_orgs = org_compare(ptypes, snps)
    orgs = apply_min_enr(all_orgs, mode, min_enr)
    if orgs.empty:
        st.warning("No parent organizations match these filters.")
        return

    # ---------- leaderboard ----------
    ui.header(f"Parent organization leaderboard — {label}", f"{len(orgs):,} organizations ≥ {min_enr:,} enrollees · {mode}.", "org_summary")
    tbl, cfg = display_frame(orgs, mode, {"parent_org": "Parent organization"})
    if mode == C.LABEL_CHANGE:
        tbl.insert(1, "Plans 2026", orgs["n_plans_2026"]); tbl.insert(2, "Plans 2027≈", orgs["n_plans_2027"])
    else:
        tbl.insert(1, "Plans", A.pick(orgs, "n_plans", mode))
        tbl["Share of enrollment"] = A.pick(orgs, "share", mode)
        cfg["Share of enrollment"] = st.column_config.NumberColumn(format="%.1f%%")
    cfg["Plans"] = st.column_config.NumberColumn(format="%d")
    st.dataframe(tbl, column_config=cfg, hide_index=True, width="stretch", height=360, key="car_leader")

    n = st.slider("Carriers in comparison chart", 5, 20, 10, key="car_topn")
    st.plotly_chart(org_compare_chart(orgs, col, label, n), width="stretch", key="car_chart")
    st.caption(f"Bars are ranked by 2026 enrollment; the amber hatched bar is the 2027 approximation ({C.ENROLLMENT_SHORT} weights via CMS crosswalk).")

    # ---------- org KPIs ----------
    st.markdown("---")
    ordered = orgs
    org = st.selectbox("Parent organization", list(ordered["parent_org"]), key="car_org",
                       format_func=lambda o: f"{o} — {A.fmt(ordered.loc[ordered.parent_org == o, f'{C.COL_ENR}_2027' if mode == C.LABEL_2027 else f'{C.COL_ENR}_2026'].iloc[0], 'int')}")
    orow = all_orgs[all_orgs["parent_org"] == org].iloc[0]
    ui.header(f"{org} — organization KPIs", "2026 actual vs 2027 approximation (filters applied).", "org_kpis")
    ccol = C.COL_ANY if coverage == C.COVERAGE_ANY else C.COL_EYE
    ui.card_row([ui.compare_card("Enrollment", orow[f"{C.COL_ENR}_2026"], orow[f"{C.COL_ENR}_2027"], "int"),
                 ui.compare_card(coverage, orow[f"{ccol}_2026"], orow[f"{ccol}_2027"], "pct"),
                 ui.compare_card("$0 exam copay", orow[f"{C.COL_ZERO}_2026"], orow[f"{C.COL_ZERO}_2027"], "pct"),
                 ui.compare_card("Mean allowance/yr", orow[f"{C.COL_MEAN}_2026"], orow[f"{C.COL_MEAN}_2027"], "money"),
                 ui.compare_card("Median allowance/yr", orow[f"{C.COL_MEDIAN}_2026"], orow[f"{C.COL_MEDIAN}_2027"], "money0"),
                 ui.compare_card("Plans (segments)", orow["n_plans_2026"], orow["n_plans_2027"], "int")])

    # ---------- contracts ----------
    st.markdown("<div style='height:.6rem'></div>", unsafe_allow_html=True)
    cm = contract_compare(org, ptypes, snps)
    ui.header(f"Contracts under {org} ({len(cm)})", f"{mode}.", "contract_table")
    ct, ccfg = display_frame(cm, mode, {"contract_id": "Contract", "org_marketing_name": "Marketing name"})
    if mode == C.LABEL_CHANGE:
        ct.insert(2, "Plans 2026", cm["n_plans_2026"]); ct.insert(3, "Plans 2027≈", cm["n_plans_2027"])
    else:
        ct.insert(2, "Plans", A.pick(cm, "n_plans", mode))
    ui.render_table(ct, "contract_table", key="car_contract_tbl", column_config=ccfg, filename=f"contracts_{org[:20]}.csv".replace(" ", "_"))

    # ---------- plans ----------
    contracts = list(cm["contract_id"])
    ref = f"{C.COL_ENR}_2027" if mode == C.LABEL_2027 else f"{C.COL_ENR}_2026"
    names = dict(zip(cm["contract_id"], cm["org_marketing_name"]))
    enr = dict(zip(cm["contract_id"], cm[ref]))
    contract = st.selectbox("Contract", contracts, key=f"car_contract_{org}",
                            format_func=lambda c: f"{c} — {names.get(c) or ''} — {A.fmt(enr.get(c), 'int')} enrollees")
    ui.header(f"Plans in contract {contract}", "Vision benefit details per plan (segment). Allowance/yr is annualized; Filed allowance + Frequency are as filed with CMS.", "plan_table")
    if mode == C.LABEL_CHANGE:
        pt = plan_change_table(contract, ptypes, snps)
        pcfg = {c: st.column_config.NumberColumn(format="%d") for c in ["Enrollment 2026", "Enrollment 2027≈"]}
        pcfg.update({c: st.column_config.NumberColumn(format="$%.2f") for c in ["Allowance/yr 2026", "Allowance/yr 2027"]})
        pcfg["Δ Allowance ($)"] = st.column_config.NumberColumn(format="%+.2f")
        st.caption("Plans are matched on contract + plan ID + segment. CMS renumbers/consolidates plans for 2027, so “2026 only/2027 only” rows are often the same product under a new ID.")
    else:
        y = 2027 if mode == C.LABEL_2027 else 2026
        pt = plan_table(plan_detail(contract, y, ptypes, snps))
        pcfg = {"Enrollment": st.column_config.NumberColumn(format="%d"), "Allowance/yr": st.column_config.NumberColumn(format="$%.2f"),
                "Filed allowance": st.column_config.NumberColumn(format="$%.0f"), "Counties": st.column_config.NumberColumn(format="%d")}
    ui.render_table(pt, "plan_table", key=f"car_plan_tbl_{mode}", column_config=pcfg, filename=f"plans_{contract}.csv")
