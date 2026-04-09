"""
Evaluation Detail page.

Performance techniques applied:
- @st.cache_data(ttl=...): per-call-id fetches are memoised; switching calls
  uses the cache for previously-viewed ones, never re-hitting the DB.
- _build_radar and _build_comparison_table take only hashable primitives as
  args so @st.cache_data can key on them correctly.
- Evidence / suggestion expanders use lazy DOM rendering.
- Transcript expander is collapsed by default — its content is not rendered
  until the user opens it.
"""
from __future__ import annotations

import streamlit as st
import plotly.graph_objects as go

from src.config import CACHE_TTL_SECONDS, RUBRIC
from src.dashboard.state import get_eval_repo, get_transcript_repo
from src.models.evaluation import QAEvaluation
from src.models.transcript import CallTranscript
from src.utils.scoring import score_color, score_label


# ---------------------------------------------------------------------------
# Cached fetches
# ---------------------------------------------------------------------------

@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_evaluation(call_id: str) -> dict | None:
    ev = get_eval_repo().get_by_id(call_id)
    return ev.model_dump(mode="json") if ev else None


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_transcript(call_id: str) -> dict | None:
    t = get_transcript_repo().get_by_id(call_id)
    return t.model_dump(mode="json") if t else None


# ---------------------------------------------------------------------------
# Chart builders — hashable-only args for correct @st.cache_data keying
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def _build_radar(
    ai_scores: tuple[tuple[str, int], ...],
    gt_scores: tuple[tuple[str, int], ...] | None,
) -> go.Figure:
    ai_dict = dict(ai_scores)
    gt_dict = dict(gt_scores) if gt_scores else None

    dims = list(RUBRIC.keys())
    labels = [RUBRIC[d].display_name for d in dims]
    ai_vals = [ai_dict.get(d, 0) for d in dims]
    closed_vals = ai_vals + [ai_vals[0]]
    closed_labels = labels + [labels[0]]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=closed_vals, theta=closed_labels,
        fill="toself", name="AI Score", line_color="#6366f1",
    ))
    if gt_dict:
        gt_vals = [gt_dict.get(d, 0) for d in dims]
        fig.add_trace(go.Scatterpolar(
            r=gt_vals + [gt_vals[0]], theta=closed_labels,
            fill="toself", name="Human Reviewer",
            line_color="#f59e0b", opacity=0.55,
        ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 5])),
        showlegend=True,
        margin=dict(l=20, r=20, t=40, b=20),
        height=360,
    )
    return fig


# ---------------------------------------------------------------------------
# Comparison helpers
# ---------------------------------------------------------------------------

def _delta_badge(delta: float) -> str:
    """Colored HTML badge for Δ value."""
    if abs(delta) <= 0.3:
        color, icon = "#22c55e", "✓"
    elif abs(delta) <= 1.0:
        color, icon = "#f59e0b", "~"
    else:
        color, icon = "#ef4444", "✗"
    sign = "+" if delta > 0 else ""
    return (
        f'<span style="background:{color}22;color:{color};'
        f'border-radius:4px;padding:1px 6px;font-size:0.85rem;font-weight:600">'
        f'{icon} {sign}{delta:+.2f}</span>'
    )


def _agreement_label(abs_delta: float) -> str:
    if abs_delta == 0:
        return "Exact match"
    if abs_delta <= 1:
        return "Within ±1"
    if abs_delta <= 2:
        return "Off by 2"
    return "Large gap"


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

