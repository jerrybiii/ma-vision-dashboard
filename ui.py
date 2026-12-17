"""Shared Streamlit UI helpers: CSS, KPI cards, badges, gated tables."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

import analytics as A
import config as C

CSS = """
<style>
html, body, [class*="css"] { font-feature-settings: "tnum" 1, "cv11" 1; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px; }
h1, h2, h3 { letter-spacing: -0.01em; color: #0B2A33; }
.app-title { font-size: 1.85rem; font-weight: 750; color:#0B2A33; margin: 0 0 .1rem 0; letter-spacing:-0.02em;}
.app-sub { color:#4D6872; font-size: .98rem; margin-bottom: .6rem;}
.badge { display:inline-block; padding:.12rem .6rem; border-radius:999px; font-size:.74rem; font-weight:650; letter-spacing:.01em; vertical-align:middle;}
.badge-approx { background:#FFF3DC; color:#9A5B00; border:1px solid #F5C879; }
.badge-actual { background:#E1F3F4; color:#0A5B63; border:1px solid #9ED6DA; }
.badge-free { background:#E5F5EC; color:#16683F; border:1px solid #A7DBC0; }
.badge-gated { background:#EFEAFB; color:#53309B; border:1px solid #C9BBF0; }
.kpi { background:#fff; border:1px solid #DCE7EB; border-radius:14px; padding:.85rem 1rem .8rem 1rem; height:100%;
       box-shadow: 0 1px 2px rgba(16,50,60,.05); }
.kpi.approx { border-left:5px solid #E08A00; background:linear-gradient(180deg,#FFFDF8,#FFFFFF); }
.kpi.actual { border-left:5px solid #0E7C86; }
.kpi .lbl { font-size:.74rem; text-transform:uppercase; letter-spacing:.06em; color:#58727C; font-weight:650; }
.kpi .val { font-size:1.7rem; font-weight:760; color:#0B2A33; line-height:1.15; margin:.15rem 0; }
.kpi .sub { font-size:.78rem; color:#58727C; }
.kpi .dlt { display:inline-block; font-size:.78rem; font-weight:700; padding:.05rem .45rem; border-radius:6px; margin-right:.35rem;}
.dlt.up { background:#E3F5EA; color:#16683F; } .dlt.down { background:#FBE7E4; color:#A32A1C; } .dlt.flat { background:#EEF2F4; color:#51666F; }
.kpi .pair { display:flex; justify-content:space-between; gap:.6rem; margin-top:.2rem; }
.kpi .pair div { flex:1; }
.kpi .pair .t { font-size:.68rem; color:#6B828B; text-transform:uppercase; letter-spacing:.05em; }
.kpi .pair .v { font-size:1.18rem; font-weight:740; color:#0B2A33; }
.kpi .pair .v.a { color:#B36B00; }
.gate { border:1.5px dashed #A892DE; background:linear-gradient(135deg,#F7F4FE,#FFFFFF); border-radius:14px; padding:.9rem 1.1rem; margin:.5rem 0 .6rem 0; }
.gate .h { font-weight:750; color:#44257F; font-size:1rem; }
.gate .b { color:#5A4A82; font-size:.88rem; margin-top:.15rem; }
.callout { border:1px solid #DCE7EB; background:#F6FAFB; border-radius:12px; padding:.7rem .95rem; font-size:.9rem; color:#2B4752; }
.callout.warn { background:#FFF8EA; border-color:#F5D9A0; }
.section-note { color:#58727C; font-size:.85rem; }
div[data-testid="stTabs"] button[role="tab"] { font-weight:650; font-size:1.0rem; }
section[data-testid="stSidebar"] { border-right:1px solid #DCE7EB; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def badge(kind: str, text: str | None = None) -> str:
    text = text or {"approx": C.BADGE_2027, "actual": C.BADGE_2026, "free": "FREE", "gated": "🔒 GATED"}[kind]
    return f'<span class="badge badge-{kind}">{html.escape(text)}</span>'


def badge_md(kind: str, text: str | None = None) -> None:
    st.markdown(badge(kind, text), unsafe_allow_html=True)


def tier_badge(feature: str) -> str:
    return badge("gated" if C.FEATURES[feature]["tier"] == C.GATED else "free")


def header(title: str, sub: str = "", feature: str | None = None) -> None:
    extra = f" &nbsp;{tier_badge(feature)}" if feature else ""
    st.markdown(f"### {title}{extra}", unsafe_allow_html=True)
    if sub:
        st.markdown(f'<div class="section-note">{sub}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------------------
# KPI cards
# ---------------------------------------------------------------------------------------
def kpi_card(label: str, value: str, delta_txt: str = "", direction: str = "flat", sub: str = "", variant: str = "actual") -> str:
    d = f'<span class="dlt {direction}">{html.escape(delta_txt)}</span>' if delta_txt else ""
    return (f'<div class="kpi {variant}"><div class="lbl">{html.escape(label)}</div><div class="val">{html.escape(value)}</div>'
            f'<div>{d}<span class="sub">{html.escape(sub)}</span></div></div>')


def compare_card(label: str, v26, v27, kind: str, lbl26: str = "2026", lbl27: str = "2027 approx.") -> str:
    txt, direction = A.fmt_delta(v26, v27, kind)
    return (f'<div class="kpi actual"><div class="lbl">{html.escape(label)}</div>'
            f'<div class="pair"><div><div class="t">{lbl26}</div><div class="v">{A.fmt(v26, kind)}</div></div>'
            f'<div><div class="t">{lbl27}</div><div class="v a">{A.fmt(v27, kind)}</div></div></div>'
            f'<div style="margin-top:.35rem"><span class="dlt {direction}">{html.escape(txt)}</span><span class="sub">2026 → 2027 approx.</span></div></div>')


def card_row(cards: list[str]) -> None:
    cols = st.columns(len(cards))
    for c, html_ in zip(cols, cards):
        c.markdown(html_, unsafe_allow_html=True)


# ---------------------------------------------------------------------------------------
# Gating
# ---------------------------------------------------------------------------------------
def view_mode() -> str:
    return st.session_state.get("view_mode", C.DEFAULT_VIEW_MODE)


def gate_banner(feature: str, extra: str = "") -> None:
    label = C.FEATURES[feature]["label"]
    cta = f' <a href="{html.escape(C.UPGRADE_URL)}" target="_blank">Request access →</a>' if C.UPGRADE_URL else ""
    st.markdown(
        f'<div class="gate"><div class="h">🔒 Premium detail: {html.escape(label)}</div>'
        f'<div class="b">You are viewing a <b>Public Preview</b>. {html.escape(extra) or "Full granular detail is available with an upgraded plan."}{cta}'
        f'<br/>Switch the sidebar <i>View Mode</i> to “Full Access” to see the complete view (preview toggle).</div></div>',
        unsafe_allow_html=True,
    )


def render_table(df: pd.DataFrame, feature: str, key: str, column_config: dict | None = None, filename: str = "export.csv",
                 height: int | str = "auto", hide_index: bool = True) -> None:
    """Show a dataframe; in Public mode show only preview rows + a lock banner."""
    gated = C.is_gated(feature, view_mode())
    n = len(df)
    if gated:
        k = C.preview_rows(feature)
        st.dataframe(df.head(k), column_config=column_config, hide_index=hide_index, width="stretch", key=f"{key}_prev")
        gate_banner(feature, f"Showing {min(k, n)} of {n:,} rows.")
        return
    st.dataframe(df, column_config=column_config, hide_index=hide_index, width="stretch", height=height, key=key)
    if n:
        st.download_button("⬇ Download CSV", df.to_csv(index=False).encode(), file_name=filename, mime="text/csv", key=f"{key}_dl")


# ---------------------------------------------------------------------------------------
# Data-as-of
# ---------------------------------------------------------------------------------------
def _weights_2027_txt(d: dict) -> str:
    if d["weights_2027_approximated"]:
        return f"approximated ({d['short_2027']} CPSC weights mapped through the CMS 2027 plan crosswalk)"
    return "actual (not approximated)"


def data_as_of_sidebar() -> None:
    """Sidebar 'Data as of' block, driven by data/DATA_MANIFEST.json via config.data_as_of()."""
    d = C.data_as_of()
    st.markdown("**Data as of**")
    lines = [f"- 2026 weights: **{d['label_2026']}**",
             f"- 2027 weighting month: **{d['label_2027']}**",
             f"- 2027 weights: {_weights_2027_txt(d)}",
             f"- Snapshot: **{d['snapshot_date']}**"]
    st.markdown("\n".join(lines))
    with st.expander("Plan years & sources"):
        rows = [f"- **{y['year']}**{' (approx.)' if y['approx'] else ''}: {y['pbp_release']} · {y['enrollment_label']}"
                for y in d["plan_years"]]
        st.markdown("\n".join(rows) if rows else "No plan-year metadata available.")
        if not d["manifest_present"]:
            st.caption("No DATA_MANIFEST.json for this snapshot; snapshot date = newest bundled data file.")


def data_as_of_note(tab: str = "") -> None:
    """Short data-as-of note shown at the top of each tab."""
    d = C.data_as_of()
    pbp = {y["year"]: y for y in d["plan_years"]}
    pbp_txt = "; ".join(f"{y}: {pbp[y]['pbp_release'].replace('CMS ', '')}" for y in (2026, 2027) if y in pbp)
    hist = ""
    if tab == "national":
        hist = " 2020–2025 trend years use each year's own November CPSC enrollment."
    st.caption(
        f"📅 Data as of snapshot {d['snapshot_date']} · Plan years 2026 & 2027"
        + (f" ({pbp_txt})" if pbp_txt else "")
        + f" · 2026 weights: {d['label_2026']} · 2027 weights: {d['label_2027']}, {_weights_2027_txt(d)}.{hist}"
    )


def data_as_of_footer() -> str:
    d = C.data_as_of()
    return (f"Data as of snapshot {d['snapshot_date']} · 2026: {d['label_2026']} · 2027: {d['label_2027']} · "
            f"2027 weights {'approximated via CMS crosswalk' if d['weights_2027_approximated'] else 'actual'}.")


def page_header() -> None:
    st.markdown(f'<div class="app-title">{C.APP_TITLE}</div>'
                f'<div class="app-sub">CMS PBP Section B17 · enrollment-weighted · 2020–2026 actual, '
                f'{badge("approx")}</div>', unsafe_allow_html=True)
