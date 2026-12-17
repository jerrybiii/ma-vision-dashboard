"""Tab 2 — Geographic drill-down: National → State → County (→ plans serving the county)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analytics as A
import config as C
import data_loader as L
import ui
from views.national import LAYOUT

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
    "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "PR": "Puerto Rico", "VI": "U.S. Virgin Islands", "GU": "Guam", "AS": "American Samoa", "MP": "N. Mariana Islands",
}
LEVEL_COLS = [C.COL_ENR, C.COL_ANY, C.COL_EYE, C.COL_ZERO, C.COL_MEAN, C.COL_MEDIAN]
FRIENDLY = {C.COL_ENR: "Enrollment", C.COL_ANY: "Any supp. vision %", C.COL_EYE: "Supp. eyewear %", C.COL_ZERO: "$0 exam copay %",
            C.COL_MEAN: "Mean allowance/yr", C.COL_MEDIAN: "Median allowance/yr"}


# ------------------------------- data functions -------------------------------------
def state_compare() -> pd.DataFrame:
    a, b = L.load_state_rollup(2026), L.load_state_rollup(2027)
    m = A.compare_years(a, b, ["state"], LEVEL_COLS, extra=["territory"])
    m["state_name"] = m["state"].map(STATE_NAMES).fillna(m["state"])
    return m.sort_values(f"{C.COL_ENR}_2026", ascending=False).reset_index(drop=True)


def county_compare(state: str) -> pd.DataFrame:
    a = L.load_county_rollup(2026)
    b = L.load_county_rollup(2027)
    a, b = a[a["state"] == state], b[b["state"] == state]
    m = A.compare_years(a, b, ["county_code"], LEVEL_COLS, extra=["county", "fips"])
    m["county"] = m["county"].fillna(b.set_index("county_code")["county"].reindex(m["county_code"]).reset_index(drop=True))
    return m.sort_values(f"{C.COL_ENR}_2026", ascending=False, na_position="last").reset_index(drop=True)


def top_bottom(df: pd.DataFrame, col: str, mode: str, n: int, min_enr: float) -> pd.DataFrame:
    """Rank counties by the chosen metric/mode after an enrollment floor (applied to 2026 and 2027 enrollment of the mode)."""
    v = A.pick(df, col, mode)
    enr = df[f"{C.COL_ENR}_2027"] if mode == C.LABEL_2027 else df[f"{C.COL_ENR}_2026"]
    d = df.assign(_v=v, _enr=enr)
    d = d[(d["_enr"] >= min_enr) & d["_v"].notna()]
    return d.sort_values("_v", ascending=False)


def plan_county_table(state: str, county_code: str, year: int) -> pd.DataFrame:
    pc = L.load_plan_county(year)
    d = pc[(pc["state"] == state) & (pc["county_code"] == county_code)].copy()
    d["exam_copay"] = [A.exam_cost_label(c, m, p) for c, m, p in zip(d["exam_routine_covered"], d["exam_copay_routine_max"], d["exam_coins_routine_max_pct"])]
    d = d.sort_values("enr_county", ascending=False)
    out = pd.DataFrame({
        "Parent org": d["parent_org"], "Contract": d["contract_id"], "Plan": d["plan_id"], "Seg": d["segment_id"],
        "Plan name": d["plan_name"], "Plan type": d["plan_type"], "SNP": d["snp_type"],
        "County enrollment": d["enr_county"], "Eyewear covered": d["eyewear_supp_yn"].map({True: "Yes", False: "No"}),
        "Exam copay": d["exam_copay"], "Allowance/yr": d["eyewear_allowance_annualized"],
        "Reset period": d["eyewear_allowance_period"].fillna("—"), "Shared allowance": d["vision_in_combined_allowance"].map({True: "Yes", False: ""}),
        "Partial county": d["partial_county"].map({True: "Yes", False: ""}),
    })
    return out


# ------------------------------- display helpers ------------------------------------
def display_frame(df: pd.DataFrame, mode: str, id_cols: dict[str, str]) -> tuple[pd.DataFrame, dict]:
    """Friendly table + column_config for the chosen year-mode."""
    out = pd.DataFrame({new: df[old] for old, new in id_cols.items()})
    cfg = {}
    fmts = {"pct": "%.1f%%", "money": "$%.2f", "money0": "$%.0f", "int": "%d"}
    if mode in (C.LABEL_2026, C.LABEL_2027):
        for c in LEVEL_COLS:
            out[FRIENDLY[c]] = A.pick(df, c, mode)
            cfg[FRIENDLY[c]] = st.column_config.NumberColumn(format=fmts[C.KIND[c]])
    else:
        out["Enrollment 2026"] = df[f"{C.COL_ENR}_2026"]
        out["Enrollment 2027≈"] = df[f"{C.COL_ENR}_2027"]
        cfg["Enrollment 2026"] = st.column_config.NumberColumn(format="%d")
        cfg["Enrollment 2027≈"] = st.column_config.NumberColumn(format="%d")
        for c in LEVEL_COLS[1:]:
            unit = {"pct": "pp", "money": "$", "money0": "$"}[C.KIND[c]]
            name = f"Δ {FRIENDLY[c]} ({unit})"
            out[name] = df[f"{c}_chg"]
            cfg[name] = st.column_config.NumberColumn(format={"pct": "%+.1f", "money": "%+.2f", "money0": "%+.0f"}[C.KIND[c]])
    return out, cfg


def _scale(mode: str):
    if mode == C.LABEL_CHANGE:
        return "RdBu", True
    return ("YlOrBr" if mode == C.LABEL_2027 else "Teal"), False


def state_map(df: pd.DataFrame, col: str, mode: str, label: str) -> go.Figure:
    d = df[~df["territory"].fillna(False)].copy()
    d["_v"] = A.pick(d, col, mode)
    kind = C.KIND[col]
    scale, diverge = _scale(mode)
    if diverge:
        lim = float(d["_v"].abs().max())
        zr = dict(zmin=-lim, zmax=lim, zmid=0)
    else:
        zr = dict(zmin=float(d["_v"].min()), zmax=float(d["_v"].max()))
    fmt_val = d["_v"].map(lambda v: A.fmt(v, kind, signed=diverge))
    hover = ("<b>" + d["state_name"] + "</b><br>" + label + ": " + fmt_val + "<br>Enrollment 2026: "
             + d[f"{C.COL_ENR}_2026"].map(lambda v: A.fmt(v, "int")) + "<br>Enrollment 2027≈: " + d[f"{C.COL_ENR}_2027"].map(lambda v: A.fmt(v, "int")))
    fig = go.Figure(go.Choropleth(
        locations=d["state"], z=d["_v"], locationmode="USA-states", colorscale=scale, reversescale=(diverge), text=hover,
        hovertemplate="%{text}<extra></extra>", marker_line_color="white", marker_line_width=0.8,
        colorbar=dict(title=dict(text=("Δ " if diverge else "") + ("pp" if kind == "pct" and diverge else "$" if kind.startswith("money") else "%" if kind == "pct" else ""), side="top"),
                      thickness=14, len=0.7), **zr))
    fig.update_layout(geo=dict(scope="usa", projection=dict(type="albers usa"), showlakes=False, bgcolor="rgba(0,0,0,0)"),
                      margin=dict(l=0, r=0, t=10, b=0), height=470, template="plotly_white")
    return fig


def bar_topbottom(d: pd.DataFrame, col: str, mode: str, n: int, label: str, preview: int | None = None) -> go.Figure:
    kind = C.KIND[col]
    k = preview or n
    top, bot = d.head(k), d.tail(k).iloc[::-1] if len(d) > k else d.iloc[0:0]
    scale_color = C.COLOR_2027 if mode == C.LABEL_2027 else C.COLOR_2026
    fig = go.Figure()
    fig.add_bar(y=top["county"], x=top["_v"], orientation="h", name=f"Top {k}", marker_color=scale_color,
                text=top["_v"].map(lambda v: A.fmt(v, kind, signed=mode == C.LABEL_CHANGE)), textposition="auto")
    if len(bot):
        fig.add_bar(y=bot["county"], x=bot["_v"], orientation="h", name=f"Bottom {k}", marker_color="#8FA3AD",
                    text=bot["_v"].map(lambda v: A.fmt(v, kind, signed=mode == C.LABEL_CHANGE)), textposition="auto")
    fig.update_layout(**{**LAYOUT, "hovermode": "closest"}, title=f"Top / bottom counties — {label}", height=max(380, 26 * (len(top) + len(bot)) + 140),
                      yaxis=dict(autorange="reversed", categoryorder="array", categoryarray=list(top["county"]) + list(bot["county"])), barmode="relative")
    return fig


# ------------------------------- render ---------------------------------------------
def render(coverage: str, metric: str) -> None:
    ui.data_as_of_note("geographic")
    mode_view = ui.view_mode()
    col = C.metric_column(metric, coverage)
    label = C.metric_label(metric, coverage)
    kind = C.KIND[col]

    top1, top2 = st.columns([3, 2])
    with top1:
        mode = st.radio("Year / mode", C.YEAR_MODES, horizontal=True, key="geo_mode")
    with top2:
        if mode != C.LABEL_2026:
            st.markdown(ui.badge("approx"), unsafe_allow_html=True)
        else:
            st.markdown(ui.badge("actual"), unsafe_allow_html=True)
    if mode == C.LABEL_CHANGE and col == C.COL_ENR:
        st.markdown('<div class="callout warn">Enrollment “change” 2026→2027 mostly reflects the approximation method '
                    '(terminated plans drop out, new plans carry no weight; county-level 2027 also drops cells with no serving destination plan) — not true member loss.</div>',
                    unsafe_allow_html=True)

    st_df = state_compare()

    # ---------- National row ----------
    t = L.load_trend().set_index("year")
    n26, n27 = t.loc[2026], t.loc[2027]
    ui.header("National", "Headline universe totals; select a state on the map or below to drill down.", "state_summary")
    ui.card_row([ui.compare_card("Enrollment", n26[C.COL_ENR], n27[C.COL_ENR], "int"),
                 ui.compare_card("Any supplemental vision", n26[C.COL_ANY], n27[C.COL_ANY], "pct"),
                 ui.compare_card("Supplemental eyewear", n26[C.COL_EYE], n27[C.COL_EYE], "pct"),
                 ui.compare_card("$0 exam copay", n26[C.COL_ZERO], n27[C.COL_ZERO], "pct"),
                 ui.compare_card("Mean allowance/yr", n26[C.COL_MEAN], n27[C.COL_MEAN], "money"),
                 ui.compare_card("Median allowance/yr", n26[C.COL_MEDIAN], n27[C.COL_MEDIAN], "money0")])
    st.markdown("<div style='height:.6rem'></div>", unsafe_allow_html=True)

    # ---------- Map ----------
    ui.header(f"State map — {label}", f"{mode}. Click a state to drill down (or use the selector below).", "state_summary")
    mcol, side = st.columns([3, 1])
    with mcol:
        ev = st.plotly_chart(state_map(st_df, col, mode, label), width="stretch", key="geo_map", on_select="rerun", selection_mode="points")
    # map click -> state selector (processed once per distinct click)
    try:
        pts = ev.selection.points if ev and ev.selection else []
    except Exception:
        pts = []
    if pts:
        clicked = pts[0].get("location")
        if clicked and clicked != st.session_state.get("_last_map_click") and clicked in set(st_df["state"]):
            st.session_state["_last_map_click"] = clicked
            st.session_state["geo_state"] = clicked
    with side:
        pr = st_df[st_df["state"] == "PR"]
        if len(pr):
            r = pr.iloc[0]
            st.markdown(
                f'<div class="kpi actual"><div class="lbl">Puerto Rico (territory)</div>'
                f'<div class="sub">Not drawn on the Albers USA map. Select “PR” below to drill down.</div>'
                f'<div class="pair"><div><div class="t">Mean allowance 2026</div><div class="v">{A.fmt(r[f"{C.COL_MEAN}_2026"], "money")}</div></div></div>'
                f'<div class="pair"><div><div class="t">2027 approx.</div><div class="v a">{A.fmt(r[f"{C.COL_MEAN}_2027"], "money")}</div></div></div>'
                f'<div class="sub" style="margin-top:.4rem">{A.fmt(r[f"{C.COL_ENR}_2026"], "int")} enrollees · eyewear coverage {A.fmt(r[f"{C.COL_EYE}_2026"], "pct")} · '
                f'≈{r[f"{C.COL_MEAN}_2026"] / n26[C.COL_MEAN]:.1f}× the national mean</div></div>', unsafe_allow_html=True)
        st.markdown("<div style='height:.5rem'></div>", unsafe_allow_html=True)
        ranked = st_df.assign(_v=A.pick(st_df, col, mode)).dropna(subset=["_v"]).sort_values("_v", ascending=False)
        st.markdown(f"**Highest** ({mode.split(' (')[0] if mode != C.LABEL_CHANGE else 'Δ'})")
        for _, r in ranked.head(3).iterrows():
            st.markdown(f"{r['state']} · **{A.fmt(r['_v'], kind, signed=mode == C.LABEL_CHANGE)}**")
        st.markdown("**Lowest**")
        for _, r in ranked.tail(3).iloc[::-1].iterrows():
            st.markdown(f"{r['state']} · **{A.fmt(r['_v'], kind, signed=mode == C.LABEL_CHANGE)}**")

    with st.expander("State summary table (all states)", expanded=False):
        tbl, cfg = display_frame(st_df, mode, {"state": "State", "state_name": "Name"})
        st.dataframe(tbl, column_config=cfg, hide_index=True, width="stretch", key="geo_state_tbl")
        st.caption("Alaska and other territories have only employer-group plans in the data (no headline rows); 49 states + DC + PR are shown.")

    # ---------- State drill-down ----------
    st.markdown("---")
    states = list(st_df.sort_values("state_name")["state"])
    if "geo_state" not in st.session_state or st.session_state["geo_state"] not in states:
        st.session_state["geo_state"] = "OH"
    state = st.selectbox("State drill-down", states, format_func=lambda s: f"{STATE_NAMES.get(s, s)} ({s})", key="geo_state")
    srow = st_df[st_df["state"] == state].iloc[0]
    ui.header(f"{STATE_NAMES.get(state, state)} — state summary", "KPIs: 2026 actual vs 2027 approximation.", "state_kpis")
    ui.card_row([ui.compare_card("Enrollment", srow[f"{C.COL_ENR}_2026"], srow[f"{C.COL_ENR}_2027"], "int"),
                 ui.compare_card(coverage, srow[f"{C.COL_ANY if coverage == C.COVERAGE_ANY else C.COL_EYE}_2026"], srow[f"{C.COL_ANY if coverage == C.COVERAGE_ANY else C.COL_EYE}_2027"], "pct"),
                 ui.compare_card("$0 exam copay", srow[f"{C.COL_ZERO}_2026"], srow[f"{C.COL_ZERO}_2027"], "pct"),
                 ui.compare_card("Mean allowance/yr", srow[f"{C.COL_MEAN}_2026"], srow[f"{C.COL_MEAN}_2027"], "money"),
                 ui.compare_card("Median allowance/yr", srow[f"{C.COL_MEDIAN}_2026"], srow[f"{C.COL_MEDIAN}_2027"], "money0")])

    cdf = county_compare(state)
    st.markdown("<div style='height:.6rem'></div>", unsafe_allow_html=True)
    ui.header(f"Counties in {STATE_NAMES.get(state, state)} ({len(cdf):,})", f"{mode} · sortable (click column headers). Small counties are volatile — use the enrollment floor.", "county_table")
    ctbl, ccfg = display_frame(cdf, mode, {"county": "County", "fips": "FIPS"})
    ui.render_table(ctbl, "county_table", key="geo_county_tbl", column_config=ccfg, filename=f"counties_{state}.csv", height=380)

    # top / bottom chart
    ui.header("Top & bottom counties", f"Ranked by {label} ({mode}).", "county_charts")
    c1, c2 = st.columns(2)
    n = c1.slider("Counties per side", 3, 15, 8, key="geo_topn")
    min_enr = c2.number_input("Minimum county enrollment", 0, 100000, 1000, step=250, key="geo_minenr")
    ranked_c = top_bottom(cdf, col, mode, n, min_enr)
    if ranked_c.empty:
        st.info("No counties meet the enrollment floor.")
    else:
        gated = C.is_gated("county_charts", mode_view)
        k = C.preview_rows("county_charts") if gated else None
        st.plotly_chart(bar_topbottom(ranked_c, col, mode, n, label, k), width="stretch", key="geo_topbottom")
        if gated:
            ui.gate_banner("county_charts", f"Preview shows top/bottom {k} of {len(ranked_c):,} ranked counties.")

    # ---------- County drill-down ----------
    st.markdown("---")
    opts = cdf.dropna(subset=[f"{C.COL_ENR}_2026"]).copy() if mode != C.LABEL_2027 else cdf.dropna(subset=[f"{C.COL_ENR}_2027"]).copy()
    if opts.empty:
        st.info("No county data for this selection.")
        return
    labels = {r["county_code"]: f"{r['county']} — {A.fmt(r[f'{C.COL_ENR}_2027'] if mode == C.LABEL_2027 else r[f'{C.COL_ENR}_2026'], 'int')} enrollees" for _, r in opts.iterrows()}
    ckey = f"geo_county_{state}"
    ccode = st.selectbox("County drill-down", list(labels), format_func=labels.get, key=ckey)
    crow = cdf[cdf["county_code"] == ccode].iloc[0]
    ui.header(f"{crow['county']} County, {state} — county KPIs", "2026 actual vs 2027 approximation.", "county_kpis")
    if C.is_gated("county_kpis", mode_view):
        ui.gate_banner("county_kpis", "County KPI cards are part of granular county views.")
    else:
        ccol = C.COL_ANY if coverage == C.COVERAGE_ANY else C.COL_EYE
        ui.card_row([ui.compare_card("Enrollment", crow[f"{C.COL_ENR}_2026"], crow[f"{C.COL_ENR}_2027"], "int"),
                     ui.compare_card(coverage, crow[f"{ccol}_2026"], crow[f"{ccol}_2027"], "pct"),
                     ui.compare_card("$0 exam copay", crow[f"{C.COL_ZERO}_2026"], crow[f"{C.COL_ZERO}_2027"], "pct"),
                     ui.compare_card("Mean allowance/yr", crow[f"{C.COL_MEAN}_2026"], crow[f"{C.COL_MEAN}_2027"], "money"),
                     ui.compare_card("Median allowance/yr", crow[f"{C.COL_MEDIAN}_2026"], crow[f"{C.COL_MEDIAN}_2027"], "money0")])

    ui.header("MA plans serving this county", f"County enrollment per plan ({C.SHORT_2026} CPSC for 2026; 2027 = {C.SHORT_2027} weights via crosswalk approximation). Cells with 1–10 enrollees are suppressed by CMS and counted as 0.", "county_plans")
    if mode == C.LABEL_CHANGE:
        ty = st.radio("Plan table year", [2026, 2027], horizontal=True, format_func=lambda y: "2026 (Actual)" if y == 2026 else "2027 (Approx.)", key="geo_plan_year")
    else:
        ty = 2027 if mode == C.LABEL_2027 else 2026
    if ty == 2027:
        st.markdown(ui.badge("approx"), unsafe_allow_html=True)
    ptbl = plan_county_table(state, ccode, ty)
    pcfg = {"County enrollment": st.column_config.NumberColumn(format="%d"), "Allowance/yr": st.column_config.NumberColumn(format="$%.2f")}
    ui.render_table(ptbl, "county_plans", key=f"geo_plans_{ty}", column_config=pcfg, filename=f"plans_{state}_{ccode}_{ty}.csv")
