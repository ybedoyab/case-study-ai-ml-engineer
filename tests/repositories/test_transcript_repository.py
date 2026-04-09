"""Tests for src/repositories/transcript_repository.py"""
from __future__ import annotations

import json

import pytest

from src.models.transcript import CallTranscript, Utterance


class TestTranscriptRepositoryLoad:
    def test_loads_transcript_from_seed(self, transcript_repo, sample_transcript):
        result = transcript_repo.get_by_id("TEST-001")
        assert result is not None
        assert result.call_id == "TEST-001"

    def test_list_all_returns_seeded_transcripts(self, transcript_repo):
        assert len(transcript_repo.list_all()) == 1

    def test_missing_seed_file_does_not_crash(self, tmp_path):
        from src.repositories.transcript_repository import TranscriptRepository
        repo = TranscriptRepository(str(tmp_path / "nonexistent.json"))
        assert repo.list_all() == []


class TestTranscriptRepositoryRead:
    def test_get_by_id_returns_correct_transcript(self, transcript_repo, sample_transcript):
        result = transcript_repo.get_by_id(sample_transcript.call_id)
        assert result.rep_id == sample_transcript.rep_id
        assert result.call_type == sample_transcript.call_type

    def test_get_by_id_returns_none_for_missing(self, transcript_repo):
        assert transcript_repo.get_by_id("NO-SUCH-ID") is None

    def test_ground_truth_is_preserved(self, transcript_repo, sample_transcript):
        result = transcript_repo.get_by_id(sample_transcript.call_id)
        assert result.ground_truth_qa is not None
        assert result.ground_truth_qa.overall_score == 4.2

    def test_list_by_type_filters_correctly(self, transcript_repo, sample_transcript):
        # sample_transcript is appointment_scheduling
        result = transcript_repo.list_by_type("appointment_scheduling")
        assert len(result) == 1
        assert result[0].call_id == sample_transcript.call_id

    def test_list_by_type_returns_empty_for_unknown_type(self, transcript_repo):
        assert transcript_repo.list_by_type("unknown_type") == []


class TestTranscriptRepositoryWrite:
    def test_save_adds_to_cache(self, transcript_repo):
        new_t = CallTranscript(
            call_id="NEW-001",
            call_type="billing_inquiry",
            duration_seconds=150,
            rep_id="REP-0001",
            transcript=[Utterance(timestamp="00:00:01", speaker="rep", text="Hello.")],
        )
        transcript_repo.save(new_t)
        assert transcript_repo.get_by_id("NEW-001") is not None

    def test_save_many_persists_to_file(self, transcript_repo, tmp_path):
        new_t = CallTranscript(
            call_id="SYNTH-001",
            call_type="prescription_refill",
            duration_seconds=200,
            rep_id="REP-0099",
            transcript=[Utterance(timestamp="00:00:01", speaker="rep", text="Hi.")],
        )
        output_path = str(tmp_path / "output.json")
        transcript_repo.save_many([new_t], output_path=output_path)
        data = json.loads(open(output_path).read())
        assert len(data) == 1
        assert data[0]["call_id"] == "SYNTH-001"
