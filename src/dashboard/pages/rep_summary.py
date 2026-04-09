"""
Rep Summary page.

Performance techniques applied:
- @st.cache_data(ttl=...): per-rep aggregation is memoised; switching reps
  uses cached data for previously-viewed reps.
- Trend line chart only rendered when there are ≥2 evaluations (avoids empty
  chart renders and the Plotly overhead on sparse data).
- Bar chart of dimension averages is built from a pure cached function —
  the same chart object is reused across re-runs until TTL expires.
"""
from __future__ import annotations

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

from src.config import CACHE_TTL_SECONDS, RUBRIC
from src.dashboard.state import get_coaching_service, get_eval_repo
from src.models.coaching import RepPerformance
from src.utils.scoring import score_color, score_label


# ---------------------------------------------------------------------------
# Cached fetches
# ---------------------------------------------------------------------------

@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_rep_ids() -> list[str]:
    return get_eval_repo().list_rep_ids()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_rep_performance(rep_id: str) -> dict | None:
    perf = get_coaching_service().get_rep_performance(rep_id)
    return perf.model_dump(mode="json") if perf else None


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_rep_evaluations(rep_id: str) -> list[dict]:
    return [e.model_dump(mode="json") for e in get_eval_repo().list_by_rep(rep_id)]


# ---------------------------------------------------------------------------
# Chart builders (pure + cached)
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def _build_dimension_bar(avg_scores: tuple[tuple[str, float], ...]) -> go.Figure:
    """Horizontal bar chart of per-dimension average scores."""
    dims = [RUBRIC[d].display_name for d, _ in avg_scores]
    scores = [s for _, s in avg_scores]
    colors = [score_color(s) for s in scores]

    fig = go.Figure(go.Bar(
        x=scores, y=dims,
        orientation="h",
        marker_color=colors,
        text=[f"{s:.2f}" for s in scores],
        textposition="outside",
    ))
    fig.update_layout(
        xaxis=dict(range=[0, 5.5], title="Average Score"),
        yaxis=dict(autorange="reversed"),
        margin=dict(l=10, r=10, t=10, b=10),
        height=280,
    )
    return fig


@st.cache_data(show_spinner=False)
def _build_trend_chart(call_ids: tuple[str, ...], scores: tuple[float, ...]) -> go.Figure:
    """
    Line chart of overall score over time.
    Args are plain tuples of primitives — always hashable for @st.cache_data.
    """
    # Inputs are newest-first; reverse for chronological display
    ordered_ids = list(reversed(call_ids))
    ordered_scores = list(reversed(scores))
    x = list(ordered_ids)
    y = list(ordered_scores)
    colors = [score_color(s) for s in y]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=y,
        mode="lines+markers",
        marker=dict(color=colors, size=8),
        line=dict(color="#6366f1", width=2),
        name="Overall Score",
    ))
    fig.add_hline(y=3.5, line_dash="dot", line_color="#f59e0b",
                  annotation_text="Good threshold")
    fig.update_layout(
        yaxis=dict(range=[0.5, 5.5], title="Score"),
        xaxis=dict(title="Call ID"),
        margin=dict(l=10, r=10, t=10, b=60),
        height=280,
    )
    return fig


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

def render() -> None:
    st.title("📊 Rep Summary")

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

    # ── Fetch (cached) ────────────────────────────────────────────────────
    perf_dict = _fetch_rep_performance(rep_id)
    if not perf_dict:
        st.warning(f"No performance data for {rep_id}.")
        return

    perf = RepPerformance(**perf_dict)
    eval_dicts = _fetch_rep_evaluations(rep_id)

    # ── KPI metrics ───────────────────────────────────────────────────────
    color = score_color(perf.avg_overall_score)
    trend_icon = {"improving": "📈", "declining": "📉", "stable": "➡️"}.get(perf.recent_trend, "")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Calls Evaluated", perf.call_count)
    m2.metric(
        "Avg Overall Score",
        f"{perf.avg_overall_score:.2f}",
        help="Weighted average across all rubric dimensions",
    )
    m3.metric("Quality Label", score_label(perf.avg_overall_score))
    m4.metric("Trend", f"{trend_icon} {perf.recent_trend.title()}")

    st.markdown("---")

    # ── Charts ────────────────────────────────────────────────────────────
    col_bar, col_trend = st.columns(2)

    with col_bar:
        st.subheader("Dimension Averages")
        sorted_scores = tuple(
            sorted(perf.avg_dimension_scores.items(), key=lambda x: x[1])
        )
        st.plotly_chart(_build_dimension_bar(sorted_scores), use_container_width=True)

    with col_trend:
        st.subheader("Score Trend Over Calls")
        if len(eval_dicts) >= 2:
            call_ids = tuple(e["call_id"] for e in eval_dicts)
            scores = tuple(e["overall_score"] for e in eval_dicts)
            st.plotly_chart(
                _build_trend_chart(call_ids, scores),
                use_container_width=True,
            )
        else:
            st.info("Need at least 2 evaluated calls to show a trend.")

    # ── Strengths / weaknesses ────────────────────────────────────────────
    st.markdown("---")
    col_weak, col_strong = st.columns(2)

    with col_weak:
        st.subheader("⚠️ Weakest Dimensions")
        for dim in perf.weakest_dimensions:
            cfg = RUBRIC.get(dim)
            if cfg:
                score = perf.avg_dimension_scores.get(dim, 0)
                st.markdown(
                    f"- **{cfg.display_name}**: "
                    f'<span style="color:{score_color(score)}">{score:.2f}</span>',
                    unsafe_allow_html=True,
                )

    with col_strong:
        st.subheader("✅ Strongest Dimensions")
        for dim in perf.strongest_dimensions:
            cfg = RUBRIC.get(dim)
            if cfg:
                score = perf.avg_dimension_scores.get(dim, 0)
                st.markdown(
                    f"- **{cfg.display_name}**: "
                    f'<span style="color:{score_color(score)}">{score:.2f}</span>',
                    unsafe_allow_html=True,
                )

    # ── Call history table ────────────────────────────────────────────────
    st.markdown("---")
    with st.expander(f"Call History ({len(eval_dicts)} calls)", expanded=False):
        if not eval_dicts:
            st.write("No calls yet.")
        else:
            for ev in eval_dicts:
                c1, c2, c3, c4 = st.columns([2, 2, 1.5, 3])
                c1.write(ev["call_id"])
                c2.write(ev["call_type"].replace("_", " ").title())
                color = score_color(ev["overall_score"])
                c3.markdown(
                    f'<span style="color:{color};font-weight:700">{ev["overall_score"]:.2f}</span>',
                    unsafe_allow_html=True,
                )
                c4.caption(ev.get("summary", "")[:80] + "…" if ev.get("summary") else "")
