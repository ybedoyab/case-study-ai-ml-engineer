"""Tests for src/llm/prompts/qa_prompt.py"""
from __future__ import annotations

from src.config import RUBRIC, CALL_TYPE_PROTOCOLS
from src.llm.prompts.qa_prompt import build_qa_system_prompt, build_qa_user_prompt


class TestBuildQaSystemPrompt:
    def test_contains_all_dimension_display_names(self):
        prompt = build_qa_system_prompt()
        for dim_cfg in RUBRIC.values():
            assert dim_cfg.display_name in prompt, (
                f"System prompt missing dimension: {dim_cfg.display_name}"
            )

    def test_contains_scoring_scale_reference(self):
        prompt = build_qa_system_prompt()
        assert "1" in prompt and "5" in prompt

    def test_mentions_clinical_triage_escalation(self):
        prompt = build_qa_system_prompt()
        assert "clinical_triage" in prompt or "triage" in prompt.lower()

    def test_is_non_empty_string(self):
        prompt = build_qa_system_prompt()
        assert isinstance(prompt, str) and len(prompt) > 100


class TestBuildQaUserPrompt:
    def test_contains_call_id(self, sample_transcript):
        prompt = build_qa_user_prompt(sample_transcript)
        assert sample_transcript.call_id in prompt

    def test_contains_rep_id(self, sample_transcript):
        prompt = build_qa_user_prompt(sample_transcript)
        assert sample_transcript.rep_id in prompt

    def test_contains_call_type_title(self, sample_transcript):
        prompt = build_qa_user_prompt(sample_transcript)
        # appointment_scheduling → "Appointment Scheduling"
        assert "Appointment Scheduling" in prompt

    def test_contains_protocol_steps(self, sample_transcript):
        prompt = build_qa_user_prompt(sample_transcript)
        protocol = CALL_TYPE_PROTOCOLS["appointment_scheduling"]
        # At least one protocol step should appear in the prompt
        assert any(step in prompt for step in protocol)

    def test_contains_utterance_text(self, sample_transcript):
        prompt = build_qa_user_prompt(sample_transcript)
        assert "Thank you for calling." in prompt

    def test_contains_duration(self, sample_transcript):
        prompt = build_qa_user_prompt(sample_transcript)
        assert str(sample_transcript.duration_seconds) in prompt

    def test_clinical_triage_prompt_mentions_escalation(self):
        """The most critical call type must have its escalation step in the prompt."""
        from src.models.transcript import CallTranscript, Utterance
        triage_transcript = CallTranscript(
            call_id="TRIAGE-001",
            call_type="clinical_triage",
            duration_seconds=400,
            rep_id="REP-X",
            transcript=[Utterance(timestamp="00:00:01", speaker="rep", text="Hello.")],
        )
        prompt = build_qa_user_prompt(triage_transcript)
        assert "ESCALATE" in prompt.upper() or "escalat" in prompt.lower()
