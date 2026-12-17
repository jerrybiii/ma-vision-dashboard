"""Tab 1 — National overview & trends (2020–2027)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import analytics as A
import config as C
import data_loader as L
import ui

LAYOUT = dict(template="plotly_white", font=dict(family="Inter, system-ui, sans-serif", size=13, color="#12303A"),
              margin=dict(l=10, r=10, t=50, b=10), hovermode="x unified", legend=dict(orientation="h", y=-0.18))


# ------------------------------- data functions -------------------------------------
def national_kpis() -> dict:
    """Return {year: row-dict} for 2025, 2026, 2027 (trend file)."""
    t = L.load_trend().set_index("year")
    return {y: t.loc[y].to_dict() for y in (2025, 2026, 2027)}


def trend_range(y0: int, y1: int) -> pd.DataFrame:
    t = L.load_trend()
    return t[(t["year"] >= y0) & (t["year"] <= y1)].copy()


# ------------------------------- chart helpers --------------------------------------
def add_series(fig, df, col, name, color, width=3, dash_actual="solid", row=None, col_idx=None, secondary=None, opacity=1.0, fmt="%{y:.1f}"):
    """Actual points solid; the 2027 approximation drawn dashed with an open diamond marker."""
    kw = {} if row is None else dict(row=row, col=col_idx)
    if secondary is not None:
        kw["secondary_y"] = secondary
    act = df[~df["is_approx"]]
    apx = df[df["year"].isin([2026, 2027])] if (df["year"] == 2027).any() else df.iloc[0:0]
    fig.add_trace(go.Scatter(x=act["year"], y=act[col], mode="lines+markers", name=name, legendgroup=name,
                             line=dict(color=color, width=width, dash=dash_actual), marker=dict(size=7), opacity=opacity,
                             hovertemplate=f"{name}: {fmt}<extra></extra>"), **kw)
    if len(apx) == 2:
        fig.add_trace(go.Scatter(x=apx["year"], y=apx[col], mode="lines+markers", name=f"{name} (2027 approx.)", legendgroup=name,
                                 showlegend=False, line=dict(color=color, width=width, dash="dot"), opacity=opacity,
                                 marker=dict(size=[0.1, 11], symbol=["circle", "diamond-open"], line=dict(width=2.5, color=color)),
                                 hovertemplate=f"{name} (2027 approx.): {fmt}<extra></extra>"), **kw)


def shade_approx(fig, df):
    if (df["year"] == 2027).any():
        fig.add_vrect(x0=2026.5, x1=2027.5, fillcolor="#E08A00", opacity=0.09, line_width=0,
                      annotation_text="2027 approx.", annotation_position="top left", annotation_font=dict(color="#9A5B00", size=11))


def coverage_chart(df: pd.DataFrame, coverage: str) -> go.Figure:
    fig = go.Figure()
    sel_any, sel_eye = coverage == C.COVERAGE_ANY, coverage == C.COVERAGE_EYE
    add_series(fig, df, C.COL_ANY, "Any supplemental vision", "#0E7C86", 4.5 if sel_any else 2, opacity=1 if sel_any else .55)
    add_series(fig, df, C.COL_EYE, "Supplemental eyewear", "#1F4E9C", 4.5 if sel_eye else 2, opacity=1 if sel_eye else .55)
    add_series(fig, df, "pct_routine_exam", "Routine eye exam", "#8FA3AD", 2, opacity=.7)
    add_series(fig, df, C.COL_ZERO, "$0 exam copay (of exam-covered)", "#7A4FB5", 2.5)
    shade_approx(fig, df)
    fig.update_layout(**LAYOUT, title="Coverage trends — share of enrollment", yaxis=dict(title="% of enrollment", ticksuffix="%", range=[82, 100.5]),
                      xaxis=dict(dtick=1, title=None), height=430)
    return fig


def allowance_chart(df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    add_series(fig, df, C.COL_MEAN, "Mean annualized allowance", "#0E7C86", 4, secondary=False, fmt="$%{y:,.2f}")
    add_series(fig, df, C.COL_MEDIAN, "Median annualized allowance", "#1F4E9C", 3, secondary=False, fmt="$%{y:,.0f}")
    add_series(fig, df, "pct_allowance_every_2yrs_of_allowance_plans", "% resetting every 2 years", "#E08A00", 2.5, secondary=True, fmt="%{y:.1f}%")
    shade_approx(fig, df)
    fig.update_layout(**LAYOUT, title="Annualized eyewear allowance — mean, median and 2-year resets", xaxis=dict(dtick=1), height=430)
    fig.update_yaxes(title_text="$ per year (annualized)", tickprefix="$", secondary_y=False, rangemode="tozero")
    fig.update_yaxes(title_text="% of allowance enrollment", ticksuffix="%", secondary_y=True, range=[0, 60], showgrid=False)
    return fig


def metric_chart(df: pd.DataFrame, metric: str, coverage: str) -> go.Figure:
    col = C.metric_column(metric, coverage)
    kind = C.KIND[col]
    fig = go.Figure()
    if col == C.COL_ENR:
        act, apx = df[~df["is_approx"]], df[df["is_approx"]]
        fig.add_bar(x=act["year"], y=act[col], marker_color=C.COLOR_2026, name="Actual (CPSC)")
        fig.add_bar(x=apx["year"], y=apx[col], marker=dict(color="rgba(224,138,0,.35)", line=dict(color=C.COLOR_2027, width=2)),
                    marker_pattern_shape="/", name="2027 approx.")
        fig.update_yaxes(tickformat="~s")
    else:
        add_series(fig, df, col, C.metric_label(metric, coverage), C.COLOR_2026, 4, fmt="$%{y:,.2f}" if kind.startswith("money") else "%{y:.1f}%")
        shade_approx(fig, df)
        fig.update_yaxes(tickprefix="$" if kind.startswith("money") else "", ticksuffix="%" if kind == "pct" else "")
    fig.update_layout(**LAYOUT, title=f"Selected metric — {C.metric_label(metric, coverage)}", xaxis=dict(dtick=1), height=340, showlegend=False)
    return fig


# ------------------------------- render ---------------------------------------------
def render(coverage: str, metric: str) -> None:
    ui.data_as_of_note("national")
    k = national_kpis()
    k25, k26, k27 = k[2025], k[2026], k[2027]
    ui.header("National headline KPIs", "Headline universe: non-employer (non-EGHP) plans filing PBP B17 · enrollment-weighted.", "national_trends")

    def row(cur, prev, variant, ylabel, plabel):
        cards = []
        for lbl, col in [("Enrollment (headline)", C.COL_ENR), ("Any supplemental vision", C.COL_ANY), ("Supplemental eyewear", C.COL_EYE),
                         ("$0 routine-exam copay", C.COL_ZERO), ("Mean annualized allowance", C.COL_MEAN), ("Median annualized allowance", C.COL_MEDIAN)]:
            kind = C.KIND[col]
            txt, d = A.fmt_delta(prev[col], cur[col], kind)
            cards.append(ui.kpi_card(lbl, A.fmt(cur[col], kind), f"{txt} vs {plabel}", d, sub="" if col != C.COL_ZERO else "of exam-covered", variant=variant))
        ui.card_row(cards)

    st.markdown(f"**2026 actual** &nbsp;{ui.badge('actual')} &nbsp;<span class='section-note'>YoY vs 2025 actual</span>", unsafe_allow_html=True)
    row(k26, k25, "actual", "2026", "2025")
    st.markdown("<div style='height:.7rem'></div>", unsafe_allow_html=True)
    st.markdown(f"**2027 approximation** &nbsp;{ui.badge('approx')} &nbsp;<span class='section-note'>change vs 2026 actual</span>", unsafe_allow_html=True)
    row(k27, k26, "approx", "2027", "2026")
    st.caption(f"2027 enrollment change is not a market trend: it reflects {C.ENROLLMENT_SHORT} enrollment carried through the plan crosswalk "
               "(terminated plans' enrollees drop out, new 2027 plans have no weight).")

    st.markdown("---")
    c1, c2 = st.columns([3, 2])
    with c1:
        y0, y1 = st.select_slider("Year range (2020–2027)", options=list(range(2020, 2028)), value=(2020, 2027), key="nat_years")
    with c2:
        st.markdown(f"<div style='padding-top:1.7rem'>Coverage focus: <b>{coverage}</b> · Metric: <b>{metric}</b></div>", unsafe_allow_html=True)
    df = trend_range(y0, y1)
    if len(df) < 2:
        st.info("Select at least two years.")
        return
    a, b = st.columns(2)
    a.plotly_chart(coverage_chart(df, coverage), width="stretch", key="nat_cov")
    b.plotly_chart(allowance_chart(df), width="stretch", key="nat_allow")
    st.plotly_chart(metric_chart(df, metric, coverage), width="stretch", key="nat_metric")

    with st.expander("Trend data table"):
        show = df[["year", C.COL_ENR, C.COL_ANY, "pct_routine_exam", C.COL_EYE, C.COL_ZERO, "allowance_raw_mean", C.COL_MEAN, C.COL_MEDIAN,
                   "pct_allowance_every_2yrs_of_allowance_plans", "enrollment_basis"]].copy()
        show["year"] = show["year"].astype(str).where(show["year"] != 2027, "2027 (approx.)")
        st.dataframe(show, hide_index=True, width="stretch")

    with st.expander("Methodology & caveats", expanded=False):
        st.markdown(
            f"""
