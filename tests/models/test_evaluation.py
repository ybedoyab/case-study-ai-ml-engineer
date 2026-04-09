"""Tests for src/models/evaluation.py"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models.evaluation import DimensionScore, QAEvaluation


class TestDimensionScore:
    def test_valid_score(self):
        ds = DimensionScore(dimension="empathy_tone", score=4)
        assert ds.score == 4
        assert ds.evidence == []
        assert ds.suggestions == []

    def test_score_below_min_raises(self):
        with pytest.raises(ValidationError):
            DimensionScore(dimension="empathy_tone", score=0)

    def test_score_above_max_raises(self):
        with pytest.raises(ValidationError):
            DimensionScore(dimension="empathy_tone", score=6)

    def test_evidence_and_suggestions_stored(self):
        ds = DimensionScore(
            dimension="accuracy_completeness",
            score=3,
            evidence=["Rep gave correct info"],
            suggestions=["Could be more thorough"],
        )
        assert len(ds.evidence) == 1
        assert len(ds.suggestions) == 1


class TestQAEvaluation:
    def test_scores_dict_returns_all_dimensions(self, sample_evaluation):
        d = sample_evaluation.scores_dict()
        assert set(d.keys()) == {
            "greeting_identity_verification",
            "empathy_tone",
            "accuracy_completeness",
            "protocol_adherence",
            "closing_next_steps",
        }

    def test_scores_dict_values_match_dimension_scores(self, sample_evaluation):
        d = sample_evaluation.scores_dict()
        for ds in sample_evaluation.dimension_scores:
            assert d[ds.dimension] == ds.score

    def test_get_dimension_returns_correct(self, sample_evaluation):
        ds = sample_evaluation.get_dimension("empathy_tone")
        assert ds is not None
        assert ds.dimension == "empathy_tone"
        assert ds.score == 4

    def test_get_dimension_returns_none_for_missing(self, sample_evaluation):
        assert sample_evaluation.get_dimension("nonexistent_dim") is None

    def test_overall_score_stored_as_float(self, sample_evaluation):
        assert isinstance(sample_evaluation.overall_score, float)
