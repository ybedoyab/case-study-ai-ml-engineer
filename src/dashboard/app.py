"""
Dashboard entry point.

Run with:
    streamlit run src/dashboard/app.py

Performance notes:
- Services are constructed once via @st.cache_resource in state.py.
- Page modules are imported lazily (inside the conditional branch) so
  Python only loads the code for the active page on each run.
- Heavy data fetches inside pages are wrapped in @st.cache_data(ttl=...).
"""
from __future__ import annotations

import sys
import os

# Ensure project root is on sys.path when running via `streamlit run`
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import streamlit as st

st.set_page_config(
    page_title="Third Way Health — QA Dashboard",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------

PAGES = {
    "All Evaluations": "evaluations_list",
    "Evaluation Detail": "evaluation_detail",
    "Rep Summary": "rep_summary",
    "Coaching": "coaching_panel",
}

PAGE_ICONS = {
    "All Evaluations": "📋",
    "Evaluation Detail": "🔍",
    "Rep Summary": "📊",
    "Coaching": "🎯",
}

st.sidebar.title("🏥 TWH QA System")
st.sidebar.markdown("---")

# Apply any programmatic navigation request BEFORE the radio widget is
# instantiated — Streamlit forbids modifying a widget-bound key after creation.
if "_nav_target" in st.session_state:
    st.session_state["nav_page"] = st.session_state.pop("_nav_target")

selected = st.sidebar.radio(
    "Navigate",
    list(PAGES.keys()),
    format_func=lambda p: f"{PAGE_ICONS[p]}  {p}",
    label_visibility="collapsed",
    key="nav_page",
)

st.sidebar.markdown("---")
st.sidebar.caption("Third Way Health · AI/ML Case Study")

# ---------------------------------------------------------------------------
# Lazy page dispatch — only import + run the active page module
# ---------------------------------------------------------------------------

module_name = PAGES[selected]

if module_name == "evaluations_list":
    from src.dashboard.pages.evaluations_list import render
elif module_name == "evaluation_detail":
    from src.dashboard.pages.evaluation_detail import render
elif module_name == "rep_summary":
    from src.dashboard.pages.rep_summary import render
else:
    from src.dashboard.pages.coaching_panel import render

render()
