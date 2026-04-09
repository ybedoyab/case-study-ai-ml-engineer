"""Tests for src/models/coaching.py"""
from __future__ import annotations

from datetime import datetime

from src.models.coaching import CoachingSummary, RepPerformance


class TestRepPerformance:
    def test_instantiation(self):
        perf = RepPerformance(
            rep_id="REP-0042",
            call_count=10,
            avg_overall_score=3.8,
            avg_dimension_scores={"empathy_tone": 4.0},
            weakest_dimensions=["closing_next_steps"],
            strongest_dimensions=["empathy_tone"],
            recent_trend="improving",
        )
        assert perf.rep_id == "REP-0042"
        assert perf.recent_trend == "improving"

    def test_trend_values(self):
        for trend in ("improving", "declining", "stable"):
            perf = RepPerformance(
                rep_id="X",
                call_count=1,
                avg_overall_score=3.0,
                avg_dimension_scores={},
                weakest_dimensions=[],
                strongest_dimensions=[],
                recent_trend=trend,
            )
            assert perf.recent_trend == trend


class TestCoachingSummary:
    def test_instantiation(self, sample_coaching_summary):
        assert sample_coaching_summary.rep_id == "REP-0042"
        assert len(sample_coaching_summary.action_items) == 2
        assert len(sample_coaching_summary.strengths) == 2
        assert len(sample_coaching_summary.focus_areas) == 1

    def test_generated_at_defaults_to_now(self):
        before = datetime.utcnow()
        s = CoachingSummary(
            rep_id="REP-X",
            summary="Test",
            action_items=[],
            strengths=[],
            focus_areas=[],
        )
        after = datetime.utcnow()
        assert before <= s.generated_at <= after