def render() -> None:
    st.title("🔍 Evaluation Detail")

    # ── Call ID selector ──────────────────────────────────────────────────
    # Pre-fill from session_state so clicking "View" on the list works.
    call_id_input = st.text_input(
        "Call ID",
        value=st.session_state.get("selected_call_id", ""),
        placeholder="e.g. TWH-2026-00147",
    )
    if call_id_input:
        st.session_state.selected_call_id = call_id_input

    call_id = st.session_state.get("selected_call_id", "")
    if not call_id:
        st.info("Select a call from **All Evaluations** or enter a Call ID above.")
        return

    # ── Fetch ─────────────────────────────────────────────────────────────
    ev_dict = _fetch_evaluation(call_id)
    if not ev_dict:
        st.warning(f"No evaluation found for `{call_id}`. Run the evaluation first.")
        return

    ev = QAEvaluation(**ev_dict)
    transcript_dict = _fetch_transcript(call_id)
    transcript = CallTranscript(**transcript_dict) if transcript_dict else None

    # ── Ground-truth extraction ───────────────────────────────────────────
    gt_qa = transcript.ground_truth_qa if transcript else None
    gt_dim_scores: dict[str, int] | None = None
    if gt_qa:
        ds = gt_qa.dimension_scores
        gt_dim_scores = {
            "greeting_identity_verification": ds.greeting_identity_verification,
            "empathy_tone": ds.empathy_tone,
            "accuracy_completeness": ds.accuracy_completeness,
            "protocol_adherence": ds.protocol_adherence,
            "closing_next_steps": ds.closing_next_steps,
        }

    ai_dim_scores = ev.scores_dict()

    # ── Header metrics ────────────────────────────────────────────────────
    st.markdown(f"### `{ev.call_id}` — {ev.call_type.replace('_', ' ').title()}")

    if gt_qa:
        m1, m2, m3, m4, m5 = st.columns(5)
        overall_delta = ev.overall_score - gt_qa.overall_score
        m1.metric("AI Score", f"{ev.overall_score:.2f} / 5")
        m2.metric(
            "Human Score",
            f"{gt_qa.overall_score:.2f} / 5",
            delta=f"{overall_delta:+.2f} AI vs GT",
            delta_color="normal",
        )
        m3.metric("AI Label", score_label(ev.overall_score))
        m4.metric("Rep ID", ev.rep_id)
        m5.metric("Duration", f"{ev.duration_seconds}s")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("AI Score", f"{ev.overall_score:.2f} / 5")
        m2.metric("Quality Label", score_label(ev.overall_score))
        m3.metric("Rep ID", ev.rep_id)
        m4.metric("Duration", f"{ev.duration_seconds}s")

    st.markdown(f"> *{ev.summary}*")

    # ── GT vs AI Comparison table (shown when GT is available) ────────────
    if gt_qa and gt_dim_scores:
        st.markdown("---")
        st.subheader("📐 Human Reviewer vs AI Comparison")

        # Reviewer notes — shown prominently before the table
        st.info(f"**Reviewer notes:** {gt_qa.reviewer_notes}")

        # Alignment score
        matching = sum(
            1 for dim in RUBRIC
            if abs(ai_dim_scores.get(dim, 0) - gt_dim_scores.get(dim, 0)) <= 1
        )
        alignment_pct = int(matching / len(RUBRIC) * 100)
        align_color = "#22c55e" if alignment_pct >= 80 else "#f59e0b" if alignment_pct >= 60 else "#ef4444"

        a1, a2, a3 = st.columns(3)
        a1.metric("AI Overall", f"{ev.overall_score:.2f}")
        a2.metric("Human Overall", f"{gt_qa.overall_score:.2f}")
        a3.markdown(
            f"**Alignment Score**<br>"
            f'<span style="font-size:1.8rem;font-weight:700;color:{align_color}">'
            f"{alignment_pct}%</span>"
            f'<span style="font-size:0.8rem;color:#6b7280"> ({matching}/{len(RUBRIC)} dims within ±1)</span>',
            unsafe_allow_html=True,
        )

        st.markdown("<br>", unsafe_allow_html=True)

        # Per-dimension comparison table
        hdr = st.columns([3, 1, 1, 1.5, 2])
        for col, label in zip(hdr, ["Dimension", "Human", "AI", "Δ (AI − Human)", "Agreement"]):
            col.markdown(f"**{label}**")
        st.markdown('<hr style="margin:4px 0"/>', unsafe_allow_html=True)

        for dim, cfg in RUBRIC.items():
            gt_val = gt_dim_scores.get(dim, 0)
            ai_val = ai_dim_scores.get(dim, 0)
            delta = ai_val - gt_val
            abs_delta = abs(delta)

            row = st.columns([3, 1, 1, 1.5, 2])
            row[0].write(cfg.display_name)
            row[1].markdown(
                f'<span style="color:{score_color(gt_val)};font-weight:700">{gt_val}</span>',
                unsafe_allow_html=True,
            )
            row[2].markdown(
                f'<span style="color:{score_color(ai_val)};font-weight:700">{ai_val}</span>',
                unsafe_allow_html=True,
            )
            row[3].markdown(_delta_badge(delta), unsafe_allow_html=True)
            row[4].caption(_agreement_label(abs_delta))

        # Overall row
        st.markdown('<hr style="margin:4px 0"/>', unsafe_allow_html=True)
        overall_row = st.columns([3, 1, 1, 1.5, 2])
        overall_delta = ev.overall_score - gt_qa.overall_score
        overall_row[0].markdown("**Overall (weighted)**")
        overall_row[1].markdown(f"**{gt_qa.overall_score:.2f}**")
        overall_row[2].markdown(f"**{ev.overall_score:.2f}**")
        overall_row[3].markdown(_delta_badge(overall_delta), unsafe_allow_html=True)
        overall_row[4].caption(_agreement_label(abs(overall_delta)))

    # ── Radar + dimension detail ──────────────────────────────────────────
    st.markdown("---")
    col_radar, col_dims = st.columns([1, 1])

    with col_radar:
        st.subheader("Radar Chart")
        fig = _build_radar(
            ai_scores=tuple(sorted(ai_dim_scores.items())),
            gt_scores=tuple(sorted(gt_dim_scores.items())) if gt_dim_scores else None,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_dims:
        st.subheader("AI Scores — Evidence & Suggestions")
        for ds in ev.dimension_scores:
            cfg = RUBRIC.get(ds.dimension)
            display = cfg.display_name if cfg else ds.dimension
            gt_badge = ""
            if gt_dim_scores:
                gt_val = gt_dim_scores.get(ds.dimension)
                if gt_val:
                    delta = ds.score - gt_val
                    sign = "+" if delta > 0 else ""
                    gt_badge = f" · GT {gt_val} ({sign}{delta:+d})"

            st.markdown(
                f"**{display}**"
                f'<span style="color:{score_color(ds.score)};font-weight:700"> {ds.score}/5</span>'
                f'<span style="color:#9ca3af;font-size:0.85rem">{gt_badge}</span>',
                unsafe_allow_html=True,
            )
            st.progress(int(ds.score / 5 * 100))

            # Lazy-rendered via expanders
            if ds.evidence:
                with st.expander("Evidence", expanded=False):
                    for q in ds.evidence:
                        st.markdown(f'> "{q}"')
            if ds.suggestions:
                with st.expander("Suggestions", expanded=False):
                    for s in ds.suggestions:
                        st.markdown(f"- {s}")

    # ── Full transcript (lazy) ────────────────────────────────────────────
    if transcript:
        st.markdown("---")
        with st.expander(f"📝 Full Transcript ({len(transcript.transcript)} utterances)", expanded=False):
            for utt in transcript.transcript:
                icon = "🧑‍⚕️" if utt.speaker == "rep" else "🙋"
                st.markdown(f"`{utt.timestamp}` {icon} **{utt.speaker.title()}**: {utt.text}")
