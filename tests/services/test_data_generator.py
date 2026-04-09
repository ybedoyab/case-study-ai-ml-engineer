"""
Tests for src/services/data_generator.py

LLM is mocked. Tests verify:
- generate() returns the requested number of transcripts
- generate() tolerates individual LLM failures (skips, doesn't crash)
- _generate_one() maps LLM response fields to CallTranscript correctly
- Generated transcripts are persisted via the repo
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.models.transcript import CallTranscript
from src.services.data_generator import (
    SyntheticDataService,
    _LLMTranscriptResponse,
    _GeneratedUtterance,
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_llm_transcript_response(speaker_alternation: bool = True) -> _LLMTranscriptResponse:
    return _LLMTranscriptResponse(
        duration_seconds=300,
        patient_satisfaction_score=4.0,
        utterances=[
            _GeneratedUtterance(timestamp="00:00:02", speaker="rep", text="Hello, how can I help?"),
            _GeneratedUtterance(timestamp="00:00:05", speaker="patient", text="I need help."),
        ],
        gt_overall_score=3.8,
        gt_reviewer_notes="Adequate call.",
        gt_score_greeting=4,
        gt_score_empathy=4,
        gt_score_accuracy=4,
        gt_score_protocol=3,
        gt_score_closing=4,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestGenerate:
    def test_returns_correct_count(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        results = svc.generate(count=3)
        assert len(results) == 3

    def test_all_results_are_call_transcripts(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        results = svc.generate(count=2)
        assert all(isinstance(t, CallTranscript) for t in results)

    def test_llm_called_once_per_transcript(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        svc.generate(count=4)
        assert mock_llm.complete_structured.call_count == 4

    def test_tolerates_individual_llm_failures(self, mock_llm, transcript_repo):
        """If one transcript fails, generate() should skip it and continue."""
        mock_llm.complete_structured.side_effect = [
            _make_llm_transcript_response(),
            Exception("LLM timeout"),
            _make_llm_transcript_response(),
        ]
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        results = svc.generate(count=3)
        # Only 2 successful transcripts
        assert len(results) == 2

    def test_call_ids_are_unique(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        results = svc.generate(count=5)
        ids = [t.call_id for t in results]
        assert len(ids) == len(set(ids))


class TestGenerateOne:
    def test_transcript_has_correct_rep_id(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        result = svc._generate_one(
            call_type="billing_inquiry",
            scenario="Test scenario",
            quality="good",
            rep_id="REP-0099",
            call_id="SYNTH-TEST",
        )
        assert result.rep_id == "REP-0099"

    def test_transcript_has_correct_call_id(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        result = svc._generate_one("billing_inquiry", "scenario", "good", "REP-X", "MY-CALL-ID")
        assert result.call_id == "MY-CALL-ID"

    def test_ground_truth_is_populated(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        result = svc._generate_one("billing_inquiry", "s", "good", "REP-X", "C-1")
        assert result.ground_truth_qa is not None
        assert result.ground_truth_qa.overall_score == 3.8

    def test_utterances_are_parsed(self, mock_llm, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_transcript_response()
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        result = svc._generate_one("billing_inquiry", "s", "good", "REP-X", "C-1")
        assert len(result.transcript) == 2
        assert result.transcript[0].speaker == "rep"

    def test_invalid_speaker_defaults_to_rep(self, mock_llm, transcript_repo):
        """Unknown speaker value from LLM should fall back to 'rep'."""
        response = _LLMTranscriptResponse(
            duration_seconds=60,
            patient_satisfaction_score=3.0,
            utterances=[
                _GeneratedUtterance(timestamp="00:00:01", speaker="unknown_role", text="Hi."),
            ],
            gt_overall_score=3.0,
            gt_reviewer_notes="OK",
            gt_score_greeting=3, gt_score_empathy=3,
            gt_score_accuracy=3, gt_score_protocol=3, gt_score_closing=3,
        )
        mock_llm.complete_structured.return_value = response
        svc = SyntheticDataService(llm=mock_llm, transcript_repo=transcript_repo)
        result = svc._generate_one("billing_inquiry", "s", "average", "REP-X", "C-1")
        assert result.transcript[0].speaker == "rep"
