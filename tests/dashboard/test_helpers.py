"""
Unit tests for pure helper functions in the dashboard pages.
No Streamlit runtime, DB, or LLM calls required.
"""
from __future__ import annotations

import pytest
import plotly.graph_objects as go

from src.dashboard.pages.evaluations_list import _delta_color, _delta_label
from src.dashboard.pages.evaluation_detail import (
    _agreement_label,
    _build_radar,
    _delta_badge,
)


# ---------------------------------------------------------------------------
# evaluations_list helpers
# ---------------------------------------------------------------------------

class TestDeltaColor:
    """Green ≤0.3, amber ≤0.8, red >0.8 — absolute value of delta."""

    @pytest.mark.parametrize("delta,expected", [
        (0.0,  "#22c55e"),
        (0.3,  "#22c55e"),
        (-0.3, "#22c55e"),
        (0.31, "#f59e0b"),
        (0.8,  "#f59e0b"),
        (-0.8, "#f59e0b"),
        (0.81, "#ef4444"),
        (5.0,  "#ef4444"),
    ])
    def test_color_thresholds(self, delta: float, expected: str) -> None:
        assert _delta_color(delta) == expected


class TestDeltaLabel:
    def test_positive_has_plus_sign(self) -> None:
        assert _delta_label(0.5).startswith("+")

    def test_negative_has_no_plus_sign(self) -> None:
        assert not _delta_label(-0.5).startswith("+")

    def test_zero_has_no_plus_sign(self) -> None:
        assert not _delta_label(0.0).startswith("+")

    def test_two_decimal_places(self) -> None:
        assert _delta_label(1.0)  == "+1.00"
        assert _delta_label(-0.5) == "-0.50"

    def test_negative_value_format(self) -> None:
        assert _delta_label(-1.234) == "-1.23"


# ---------------------------------------------------------------------------
# evaluation_detail helpers
# ---------------------------------------------------------------------------

class TestDeltaBadge:
    @pytest.mark.parametrize("delta,color", [
        (0.0,  "#22c55e"),
        (0.3,  "#22c55e"),
        (0.31, "#f59e0b"),
        (1.0,  "#f59e0b"),
        (1.01, "#ef4444"),
        (-1.5, "#ef4444"),
    ])
    def test_color_in_badge_html(self, delta: float, color: str) -> None:
        assert color in _delta_badge(delta)

    def test_positive_badge_contains_plus(self) -> None:
        assert "+" in _delta_badge(0.5)

    def test_negative_badge_contains_minus(self) -> None:
        assert "-" in _delta_badge(-0.5)

    def test_returns_html_span(self) -> None:
        assert "<span" in _delta_badge(1.0)

    def test_exact_zero_shows_green(self) -> None:
        assert "#22c55e" in _delta_badge(0.0)


class TestAgreementLabel:
    @pytest.mark.parametrize("abs_delta,expected", [
        (0,   "Exact match"),
        (0.5, "Within ±1"),
        (1,   "Within ±1"),
        (1.5, "Off by 2"),
        (2,   "Off by 2"),
        (2.1, "Large gap"),
        (4,   "Large gap"),
    ])
    def test_labels(self, abs_delta: float, expected: str) -> None:
        assert _agreement_label(abs_delta) == expected


class TestBuildRadar:
    def test_ai_only_produces_one_trace(self) -> None:
        ai = tuple(sorted({"empathy_tone": 4, "protocol_adherence": 5}.items()))
        fig = _build_radar(ai_scores=ai, gt_scores=None)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1

    def test_ai_and_gt_produce_two_traces(self) -> None:
        ai = tuple(sorted({"empathy_tone": 4, "protocol_adherence": 5}.items()))
        gt = tuple(sorted({"empathy_tone": 3, "protocol_adherence": 4}.items()))
        fig = _build_radar(ai_scores=ai, gt_scores=gt)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2

    def test_trace_names(self) -> None:
        ai = tuple(sorted({"empathy_tone": 4}.items()))
        gt = tuple(sorted({"empathy_tone": 3}.items()))
        fig = _build_radar(ai_scores=ai, gt_scores=gt)
        names = {trace.name for trace in fig.data}
        assert "AI Score" in names
        assert "Human Reviewer" in names

    def test_radial_axis_range_is_0_to_5(self) -> None:
        ai = tuple(sorted({"empathy_tone": 4}.items()))
        fig = _build_radar(ai_scores=ai, gt_scores=None)
        # Plotly returns a tuple, not a list
        assert tuple(fig.layout.polar.radialaxis.range) == (0, 5)

    def test_empty_scores_do_not_raise(self) -> None:
        fig = _build_radar(ai_scores=(), gt_scores=None)
        assert isinstance(fig, go.Figure)
