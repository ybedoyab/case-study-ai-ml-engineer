"""Tests for src/config.py — rubric integrity and constant validation."""
from __future__ import annotations

import pytest

from src.config import (
    ANTHROPIC_API_KEY,
    CALL_TYPE_PROTOCOLS,
    MODEL,
    RUBRIC,
    SCORE_MAX,
    SCORE_MIN,
)


class TestRubric:
    def test_rubric_has_five_dimensions(self):
        assert len(RUBRIC) == 5

    def test_weights_sum_to_one(self):
        total = sum(dim.weight for dim in RUBRIC.values())
        assert abs(total - 1.0) < 1e-9, f"Rubric weights sum to {total}, expected 1.0"

    def test_all_weights_are_positive(self):
        for key, dim in RUBRIC.items():
            assert dim.weight > 0, f"{key} has non-positive weight {dim.weight}"

    def test_all_dimensions_have_display_name(self):
        for key, dim in RUBRIC.items():
            assert dim.display_name, f"{key} missing display_name"

    def test_all_dimensions_have_description(self):
        for key, dim in RUBRIC.items():
            assert dim.description, f"{key} missing description"

    def test_expected_dimension_keys_present(self):
        expected = {
            "greeting_identity_verification",
            "empathy_tone",
            "accuracy_completeness",
            "protocol_adherence",
            "closing_next_steps",
        }
        assert set(RUBRIC.keys()) == expected


class TestCallTypeProtocols:
    def test_all_five_call_types_present(self):
        expected = {
            "appointment_scheduling",
            "insurance_verification",
            "billing_inquiry",
            "prescription_refill",
            "clinical_triage",
        }
        assert set(CALL_TYPE_PROTOCOLS.keys()) == expected

    def test_each_call_type_has_at_least_three_steps(self):
        for call_type, steps in CALL_TYPE_PROTOCOLS.items():
            assert len(steps) >= 3, f"{call_type} has only {len(steps)} steps"

    def test_clinical_triage_mentions_escalation(self):
        """Critical safety requirement: triage protocol must include escalation step."""
        steps = " ".join(CALL_TYPE_PROTOCOLS["clinical_triage"]).upper()
        assert "ESCALATE" in steps


class TestConstants:
    def test_model_is_set(self):
        assert MODEL and isinstance(MODEL, str)

    def test_score_range(self):
        assert SCORE_MIN == 1
        assert SCORE_MAX == 5
        assert SCORE_MIN < SCORE_MAX