**Headline universe.** Non-employer-group (non-EGHP) plans that completed PBP Section B17 (vision). Employer plans almost never detail supplemental vision in PBP (~1%), so including them would deflate coverage (all-plan sensitivity: 2026 any-vision 83.2% vs 98.9% headline). PACE/MSA plans that leave B17 blank are excluded rather than counted as "no vision".

**Enrollment weighting.** Each historical year (2020–2025) uses that year's **November CPSC** enrollment; the 2026 plan year uses the **{C.LONG_2026} CPSC** enrollment and the 2027 approximation uses the **{C.LONG_2027} CPSC** enrollment (contract/plan/county sum). CPSC cells showing `*` (1–10 enrollees) are counted as 0 (≈1% undercount vs plan-level totals). Plans with no enrollment match drop out of the denominator. Plan enrollment is split equally across segments.

**2027 is an approximation.** No CY2027 enrollment exists yet (first month is Jan 2027). 2027 benefits are real filings (CMS PBP, Oct 2026) but weighted by **{C.ENROLLMENT_LONG} enrollment mapped through the CMS 2027 plan crosswalk**. Terminated plans' enrollees (~6.6%) are lost, new plans have weight 0, and members switching plans are not modeled. Plan-level 2027 enrollment ≈ 27.8M vs ≈ 30.2M in 2026; the county-level 2027 approximation (27.0M) additionally drops enrollment where no destination plan serves the county.

**Suppressed county cells.** County enrollment cells of 1–10 are suppressed by CMS (`*`) and counted as 0, so tiny counties can show unstable shares — filter on enrollment before ranking counties.

**Annualization.** Allowances are converted to a per-year equivalent: every 2 years → ½, every year → 1, every 3 months → ×4, every month → ×12; "other" periods are excluded. Only plans with a single comparable dollar allowance are included (per-item-only caps and no-maximum plans are excluded from mean/median). Monthly/quarterly resets create large outliers (max ≈ $3,444/yr in 2026), which pulls the mean above the median.

**$0 exam copay.** Share of exam-covered enrollment whose routine-exam copay and coinsurance maximums are both 0/blank.

**History.** 2020–2024 PBP files are mid/late-year updates; 2025–2027 are initial (October) releases. 2020 has no shared-allowance fields. Parent organization comes from each year's November CPSC contract file.
"""
        )
