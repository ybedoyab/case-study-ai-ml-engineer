"""Tests for src/models/transcript.py"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models.transcript import (
    CallTranscript,
    GroundTruthDimensionScores,
    GroundTruthQA,
    Utterance,
)


class TestUtterance:
    def test_valid_rep_utterance(self):
        u = Utterance(timestamp="00:00:05", speaker="rep", text="Hello!")
        assert u.speaker == "rep"
        assert u.text == "Hello!"

    def test_valid_patient_utterance(self):
        u = Utterance(timestamp="00:00:10", speaker="patient", text="Hi there.")
        assert u.speaker == "patient"

    def test_invalid_speaker_raises(self):
        with pytest.raises(ValidationError):
            Utterance(timestamp="00:00:00", speaker="admin", text="Oops")


class TestCallTranscript:
    def test_minimal_transcript_parses(self, sample_transcript):
        assert sample_transcript.call_id == "TEST-001"
        assert sample_transcript.rep_id == "REP-0042"
        assert len(sample_transcript.transcript) == 3

    def test_ground_truth_is_optional(self):
        t = CallTranscript(
            call_id="TEST-002",
            call_type="billing_inquiry",
            duration_seconds=120,
            rep_id="REP-0001",
            transcript=[
                Utterance(timestamp="00:00:01", speaker="rep", text="Hello."),
            ],
        )
        assert t.ground_truth_qa is None

    def test_ground_truth_dimension_scores(self, sample_transcript):
        gt = sample_transcript.ground_truth_qa
        assert gt.overall_score == 4.2
        assert gt.dimension_scores.greeting_identity_verification == 5
        assert gt.dimension_scores.closing_next_steps == 3

    def test_patient_satisfaction_score_is_optional(self):
        t = CallTranscript(
            call_id="TEST-003",
            call_type="prescription_refill",
            duration_seconds=90,
            rep_id="REP-0001",
            transcript=[Utterance(timestamp="00:00:01", speaker="rep", text="Hi.")],
        )
        assert t.patient_satisfaction_score is None
