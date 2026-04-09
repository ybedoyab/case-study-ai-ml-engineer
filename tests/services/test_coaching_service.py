"""
Tests for src/services/coaching_service.py

LLM is mocked. Tests verify:
- get_rep_performance() aggregation maths
- weakest/strongest dimension identification
- trend computation (improving / declining / stable)
- generate_coaching_summary() wires LLM and saves to repo
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from src.config import RUBRIC
from src.models.coaching import CoachingSummary
from src.services.coaching_service import CoachingService, _LLMCoachingContent


# ---------------------------------------------------------------------------
# Helper — seed the eval_repo with controlled evaluations
# ---------------------------------------------------------------------------

def _seed_evals(eval_repo, make_evaluation, entries: list[tuple[str, str, dict, datetime]]):
    """entries: (call_id, rep_id, scores_dict, created_at)"""
    for call_id, rep_id, scores, ts in entries:
        ev = make_evaluation(call_id, rep_id, scores, created_at=ts)
        eval_repo.save(ev)


# ---------------------------------------------------------------------------
# Tests: get_rep_performance
# ---------------------------------------------------------------------------

class TestGetRepPerformance:
    def test_returns_none_for_unknown_rep(self, mock_llm, eval_repo, coaching_repo):
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        assert svc.get_rep_performance("NO-SUCH-REP") is None

    def test_call_count_is_correct(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        _seed_evals(eval_repo, make_evaluation, [
            ("C1", "REP-A", {}, datetime.utcnow()),
            ("C2", "REP-A", {}, datetime.utcnow()),
            ("C3", "REP-A", {}, datetime.utcnow()),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-A")
        assert perf.call_count == 3

    def test_avg_overall_score_is_correct(
        self, mock_llm, eval_repo, coaching_repo, make_evaluation
    ):
        from src.utils.scoring import calculate_weighted_score
        scores_all_4 = {dim: 4 for dim in RUBRIC}
        scores_all_2 = {dim: 2 for dim in RUBRIC}
        expected_avg = (calculate_weighted_score(scores_all_4) + calculate_weighted_score(scores_all_2)) / 2
        _seed_evals(eval_repo, make_evaluation, [
            ("C1", "REP-B", scores_all_4, datetime.utcnow()),
            ("C2", "REP-B", scores_all_2, datetime.utcnow()),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-B")
        assert abs(perf.avg_overall_score - expected_avg) < 0.01

    def test_weakest_dimension_identified(
        self, mock_llm, eval_repo, coaching_repo, make_evaluation
    ):
        # Make closing_next_steps consistently score 1 while others score 5
        scores = {dim: 5 for dim in RUBRIC}
        scores["closing_next_steps"] = 1
        _seed_evals(eval_repo, make_evaluation, [
            ("C1", "REP-C", scores, datetime.utcnow()),
            ("C2", "REP-C", scores, datetime.utcnow()),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-C")
        assert "closing_next_steps" in perf.weakest_dimensions

    def test_strongest_dimension_identified(
        self, mock_llm, eval_repo, coaching_repo, make_evaluation
    ):
        scores = {dim: 2 for dim in RUBRIC}
        scores["empathy_tone"] = 5
        _seed_evals(eval_repo, make_evaluation, [
            ("C1", "REP-D", scores, datetime.utcnow()),
            ("C2", "REP-D", scores, datetime.utcnow()),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-D")
        assert "empathy_tone" in perf.strongest_dimensions


class TestTrendComputation:
    def test_improving_trend(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        # 4 evals: newest (indices 0,1) have high scores, older (2,3) have low scores
        base = datetime(2026, 1, 1)
        _seed_evals(eval_repo, make_evaluation, [
            ("C4", "REP-T", {dim: 5 for dim in RUBRIC}, base + timedelta(days=3)),  # newest
            ("C3", "REP-T", {dim: 5 for dim in RUBRIC}, base + timedelta(days=2)),
            ("C2", "REP-T", {dim: 1 for dim in RUBRIC}, base + timedelta(days=1)),
            ("C1", "REP-T", {dim: 1 for dim in RUBRIC}, base),                     # oldest
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-T")
        assert perf.recent_trend == "improving"

    def test_declining_trend(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        base = datetime(2026, 1, 1)
        _seed_evals(eval_repo, make_evaluation, [
            ("C4", "REP-U", {dim: 1 for dim in RUBRIC}, base + timedelta(days=3)),  # newest
            ("C3", "REP-U", {dim: 1 for dim in RUBRIC}, base + timedelta(days=2)),
            ("C2", "REP-U", {dim: 5 for dim in RUBRIC}, base + timedelta(days=1)),
            ("C1", "REP-U", {dim: 5 for dim in RUBRIC}, base),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-U")
        assert perf.recent_trend == "declining"

    def test_stable_trend(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        base = datetime(2026, 1, 1)
        _seed_evals(eval_repo, make_evaluation, [
            ("C4", "REP-V", {dim: 3 for dim in RUBRIC}, base + timedelta(days=3)),
            ("C3", "REP-V", {dim: 3 for dim in RUBRIC}, base + timedelta(days=2)),
            ("C2", "REP-V", {dim: 3 for dim in RUBRIC}, base + timedelta(days=1)),
            ("C1", "REP-V", {dim: 3 for dim in RUBRIC}, base),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-V")
        assert perf.recent_trend == "stable"

    def test_single_eval_is_stable(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        _seed_evals(eval_repo, make_evaluation, [
            ("C1", "REP-W", {dim: 3 for dim in RUBRIC}, datetime.utcnow()),
        ])
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        perf = svc.get_rep_performance("REP-W")
        assert perf.recent_trend == "stable"


class TestGenerateCoachingSummary:
    def _seed_one_eval(self, eval_repo, make_evaluation):
        ev = make_evaluation("C1", "REP-Z", {dim: 3 for dim in RUBRIC})
        eval_repo.save(ev)

    def test_returns_none_for_unknown_rep(self, mock_llm, eval_repo, coaching_repo):
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        assert svc.generate_coaching_summary("NO-REP") is None

    def test_returns_coaching_summary(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        self._seed_one_eval(eval_repo, make_evaluation)
        mock_llm.complete_structured.return_value = _LLMCoachingContent(
            summary="Great job overall.",
            action_items=["Action 1"],
            strengths=["Strength 1"],
            focus_areas=["Focus 1"],
        )
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        result = svc.generate_coaching_summary("REP-Z")
        assert isinstance(result, CoachingSummary)
        assert result.rep_id == "REP-Z"
        assert result.summary == "Great job overall."

    def test_coaching_is_saved_to_repo(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        self._seed_one_eval(eval_repo, make_evaluation)
        mock_llm.complete_structured.return_value = _LLMCoachingContent(
            summary="Saved summary.",
            action_items=[],
            strengths=[],
            focus_areas=[],
        )
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        svc.generate_coaching_summary("REP-Z")
        saved = coaching_repo.get_latest_for_rep("REP-Z")
        assert saved is not None
        assert saved.summary == "Saved summary."

    def test_list_rep_ids(self, mock_llm, eval_repo, coaching_repo, make_evaluation):
        eval_repo.save(make_evaluation("C1", "REP-A", {}))
        eval_repo.save(make_evaluation("C2", "REP-B", {}))
        svc = CoachingService(llm=mock_llm, eval_repo=eval_repo, coaching_repo=coaching_repo)
        ids = svc.list_rep_ids()
        assert "REP-A" in ids
        assert "REP-B" in ids
