"""
Shared fixtures for the entire test suite.

Conventions:
- tmp_db    : fresh in-file SQLite per test (tmp_path-scoped; auto-deleted)
- eval_repo : EvaluationRepository backed by tmp_db
- coaching_repo : CoachingRepository backed by tmp_db
- transcript_repo : TranscriptRepository backed by a temp JSON file
- sample_* : ready-made domain objects for use in any test
- make_evaluation : factory for quickly building full QAEvaluation objects
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from src.config import RUBRIC
from src.db.setup import init_db
from src.models.coaching import CoachingSummary, RepPerformance
from src.models.evaluation import DimensionScore, QAEvaluation
from src.models.transcript import (
    CallTranscript,
    GroundTruthDimensionScores,
    GroundTruthQA,
    Utterance,
)
from src.repositories.coaching_repository import CoachingRepository
from src.repositories.evaluation_repository import EvaluationRepository
from src.repositories.transcript_repository import TranscriptRepository
from src.utils.scoring import calculate_weighted_score


# ---------------------------------------------------------------------------
# Database fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_db(tmp_path):
    """Fresh SQLite database per test; automatically deleted after the test."""
    return init_db(str(tmp_path / "test.db"))


@pytest.fixture
def eval_repo(tmp_db):
    return EvaluationRepository(tmp_db)


@pytest.fixture
def coaching_repo(tmp_db):
    return CoachingRepository(tmp_db)


# ---------------------------------------------------------------------------
# Transcript repo fixture — writes a minimal JSON seed file
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_transcript():
    return CallTranscript(
        call_id="TEST-001",
        call_type="appointment_scheduling",
        duration_seconds=300,
        rep_id="REP-0042",
        patient_satisfaction_score=4.5,
        ground_truth_qa=GroundTruthQA(
            overall_score=4.2,
            reviewer_notes="Good call overall.",
            dimension_scores=GroundTruthDimensionScores(
                greeting_identity_verification=5,
                empathy_tone=5,
                accuracy_completeness=4,
                protocol_adherence=4,
                closing_next_steps=3,
            ),
        ),
        transcript=[
            Utterance(timestamp="00:00:02", speaker="rep", text="Thank you for calling."),
            Utterance(timestamp="00:00:05", speaker="patient", text="I need an appointment."),
            Utterance(timestamp="00:00:10", speaker="rep", text="Sure, can I verify your DOB?"),
        ],
    )


@pytest.fixture
def transcript_repo(tmp_path, sample_transcript):
    """TranscriptRepository backed by a temp JSON file."""
    path = tmp_path / "transcripts.json"
    path.write_text(
        json.dumps([sample_transcript.model_dump(mode="json")], default=str)
    )
    return TranscriptRepository(str(path))


# ---------------------------------------------------------------------------
# Evaluation fixtures
# ---------------------------------------------------------------------------

_ALL_DIMS_SCORE_4 = {dim: 4 for dim in RUBRIC}


@pytest.fixture
def sample_evaluation():
    return _make_evaluation("TEST-001", "REP-0042", _ALL_DIMS_SCORE_4)


@pytest.fixture
def make_evaluation():
    """
    Factory fixture — call inside a test to build a QAEvaluation with
    arbitrary scores without duplicating boilerplate.

    Usage:
        def test_something(make_evaluation):
            ev = make_evaluation("CALL-X", "REP-1", {"empathy_tone": 5, ...})
    """
    return _make_evaluation


def _make_evaluation(
    call_id: str,
    rep_id: str,
    scores: dict[str, int],
    call_type: str = "appointment_scheduling",
    created_at: datetime | None = None,
) -> QAEvaluation:
    """Build a complete QAEvaluation; fills missing dimensions with score=3."""
    full_scores = {dim: 3 for dim in RUBRIC}
    full_scores.update(scores)
    overall = calculate_weighted_score(full_scores)
    return QAEvaluation(
        call_id=call_id,
        rep_id=rep_id,
        call_type=call_type,
        duration_seconds=300,
        overall_score=overall,
        dimension_scores=[
            DimensionScore(dimension=dim, score=s, evidence=[], suggestions=[])
            for dim, s in full_scores.items()
        ],
        summary=f"Test evaluation for {call_id}",
        created_at=created_at or datetime.utcnow(),
    )


# ---------------------------------------------------------------------------
# Coaching fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_coaching_summary():
    return CoachingSummary(
        rep_id="REP-0042",
        summary="Strong performer with minor gaps in closing protocol.",
        action_items=["Practice closing sequences", "Review identity verification"],
        strengths=["Excellent empathy", "Clear communication"],
        focus_areas=["Closing & Next Steps"],
        generated_at=datetime(2026, 4, 9, 12, 0, 0),
    )


# ---------------------------------------------------------------------------
# Mock LLM client
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_llm():
    """
    Un-configured MagicMock for LLMClient.
    Tests configure .complete_structured.return_value individually.
    """
    return MagicMock()
