"""Tests for src/llm/prompts/coaching_prompt.py"""
from __future__ import annotations

from src.config import RUBRIC
from src.llm.prompts.coaching_prompt import (
    build_coaching_system_prompt,
    build_coaching_user_prompt,
)
from src.models.coaching import RepPerformance


def _make_performance(rep_id: str = "REP-0042") -> RepPerformance:
    return RepPerformance(
        rep_id=rep_id,
        call_count=5,
        avg_overall_score=3.4,
        avg_dimension_scores={dim: 3.4 for dim in RUBRIC},
        weakest_dimensions=["closing_next_steps", "protocol_adherence"],
        strongest_dimensions=["empathy_tone", "greeting_identity_verification"],
        recent_trend="improving",
    )


class TestBuildCoachingSystemPrompt:
    def test_is_non_empty(self):
        prompt = build_coaching_system_prompt()
        assert isinstance(prompt, str) and len(prompt) > 50

    def test_mentions_coaching_role(self):
        prompt = build_coaching_system_prompt()
        assert "coach" in prompt.lower()


class TestBuildCoachingUserPrompt:
    def test_contains_rep_id(self):
        perf = _make_performance("REP-9999")
        prompt = build_coaching_user_prompt(perf, [])
        assert "REP-9999" in prompt

    def test_contains_call_count(self):
        perf = _make_performance()
        prompt = build_coaching_user_prompt(perf, [])
        assert "5" in prompt

    def test_contains_avg_overall_score(self):
        perf = _make_performance()
        prompt = build_coaching_user_prompt(perf, [])
        assert "3.40" in prompt

    def test_contains_dimension_display_names(self):
        perf = _make_performance()
        prompt = build_coaching_user_prompt(perf, [])
        for dim_cfg in RUBRIC.values():
            assert dim_cfg.display_name in prompt

    def test_call_summaries_included(self):
        perf = _make_performance()
        summaries = ["Call TWH-001 (billing_inquiry): 3.5/5 — Good call"]
        prompt = build_coaching_user_prompt(perf, summaries)
        assert "TWH-001" in prompt

    def test_trend_included(self):
        perf = _make_performance()
        prompt = build_coaching_user_prompt(perf, [])
        assert "improving" in prompt
