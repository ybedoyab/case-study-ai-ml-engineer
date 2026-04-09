"""Tests for src/repositories/coaching_repository.py"""
from __future__ import annotations

from datetime import datetime, timedelta


class TestCoachingRepositorySave:
    def test_save_and_retrieve_latest(self, coaching_repo, sample_coaching_summary):
        coaching_repo.save(sample_coaching_summary)
        result = coaching_repo.get_latest_for_rep("REP-0042")
        assert result is not None
        assert result.rep_id == "REP-0042"
        assert result.summary == sample_coaching_summary.summary

    def test_save_preserves_action_items(self, coaching_repo, sample_coaching_summary):
        coaching_repo.save(sample_coaching_summary)
        result = coaching_repo.get_latest_for_rep("REP-0042")
        assert result.action_items == sample_coaching_summary.action_items

    def test_save_preserves_strengths(self, coaching_repo, sample_coaching_summary):
        coaching_repo.save(sample_coaching_summary)
        result = coaching_repo.get_latest_for_rep("REP-0042")
        assert result.strengths == sample_coaching_summary.strengths


class TestCoachingRepositoryRead:
    def test_get_latest_returns_none_for_unknown_rep(self, coaching_repo):
        assert coaching_repo.get_latest_for_rep("UNKNOWN") is None

    def test_get_latest_returns_most_recent(self, coaching_repo, sample_coaching_summary):
        from src.models.coaching import CoachingSummary
        older = CoachingSummary(
            rep_id="REP-0042",
            summary="Older summary",
            action_items=[],
            strengths=[],
            focus_areas=[],
            generated_at=datetime(2026, 1, 1),
        )
        newer = CoachingSummary(
            rep_id="REP-0042",
            summary="Newer summary",
            action_items=[],
            strengths=[],
            focus_areas=[],
            generated_at=datetime(2026, 6, 1),
        )
        coaching_repo.save(older)
        coaching_repo.save(newer)
        result = coaching_repo.get_latest_for_rep("REP-0042")
        assert result.summary == "Newer summary"

    def test_list_by_rep_filters_correctly(self, coaching_repo, sample_coaching_summary):
        from src.models.coaching import CoachingSummary
        other = CoachingSummary(
            rep_id="REP-OTHER",
            summary="Other",
            action_items=[],
            strengths=[],
            focus_areas=[],
        )
        coaching_repo.save(sample_coaching_summary)
        coaching_repo.save(other)
        result = coaching_repo.list_by_rep("REP-0042")
        assert len(result) == 1
        assert result[0].rep_id == "REP-0042"

    def test_list_all_returns_all_entries(self, coaching_repo, sample_coaching_summary):
        coaching_repo.save(sample_coaching_summary)
        coaching_repo.save(sample_coaching_summary)  # same rep, second entry
        assert len(coaching_repo.list_all()) == 2
