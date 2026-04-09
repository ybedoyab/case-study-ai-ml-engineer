"""
Tests for src/services/qa_engine.py

The LLM is mocked — no API calls are made. Tests verify:
- evaluate() returns correct QAEvaluation structure
- weighted score is computed from LLM dimension scores
- cached results are returned without calling LLM again
- evaluate_batch() runs in parallel and skips cached transcripts
- dimension key normalisation maps display names → RUBRIC keys
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.config import RUBRIC
from src.services.qa_engine import (
    QAEvaluationService,
    _DISPLAY_TO_KEY,
    _LLMDimensionScore,
    _LLMEvaluationResponse,
)
from src.utils.scoring import calculate_weighted_score


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_llm_response(score: int = 4) -> _LLMEvaluationResponse:
    """Build a mock LLM evaluation response with uniform scores."""
    return _LLMEvaluationResponse(
        dimension_scores=[
            _LLMDimensionScore(
                dimension=dim,
                score=score,
                evidence=[f"Evidence for {dim}"],
                suggestions=[],
            )
            for dim in RUBRIC
        ],
        summary="Test AI summary.",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestEvaluate:
    def test_returns_qa_evaluation(self, mock_llm, eval_repo, sample_transcript):
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result = svc.evaluate(sample_transcript)
        assert result.call_id == sample_transcript.call_id
        assert result.rep_id == sample_transcript.rep_id

    def test_overall_score_is_weighted_average(self, mock_llm, eval_repo, sample_transcript):
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result = svc.evaluate(sample_transcript)
        expected = calculate_weighted_score({dim: 4 for dim in RUBRIC})
        assert result.overall_score == expected

    def test_all_five_dimensions_present(self, mock_llm, eval_repo, sample_transcript):
        mock_llm.complete_structured.return_value = _make_llm_response(score=3)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result = svc.evaluate(sample_transcript)
        dim_keys = {d.dimension for d in result.dimension_scores}
        assert dim_keys == set(RUBRIC.keys())

    def test_summary_is_stored(self, mock_llm, eval_repo, sample_transcript):
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result = svc.evaluate(sample_transcript)
        assert result.summary == "Test AI summary."

    def test_evaluation_is_saved_to_repo(self, mock_llm, eval_repo, sample_transcript):
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        svc.evaluate(sample_transcript)
        saved = eval_repo.get_by_id(sample_transcript.call_id)
        assert saved is not None

    def test_cache_hit_skips_llm(self, mock_llm, eval_repo, sample_transcript):
        """Second call for the same call_id must not invoke the LLM again."""
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)

        svc.evaluate(sample_transcript)  # first call — hits LLM
        svc.evaluate(sample_transcript)  # second call — should use cache

        assert mock_llm.complete_structured.call_count == 1

    def test_different_scores_produce_different_overall(
        self, mock_llm, eval_repo, sample_transcript
    ):
        mock_llm.complete_structured.return_value = _make_llm_response(score=5)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result_5 = svc.evaluate(sample_transcript)

        # Reset repo and score
        eval_repo._table.delete_where()
        mock_llm.complete_structured.return_value = _make_llm_response(score=1)
        result_1 = svc.evaluate(sample_transcript)

        assert result_5.overall_score > result_1.overall_score


class TestEvaluateBatch:
    def test_evaluates_all_transcripts(self, mock_llm, eval_repo, transcript_repo):
        mock_llm.complete_structured.return_value = _make_llm_response(score=3)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        transcripts = transcript_repo.list_all()
        results = svc.evaluate_batch(transcripts)
        assert len(results) == len(transcripts)

    def test_cached_transcripts_only_evaluated_once(
        self, mock_llm, eval_repo, sample_transcript
    ):
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        svc.evaluate_batch([sample_transcript, sample_transcript])
        # Same call_id twice — LLM should only be called once
        assert mock_llm.complete_structured.call_count == 1

    def test_returns_results_in_input_order(self, mock_llm, eval_repo, make_evaluation):
        """Parallel execution must not reorder results."""
        from src.models.transcript import CallTranscript, Utterance

        def make_transcript(call_id: str) -> CallTranscript:
            return CallTranscript(
                call_id=call_id,
                call_type="appointment_scheduling",
                duration_seconds=60,
                rep_id="REP-001",
                transcript=[Utterance(timestamp="00:00:01", speaker="rep", text="Hi")],
            )

        transcripts = [make_transcript(f"T-{i:03d}") for i in range(5)]
        mock_llm.complete_structured.return_value = _make_llm_response(score=3)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        results = svc.evaluate_batch(transcripts)

        assert [r.call_id for r in results] == [t.call_id for t in transcripts]

    def test_already_saved_transcripts_skipped(
        self, mock_llm, eval_repo, sample_transcript
    ):
        """Transcripts already in the repo are not re-evaluated in a batch."""
        mock_llm.complete_structured.return_value = _make_llm_response(score=4)
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)

        svc.evaluate(sample_transcript)               # prime the repo
        call_count_after_first = mock_llm.complete_structured.call_count

        svc.evaluate_batch([sample_transcript])       # should be a cache hit
        assert mock_llm.complete_structured.call_count == call_count_after_first


# ---------------------------------------------------------------------------
# Dimension key normalisation
# ---------------------------------------------------------------------------

class TestDimensionKeyNormalisation:
    def test_display_name_is_normalised_by_validator(self) -> None:
        """The Pydantic validator maps a display name to its RUBRIC key."""
        d = _LLMDimensionScore(dimension="Empathy & Tone", score=4)
        assert d.dimension == "empathy_tone"

    def test_rubric_key_is_preserved(self) -> None:
        """A correct RUBRIC key passes through the validator unchanged."""
        d = _LLMDimensionScore(dimension="empathy_tone", score=4)
        assert d.dimension == "empathy_tone"

    def test_all_display_names_are_in_map(self) -> None:
        """Every RUBRIC display name has an entry in _DISPLAY_TO_KEY."""
        from src.config import RUBRIC as _RUBRIC
        for key, cfg in _RUBRIC.items():
            assert cfg.display_name in _DISPLAY_TO_KEY, cfg.display_name
            assert _DISPLAY_TO_KEY[cfg.display_name] == key

    def test_display_names_produce_nonzero_overall_score(
        self, mock_llm, eval_repo, sample_transcript
    ) -> None:
        """
        If the LLM returns display names instead of RUBRIC keys the
        normalisation layer must still produce a non-zero weighted score.
        """
        mock_llm.complete_structured.return_value = _LLMEvaluationResponse(
            dimension_scores=[
                _LLMDimensionScore(
                    dimension=cfg.display_name,  # intentionally wrong key format
                    score=4,
                    evidence=[],
                    suggestions=[],
                )
                for cfg in RUBRIC.values()
            ],
            summary="Display-name test.",
        )
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result = svc.evaluate(sample_transcript)

        assert result.overall_score > 0.0

    def test_mixed_keys_and_display_names_score_correctly(
        self, mock_llm, eval_repo, sample_transcript
    ) -> None:
        """Mix of correct keys and display names should still produce correct score."""
        dims = list(RUBRIC.items())
        # First half: use RUBRIC keys; second half: use display names
        mid = len(dims) // 2
        dimension_scores = [
            _LLMDimensionScore(dimension=key, score=5, evidence=[], suggestions=[])
            for key, _ in dims[:mid]
        ] + [
            _LLMDimensionScore(dimension=cfg.display_name, score=5, evidence=[], suggestions=[])
            for _, cfg in dims[mid:]
        ]
        mock_llm.complete_structured.return_value = _LLMEvaluationResponse(
            dimension_scores=dimension_scores,
            summary="Mixed key test.",
        )
        svc = QAEvaluationService(llm=mock_llm, repo=eval_repo)
        result = svc.evaluate(sample_transcript)

        expected = calculate_weighted_score({dim: 5 for dim in RUBRIC})
        assert result.overall_score == expected
