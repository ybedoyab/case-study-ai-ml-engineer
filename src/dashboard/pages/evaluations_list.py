"""
Evaluations List page.

Performance techniques applied:
- Auto-evaluates seed transcripts on first load — no manual action required.
- @st.cache_data(ttl=CACHE_TTL_SECONDS): memoises DB reads; cache is shared
  across all browser sessions in the same process.
- _fetch_transcript_gt_map returns a lightweight dict keyed by call_id so
  only one transcript pass is needed to enrich the whole table.
- Pagination: only PAGE_SIZE rows are rendered per render cycle.
"""
from __future__ import annotations

import streamlit as st

from src.config import CACHE_TTL_SECONDS, PAGE_SIZE
from src.dashboard.state import get_db, get_eval_repo, get_qa_service, get_transcript_repo
from src.models.evaluation import QAEvaluation
from src.utils.logger import get_logger
from src.utils.scoring import score_color, score_label

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Cached data fetches
# ---------------------------------------------------------------------------

@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_evaluations() -> list[dict]:
    return [e.model_dump(mode="json") for e in get_eval_repo().list_all()]


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_gt_map() -> dict[str, float]:
    """
    Returns {call_id: gt_overall_score} for every transcript that carries
    ground-truth QA data. Cheap single pass over the in-memory transcript cache.
    """
    return {
        t.call_id: t.ground_truth_qa.overall_score
        for t in get_transcript_repo().list_all()
        if t.ground_truth_qa is not None
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _delta_color(delta: float) -> str:
    """Color for the Δ (AI − GT) column: green close, amber notable, red large."""
    abs_d = abs(delta)
    if abs_d <= 0.3:
        return "#22c55e"
    if abs_d <= 0.8:
        return "#f59e0b"
    return "#ef4444"


def _delta_label(delta: float) -> str:
    sign = "+" if delta > 0 else ""
    return f"{sign}{delta:.2f}"


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

def render() -> None:
    st.title("📋 All Evaluations")

    # ── Deferred rerun flag ───────────────────────────────────────────────
    # Button handlers set this flag then fall through to the bottom of render
    # where st.rerun() is called at the top level, outside all context managers.
    # This avoids st.rerun() being swallowed when raised inside expander/column
    # nesting.
    if st.session_state.get("_trigger_rerun"):
        del st.session_state["_trigger_rerun"]
        st.cache_data.clear()
        st.rerun()

    # ── Auto-evaluate seed data on first run ──────────────────────────────
    # Fetches from cache; if empty, runs evaluation immediately so the user
    # never needs to click anything to get started.
    raw = _fetch_evaluations()
    if not raw:
        with st.spinner("First run: evaluating seed transcripts with Claude…"):
            qa_svc = get_qa_service()
            transcripts = get_transcript_repo().list_all()
            qa_svc.evaluate_batch(transcripts)
        logger.info("First-run auto-evaluation complete")
        st.cache_data.clear()
        st.rerun()

    evals = [QAEvaluation(**r) for r in raw]
    gt_map = _fetch_gt_map()  # {call_id: gt_overall_score}
    has_any_gt = any(ev.call_id in gt_map for ev in evals)

    # ── Filters ───────────────────────────────────────────────────────────
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        rep_options = ["All"] + sorted({e.rep_id for e in evals})
        rep_filter = st.selectbox("Rep ID", rep_options, key="list_rep_filter")
    with col_b:
        type_options = ["All"] + sorted({e.call_type for e in evals})
        type_filter = st.selectbox("Call Type", type_options, key="list_type_filter")
    with col_c:
        min_score = st.slider("Min Overall Score", 0.0, 5.0, 0.0, 0.1, key="list_min_score")

    filtered = [
        e for e in evals
        if (rep_filter == "All" or e.rep_id == rep_filter)
        and (type_filter == "All" or e.call_type == type_filter)
        and e.overall_score >= min_score
    ]

    st.caption(f"Showing {len(filtered)} of {len(evals)} evaluations")
    st.markdown("---")

    # ── Pagination ────────────────────────────────────────────────────────
    total_pages = max(1, (len(filtered) + PAGE_SIZE - 1) // PAGE_SIZE)
    if "list_page" not in st.session_state:
        st.session_state.list_page = 1
    st.session_state.list_page = min(st.session_state.list_page, total_pages)

    page_start = (st.session_state.list_page - 1) * PAGE_SIZE
    page_items = filtered[page_start : page_start + PAGE_SIZE]

    # ── Table headers ─────────────────────────────────────────────────────
    # GT Score and Δ columns only appear when at least one call has GT data.
    if has_any_gt:
        col_widths = [1.8, 1.8, 1.2, 1.1, 1.1, 1.1, 0.8]
        headers = ["Call ID", "Call Type", "Rep ID", "AI Score", "GT Score", "Δ (AI−GT)", ""]
    else:
        col_widths = [2, 2, 1.5, 1.5, 1.5, 1]
        headers = ["Call ID", "Call Type", "Rep ID", "AI Score", "Label", ""]

    header_cols = st.columns(col_widths)
    for col, label in zip(header_cols, headers):
        col.markdown(f"**{label}**")
    st.markdown('<hr style="margin:4px 0"/>', unsafe_allow_html=True)

    # ── Table rows ────────────────────────────────────────────────────────
    for ev in page_items:
        row = st.columns(col_widths)
        row[0].write(ev.call_id)
        row[1].write(ev.call_type.replace("_", " ").title())
        row[2].write(ev.rep_id)

        ai_color = score_color(ev.overall_score)
        row[3].markdown(
            f'<span style="color:{ai_color};font-weight:700">{ev.overall_score:.2f}</span>',
            unsafe_allow_html=True,
        )

        if has_any_gt:
            gt_val = gt_map.get(ev.call_id)
            if gt_val is not None:
                gt_color = score_color(gt_val)
                row[4].markdown(
                    f'<span style="color:{gt_color};font-weight:700">{gt_val:.2f}</span>',
                    unsafe_allow_html=True,
                )
                delta = ev.overall_score - gt_val
                d_color = _delta_color(delta)
                row[5].markdown(
                    f'<span style="color:{d_color};font-weight:600">{_delta_label(delta)}</span>',
                    unsafe_allow_html=True,
                )
            else:
                row[4].caption("—")
                row[5].caption("—")
        else:
            row[4].write(score_label(ev.overall_score))

        if row[-1].button("View", key=f"view_{ev.call_id}"):
            st.session_state.selected_call_id = ev.call_id
            st.session_state["_nav_target"] = "Evaluation Detail"
            st.rerun()

    # ── Pagination controls ───────────────────────────────────────────────
    st.markdown("---")
    pc1, pc2, pc3 = st.columns([1, 2, 1])
    with pc1:
        if st.button("← Prev", disabled=st.session_state.list_page <= 1):
            st.session_state.list_page -= 1
            st.rerun()
    with pc2:
        st.markdown(
            f"<div style='text-align:center'>"
            f"Page {st.session_state.list_page} / {total_pages}"
            f"</div>",
            unsafe_allow_html=True,
        )
    with pc3:
        if st.button("Next →", disabled=st.session_state.list_page >= total_pages):
            st.session_state.list_page += 1
            st.rerun()

    # ── Secondary: re-evaluate or generate synthetic ──────────────────────
    st.markdown("---")
    with st.expander("⚙️ Advanced: Re-evaluate or Generate Synthetic Data", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Re-evaluate Seed Transcripts", use_container_width=True):
                db = get_db()
                # Step 1: wipe evaluations (use cached connection to avoid lock)
                db["evaluations"].delete_where()
                logger.info("Cleared evaluations table — starting re-evaluation")
                # Step 2: re-evaluate
                with st.spinner("Re-evaluating seed transcripts…"):
                    transcripts = get_transcript_repo().list_all()
                    get_qa_service().evaluate_batch(transcripts)
                logger.info("Re-evaluation complete — clearing downstream coaching summaries")
                # Step 3: clear coaching summaries (downstream pipeline artifact)
                db["coaching_summaries"].delete_where()
                st.session_state["_trigger_rerun"] = True
        with col2:
            count = st.number_input("Synthetic transcripts", 5, 30, 15, step=5)
            if st.button("Generate + Evaluate Synthetic Data", use_container_width=True):
                from src.dashboard.state import get_data_service
                with st.spinner(f"Generating {count} transcripts and evaluating…"):
                    synthetic = get_data_service().generate(count=int(count))
                    get_qa_service().evaluate_batch(synthetic)
                logger.info("Synthetic generation complete: %d transcripts", len(synthetic))
                st.session_state["_trigger_rerun"] = True
