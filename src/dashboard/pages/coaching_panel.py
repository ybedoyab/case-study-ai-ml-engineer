"""
Coaching Panel page.

Performance techniques applied:
- @st.fragment: the coaching generator section re-renders independently from
  the rest of the page. Clicking "Generate" only re-runs the fragment — not
  the rep selector or the performance display above it.
- @st.cache_data on previous summaries list so the history table doesn't
  re-query the DB on every interaction.
- LLM calls are intentionally NOT cached (always fresh — coaching should
  reflect the latest evaluation data and should never be stale).
"""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from src.config import CACHE_TTL_SECONDS, RUBRIC
from src.dashboard.state import get_coaching_repo, get_coaching_service, get_eval_repo
from src.models.coaching import CoachingSummary, RepPerformance
from src.utils.scoring import score_color, score_label


# ---------------------------------------------------------------------------
# Cached helpers
# ---------------------------------------------------------------------------

@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_rep_ids() -> list[str]:
    return get_eval_repo().list_rep_ids()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_rep_performance(rep_id: str) -> dict | None:
    perf = get_coaching_service().get_rep_performance(rep_id)
    return perf.model_dump(mode="json") if perf else None


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_coaching_history(rep_id: str) -> list[dict]:
    return [
        s.model_dump(mode="json")
        for s in get_coaching_repo().list_by_rep(rep_id)
    ]


# ---------------------------------------------------------------------------
# Fragment: coaching generator (re-runs independently, does NOT re-run page)
# ---------------------------------------------------------------------------

@st.fragment
def _coaching_generator(rep_id: str) -> None:
    """
    Isolated fragment — Streamlit only re-renders this section when the
    button is clicked, leaving the rest of the page untouched.
    """
    st.subheader("Generate Coaching Summary")

    if st.button("✨ Generate Personalised Coaching", use_container_width=True, type="primary"):
        with st.spinner("Claude is analysing call history and generating coaching…"):
            svc = get_coaching_service()
            summary = svc.generate_coaching_summary(rep_id)

        if not summary:
            st.error("Could not generate coaching — ensure this rep has evaluated calls.")
            return

        # Bust the history cache so the new summary appears immediately
        _fetch_coaching_history.clear()

        _display_coaching_summary(summary)

    # Show most recent previously-generated summary if no new one was created
    else:
        latest = get_coaching_repo().get_latest_for_rep(rep_id)
        if latest:
            st.caption(f"Showing cached summary from {latest.generated_at.strftime('%Y-%m-%d %H:%M UTC')}")
            _display_coaching_summary(latest)
        else:
            st.info("No coaching summary yet for this rep. Click the button above to generate one.")


def _display_coaching_summary(summary: CoachingSummary) -> None:
    """Render a CoachingSummary in a consistent card-like layout."""
    st.markdown("#### 📝 Summary")
    st.markdown(summary.summary)

    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown("#### ✅ Strengths")
        for s in summary.strengths:
            st.markdown(f"- {s}")

    with col_b:
        st.markdown("#### 🎯 Focus Areas")
        for f in summary.focus_areas:
            st.markdown(f"- {f}")

    st.markdown("#### 📋 Action Items")
    for i, item in enumerate(summary.action_items, 1):
        st.markdown(f"**{i}.** {item}")


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

def render() -> None:
    st.title("🎯 Coaching Panel")

    rep_ids = _fetch_rep_ids()
    if not rep_ids:
        st.info("No evaluations yet. Run evaluations from **All Evaluations** first.")
        return

    # ── Rep selector ──────────────────────────────────────────────────────
    default_rep = st.session_state.get("selected_rep_id", rep_ids[0])
    if default_rep not in rep_ids:
        default_rep = rep_ids[0]

    rep_id = st.selectbox("Select Representative", rep_ids, index=rep_ids.index(default_rep))
    st.session_state.selected_rep_id = rep_id

    # ── Performance snapshot (cached) ────────────────────────────────────
    perf_dict = _fetch_rep_performance(rep_id)
    if not perf_dict:
        st.warning(f"No performance data for {rep_id} yet.")
        return

    perf = RepPerformance(**perf_dict)

    st.markdown("---")
    st.subheader(f"Performance Snapshot — {rep_id}")

    m1, m2, m3 = st.columns(3)
    m1.metric("Calls Evaluated", perf.call_count)
    m2.metric("Avg Score", f"{perf.avg_overall_score:.2f} / 5")
    m3.metric("Trend", perf.recent_trend.title())

    # Dimension mini-bars (pure HTML, no chart overhead)
    st.markdown("**Dimension Averages:**")
    for dim, avg in sorted(perf.avg_dimension_scores.items(), key=lambda x: x[1]):
        cfg = RUBRIC.get(dim)
        label = cfg.display_name if cfg else dim
        color = score_color(avg)
        bar_width = int(avg / 5 * 100)
        st.markdown(
            f"<div style='margin-bottom:4px'>"
            f"<span style='font-size:0.85rem'>{label}</span> "
            f"<span style='color:{color};font-weight:700'>{avg:.2f}</span>"
            f"<div style='background:#e5e7eb;border-radius:4px;height:8px;margin-top:2px'>"
            f"<div style='background:{color};width:{bar_width}%;height:8px;border-radius:4px'></div>"
            f"</div></div>",
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # ── Fragment: coaching generator (isolated re-render) ─────────────────
    _coaching_generator(rep_id)

    # ── Coaching history (lazy — inside expander) ─────────────────────────
    st.markdown("---")
    history = _fetch_coaching_history(rep_id)
    with st.expander(f"Coaching History ({len(history)} sessions)", expanded=False):
        if not history:
            st.write("No history yet.")
        for entry in history:
            ts = datetime.fromisoformat(entry["generated_at"]).strftime("%Y-%m-%d %H:%M")
            st.markdown(f"**Generated:** {ts}")
            st.markdown(entry["summary"])
            st.markdown("---")
