"""
Dashboard integration tests using Streamlit's AppTest framework.

Strategy:
- Navigation tests: pure session-state, no service calls needed.
- Evaluation Detail (no call_id): page returns early before any DB access.
- Evaluation Detail (missing eval): monkeypatch _fetch_evaluation → None.
- Evaluations List (with data): monkeypatch _fetch_evaluations + _fetch_gt_map
  so the page renders the table without touching the real DB or LLM.
"""
from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from src.config import RUBRIC

APP_PATH = "src/dashboard/app.py"
TIMEOUT = 15  # seconds — generous for CI


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_app(session: dict | None = None, timeout: int = TIMEOUT) -> AppTest:
    at = AppTest.from_file(APP_PATH, default_timeout=timeout)
    for k, v in (session or {}).items():
        at.session_state[k] = v
    return at


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------

class TestNavigation:
    def test_nav_target_switches_page_before_radio_created(self) -> None:
        """
        _nav_target must be consumed and applied to nav_page before the radio
        widget is instantiated, otherwise Streamlit raises StreamlitAPIException.
        """
        at = _make_app({"_nav_target": "Evaluation Detail"})
        at.run()

        assert not at.exception
        assert "_nav_target" not in at.session_state
        assert at.session_state["nav_page"] == "Evaluation Detail"

    def test_nav_target_absent_after_run(self) -> None:
        at = _make_app({"_nav_target": "Rep Summary"})
        at.run()
        assert "_nav_target" not in at.session_state

    def test_nav_target_honours_all_pages(self) -> None:
        """Every valid page name survives the nav_target → nav_page round-trip."""
        for page_name in ["Evaluation Detail", "Rep Summary"]:
            at = _make_app({"_nav_target": page_name})
            at.run()
            # at.session_state supports key access but not .get()
            assert at.session_state["nav_page"] == page_name, page_name


# ---------------------------------------------------------------------------
# Evaluation Detail page
# ---------------------------------------------------------------------------

class TestEvaluationDetailPage:
    def test_no_call_id_shows_info_no_exception(self) -> None:
        """With no call_id in session state the page renders an info message
        and returns before touching any service."""
        at = _make_app({"nav_page": "Evaluation Detail"})
        at.run()

        assert not at.exception
        # AppTest element bodies are accessed via .value
        assert any("Select a call" in e.value for e in at.info)

    def test_missing_evaluation_shows_warning(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """call_id set but not in DB → warning, no exception."""
        monkeypatch.setattr(
            "src.dashboard.pages.evaluation_detail._fetch_evaluation",
            lambda call_id: None,
        )
        monkeypatch.setattr(
            "src.dashboard.pages.evaluation_detail._fetch_transcript",
            lambda call_id: None,
        )

        at = _make_app({
            "nav_page": "Evaluation Detail",
            "selected_call_id": "NONEXISTENT-000",
        })
        at.run()

        assert not at.exception
        assert any("No evaluation found" in e.value for e in at.warning)

    def test_evaluation_renders_without_gt(
        self, monkeypatch: pytest.MonkeyPatch, make_evaluation
    ) -> None:
        """With a valid evaluation (no ground truth) the detail page renders."""
        ev = make_evaluation("CALL-001", "REP-001", {dim: 4 for dim in RUBRIC})
        ev_dict = ev.model_dump(mode="json")

        monkeypatch.setattr(
            "src.dashboard.pages.evaluation_detail._fetch_evaluation",
            lambda call_id: ev_dict,
        )
        monkeypatch.setattr(
            "src.dashboard.pages.evaluation_detail._fetch_transcript",
            lambda call_id: None,
        )

        at = _make_app({
            "nav_page": "Evaluation Detail",
            "selected_call_id": "CALL-001",
        })
        at.run()

        assert not at.exception
        # The call_id header is rendered as a markdown element
        assert any("CALL-001" in e.value for e in at.markdown)


# ---------------------------------------------------------------------------
# Evaluations List page
# ---------------------------------------------------------------------------

class TestEvaluationsListPage:
    def test_renders_table_when_evaluations_exist(
        self, monkeypatch: pytest.MonkeyPatch, make_evaluation
    ) -> None:
        """With evaluations in the mocked fetch, the table renders without error."""
        ev = make_evaluation("CALL-002", "REP-002", {dim: 4 for dim in RUBRIC})

        monkeypatch.setattr(
            "src.dashboard.pages.evaluations_list._fetch_evaluations",
            lambda: [ev.model_dump(mode="json")],
        )
        monkeypatch.setattr(
            "src.dashboard.pages.evaluations_list._fetch_gt_map",
            lambda: {},
        )

        at = _make_app({"nav_page": "All Evaluations"})
        at.run()

        assert not at.exception

    def test_renders_gt_comparison_columns_when_gt_present(
        self, monkeypatch: pytest.MonkeyPatch, make_evaluation
    ) -> None:
        """GT Score and Δ columns appear when gt_map has the call_id."""
        ev = make_evaluation("CALL-003", "REP-003", {dim: 4 for dim in RUBRIC})
        ev_dict = ev.model_dump(mode="json")

        monkeypatch.setattr(
            "src.dashboard.pages.evaluations_list._fetch_evaluations",
            lambda: [ev_dict],
        )
        # Provide a GT score for this call → triggers has_any_gt = True
        monkeypatch.setattr(
            "src.dashboard.pages.evaluations_list._fetch_gt_map",
            lambda: {"CALL-003": 3.8},
        )

        at = _make_app({"nav_page": "All Evaluations"})
        at.run()

        assert not at.exception
        # GT column header is rendered via st.markdown("**GT Score**")
        rendered = " ".join(e.value for e in at.markdown)
        assert "GT Score" in rendered or "Δ" in rendered

    def test_pagination_controls_present(
        self, monkeypatch: pytest.MonkeyPatch, make_evaluation
    ) -> None:
        """Pagination buttons are rendered when at least one evaluation exists."""
        ev = make_evaluation("CALL-004", "REP-004", {dim: 3 for dim in RUBRIC})

        monkeypatch.setattr(
            "src.dashboard.pages.evaluations_list._fetch_evaluations",
            lambda: [ev.model_dump(mode="json")],
        )
        monkeypatch.setattr(
            "src.dashboard.pages.evaluations_list._fetch_gt_map",
            lambda: {},
        )

        at = _make_app({"nav_page": "All Evaluations"})
        at.run()

        assert not at.exception
        button_labels = [b.label for b in at.button]
        assert any("Prev" in lbl for lbl in button_labels)
        assert any("Next" in lbl for lbl in button_labels)
