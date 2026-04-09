"""Tests for src/utils/scoring.py"""
from __future__ import annotations

import pytest

from src.config import RUBRIC
from src.utils.scoring import calculate_weighted_score, score_color, score_label


_ALL_DIMS = list(RUBRIC.keys())


class TestCalculateWeightedScore:
    def test_all_fives_returns_five(self):
        scores = {dim: 5 for dim in _ALL_DIMS}
        assert calculate_weighted_score(scores) == 5.0

    def test_all_ones_returns_one(self):
        scores = {dim: 1 for dim in _ALL_DIMS}
        assert calculate_weighted_score(scores) == 1.0

    def test_all_threes_returns_three(self):
        scores = {dim: 3 for dim in _ALL_DIMS}
        assert calculate_weighted_score(scores) == 3.0

    def test_mixed_scores_matches_manual_calculation(self):
        # greeting=5(0.15), empathy=4(0.20), accuracy=3(0.25), protocol=2(0.25), closing=1(0.15)
        # = 0.75 + 0.80 + 0.75 + 0.50 + 0.15 = 2.95
        scores = {
            "greeting_identity_verification": 5,
            "empathy_tone": 4,
            "accuracy_completeness": 3,
            "protocol_adherence": 2,
            "closing_next_steps": 1,
        }
        assert calculate_weighted_score(scores) == 2.95

    def test_result_rounded_to_two_decimals(self):
        scores = {dim: 3 for dim in _ALL_DIMS}
        result = calculate_weighted_score(scores)
        assert result == round(result, 2)

    def test_missing_dimensions_are_skipped(self):
        # Only empathy_tone provided; other dims are silently skipped
        partial = {"empathy_tone": 4}
        result = calculate_weighted_score(partial)
        assert result == round(4 * 0.20, 2)

    def test_score_is_within_valid_range(self):
        for score_val in range(1, 6):
            scores = {dim: score_val for dim in _ALL_DIMS}
            result = calculate_weighted_score(scores)
            assert 1.0 <= result <= 5.0


class TestScoreLabel:
    @pytest.mark.parametrize("score,expected", [
        (5.0, "Excellent"),
        (4.5, "Excellent"),
        (4.4, "Good"),
        (3.5, "Good"),
        (3.4, "Needs Improvement"),
        (2.5, "Needs Improvement"),
        (2.4, "Poor"),
        (1.0, "Poor"),
    ])
    def test_label_boundaries(self, score, expected):
        assert score_label(score) == expected


class TestScoreColor:
    def test_returns_hex_string(self):
        for score in (1.0, 2.5, 3.5, 4.5, 5.0):
            color = score_color(score)
            assert color.startswith("#"), f"Expected hex color for score {score}, got {color}"
            assert len(color) == 7

    @pytest.mark.parametrize("score,expected", [
        (4.5, "#22c55e"),  # green — excellent
        (4.0, "#84cc16"),  # lime  — good
        (3.0, "#f59e0b"),  # amber — needs improvement
        (1.5, "#ef4444"),  # red   — poor
    ])
    def test_specific_color_mapping(self, score, expected):
        assert score_color(score) == expected
