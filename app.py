"""MA Vision Benefits Explorer — Streamlit entry point.  Run: ./run.sh  (or `streamlit run app.py`)."""
import streamlit as st

import config as C
import ui

st.set_page_config(page_title="MA Vision Explorer", page_icon="👁️", layout="wide", initial_sidebar_state="expanded")
ui.inject_css()

from views import carrier, geographic, national  # noqa: E402  (after page config)

# ----------------------------------- sidebar ------------------------------------------
with st.sidebar:
    st.markdown("### 👁️ MA Vision Explorer")
    st.caption("Medicare Advantage vision benefits · CMS PBP B17")

    st.markdown("**View mode** (monetization preview)")
    if "view_mode" not in st.session_state:
        st.session_state["view_mode"] = C.DEFAULT_VIEW_MODE
    st.radio("View mode", C.VIEW_MODES, key="view_mode", label_visibility="collapsed")
    if st.session_state["view_mode"] == C.VIEW_PUBLIC:
        st.markdown('<div class="callout">Previewing the public tier: granular county / contract / plan detail is locked.</div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("**Filters** (apply to all tabs)")
    coverage = st.radio("Coverage type", C.COVERAGE_TYPES, key="coverage")
    metric = st.selectbox("Key metric", C.METRICS, key="metric",
                          help="Drives map colors, trend highlight and carrier chart. Coverage % follows the coverage type above.")
    st.caption("Year filters live in each tab: 2020–2027 on trends; 2026 / 2027 approx. / change on geographic & carrier views.")

    st.markdown("---")
    with st.expander("What's free vs. gated?"):
        free = [f["label"] for f in C.FEATURES.values() if f["tier"] == C.FREE]
        gated = [f["label"] for f in C.FEATURES.values() if f["tier"] == C.GATED]
        st.markdown("**Free (high-level)**\n" + "\n".join(f"- {x}" for x in free))
        st.markdown("**Gated (granular)**\n" + "\n".join(f"- 🔒 {x}" for x in gated))
    st.markdown("---")
    ui.data_as_of_sidebar()
    st.caption(f"Data: `{C.DATA_DIR}` (read-only)")

# ----------------------------------- main ---------------------------------------------
ui.page_header()
t1, t2, t3 = st.tabs(["📈 National Overview & Trends", "🗺️ Geographic Drill-Down", "🏢 Carrier Drill-Down"])
with t1:
    national.render(coverage, metric)
with t2:
    geographic.render(coverage, metric)
with t3:
    carrier.render(coverage, metric)

st.markdown("---")
st.caption(f"Source: CMS PBP benefits files & CPSC enrollment, processed by MA Vision Analyst. {ui.data_as_of_footer()} {C.BADGE_2027}.")
