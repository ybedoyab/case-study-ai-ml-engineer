"""Tests for src/llm/prompts/generation_prompt.py"""
from __future__ import annotations

import pytest

from src.config import CALL_TYPE_PROTOCOLS
from src.llm.prompts.generation_prompt import (
    build_generation_system_prompt,
    build_generation_user_prompt,
)


class TestBuildGenerationSystemPrompt:
    def test_is_non_empty(self):
        prompt = build_generation_system_prompt()
        assert isinstance(prompt, str) and len(prompt) > 50

    def test_mentions_transcript(self):
        prompt = build_generation_system_prompt()
        assert "transcript" in prompt.lower()


class TestBuildGenerationUserPrompt:
    @pytest.mark.parametrize("call_type", list(CALL_TYPE_PROTOCOLS.keys()))
    def test_contains_call_type(self, call_type):
        prompt = build_generation_user_prompt(call_type, "some scenario", "good", "REP-X")
        assert call_type.replace("_", " ").title() in prompt

    def test_contains_rep_id(self):
        prompt = build_generation_user_prompt(
            "billing_inquiry", "Patient upset about bill", "poor", "REP-0042"
        )
        assert "REP-0042" in prompt

    def test_contains_quality_level(self):
        prompt = build_generation_user_prompt(
            "appointment_scheduling", "Routine follow-up", "excellent", "REP-X"
        )
        assert "excellent" in prompt

    def test_contains_scenario(self):
        prompt = build_generation_user_prompt(
            "prescription_refill", "Unique scenario text", "average", "REP-X"
        )
        assert "Unique scenario text" in prompt

    def test_contains_protocol_steps(self):
        call_type = "clinical_triage"
        prompt = build_generation_user_prompt(call_type, "scenario", "critical_failure", "REP-X")
        protocol = CALL_TYPE_PROTOCOLS[call_type]
        assert any(step[:20] in prompt for step in protocol)

    @pytest.mark.parametrize("quality", ["excellent", "good", "average", "poor", "critical_failure"])
    def test_all_quality_levels_produce_non_empty_prompt(self, quality):
        prompt = build_generation_user_prompt("billing_inquiry", "scenario", quality, "REP-X")
        assert len(prompt) > 100
