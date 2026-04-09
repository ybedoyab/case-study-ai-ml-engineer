"""Tests for src/utils/transcript_formatter.py"""
from __future__ import annotations

from src.models.transcript import CallTranscript, Utterance
from src.utils.transcript_formatter import (
    format_transcript_for_prompt,
    transcript_one_liner,
)


class TestFormatTranscriptForPrompt:
    def test_format_includes_timestamp(self, sample_transcript):
        result = format_transcript_for_prompt(sample_transcript)
        assert "00:00:02" in result

    def test_format_speaker_uppercased(self, sample_transcript):
        result = format_transcript_for_prompt(sample_transcript)
        assert "REP:" in result
        assert "PATIENT:" in result

    def test_format_includes_text(self, sample_transcript):
        result = format_transcript_for_prompt(sample_transcript)
        assert "Thank you for calling." in result

    def test_each_utterance_on_separate_line(self, sample_transcript):
        result = format_transcript_for_prompt(sample_transcript)
        lines = result.strip().split("\n")
        assert len(lines) == len(sample_transcript.transcript)

    def test_line_format_is_bracket_timestamp(self, sample_transcript):
        result = format_transcript_for_prompt(sample_transcript)
        first_line = result.split("\n")[0]
        assert first_line.startswith("[00:00:02] REP:")

    def test_empty_transcript_returns_empty_string(self):
        t = CallTranscript(
            call_id="EMPTY",
            call_type="billing_inquiry",
            duration_seconds=0,
            rep_id="REP-X",
            transcript=[],
        )
        assert format_transcript_for_prompt(t) == ""


class TestTranscriptOneLiner:
    def test_contains_call_id(self, sample_transcript):
        result = transcript_one_liner(sample_transcript)
        assert "TEST-001" in result

    def test_contains_call_type_title_cased(self, sample_transcript):
        result = transcript_one_liner(sample_transcript)
        assert "Appointment Scheduling" in result

    def test_contains_rep_id(self, sample_transcript):
        result = transcript_one_liner(sample_transcript)
        assert "REP-0042" in result
