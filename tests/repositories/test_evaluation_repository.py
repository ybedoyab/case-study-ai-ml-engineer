"""Tests for src/repositories/evaluation_repository.py"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from src.models.evaluation import QAEvaluation


class TestEvaluationRepositorySave:
    def test_save_and_retrieve(self, eval_repo, sample_evaluation):
        eval_repo.save(sample_evaluation)
        result = eval_repo.get_by_id("TEST-001")
        assert result is not None
        assert result.call_id == "TEST-001"
        assert result.rep_id == "REP-0042"

    def test_save_preserves_overall_score(self, eval_repo, sample_evaluation):
        eval_repo.save(sample_evaluation)
        result = eval_repo.get_by_id("TEST-001")
        assert result.overall_score == sample_evaluation.overall_score

    def test_save_preserves_dimension_scores(self, eval_repo, sample_evaluation):
        eval_repo.save(sample_evaluation)
        result = eval_repo.get_by_id("TEST-001")
        original = {d.dimension: d.score for d in sample_evaluation.dimension_scores}
        retrieved = {d.dimension: d.score for d in result.dimension_scores}
        assert original == retrieved

    def test_save_preserves_evidence(self, eval_repo, sample_evaluation):
        eval_repo.save(sample_evaluation)
        result = eval_repo.get_by_id("TEST-001")
        original_ev = sample_evaluation.dimension_scores[0].evidence
        retrieved_ev = result.dimension_scores[0].evidence
        assert original_ev == retrieved_ev

    def test_upsert_overwrites_existing(self, eval_repo, sample_evaluation, make_evaluation):
        eval_repo.save(sample_evaluation)
        # Save again with different score
        updated = make_evaluation("TEST-001", "REP-0042", {"empathy_tone": 5})
        updated_score = updated.overall_score
        eval_repo.save(updated)
        result = eval_repo.get_by_id("TEST-001")
        assert result.overall_score == updated_score


class TestEvaluationRepositoryRead:
    def test_get_by_id_returns_none_for_missing(self, eval_repo):
        assert eval_repo.get_by_id("DOES-NOT-EXIST") is None

    def test_list_all_returns_empty_when_no_evaluations(self, eval_repo):
        assert eval_repo.list_all() == []

    def test_list_all_returns_all_saved(self, eval_repo, make_evaluation):
        eval_repo.save(make_evaluation("CALL-1", "REP-A", {}))
        eval_repo.save(make_evaluation("CALL-2", "REP-B", {}))
        assert len(eval_repo.list_all()) == 2

    def test_list_all_newest_first(self, eval_repo, make_evaluation):
        older = make_evaluation("CALL-OLD", "REP-A", {}, created_at=datetime(2026, 1, 1))
        newer = make_evaluation("CALL-NEW", "REP-A", {}, created_at=datetime(2026, 6, 1))
        eval_repo.save(older)
        eval_repo.save(newer)
        result = eval_repo.list_all()
        assert result[0].call_id == "CALL-NEW"
        assert result[1].call_id == "CALL-OLD"

    def test_list_by_rep_filters_correctly(self, eval_repo, make_evaluation):
        eval_repo.save(make_evaluation("CALL-1", "REP-A", {}))
        eval_repo.save(make_evaluation("CALL-2", "REP-A", {}))
        eval_repo.save(make_evaluation("CALL-3", "REP-B", {}))
        result = eval_repo.list_by_rep("REP-A")
        assert len(result) == 2
        assert all(e.rep_id == "REP-A" for e in result)

    def test_list_by_rep_returns_empty_for_unknown_rep(self, eval_repo):
        assert eval_repo.list_by_rep("UNKNOWN") == []

    def test_list_rep_ids_returns_sorted_unique(self, eval_repo, make_evaluation):
        eval_repo.save(make_evaluation("C1", "REP-C", {}))
        eval_repo.save(make_evaluation("C2", "REP-A", {}))
        eval_repo.save(make_evaluation("C3", "REP-A", {}))  # duplicate
        eval_repo.save(make_evaluation("C4", "REP-B", {}))
        ids = eval_repo.list_rep_ids()
        assert ids == ["REP-A", "REP-B", "REP-C"]
