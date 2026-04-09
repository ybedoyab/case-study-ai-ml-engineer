"""
QA Evaluation Service — Component 1.

Single responsibility: accept a CallTranscript → return a QAEvaluation.
All LLM interaction is delegated to LLMClient; scoring math to utils/scoring.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from src.config import MAX_TOKENS_QA, RUBRIC
from src.llm.client import LLMClient
from src.llm.prompts.qa_prompt import build_qa_system_prompt, build_qa_user_prompt
from src.models.evaluation import DimensionScore, QAEvaluation
from src.models.transcript import CallTranscript
from src.repositories.evaluation_repository import EvaluationRepository
from src.utils.logger import get_logger
from src.utils.scoring import calculate_weighted_score

logger = get_logger(__name__)

# Reverse map: display name → rubric key, for normalising LLM output
_DISPLAY_TO_KEY: dict[str, str] = {cfg.display_name: key for key, cfg in RUBRIC.items()}


# ---------------------------------------------------------------------------
# LLM response schema (internal — never exposed outside this module)
# ---------------------------------------------------------------------------

class _LLMDimensionScore(BaseModel):
    dimension: str
    score: int = Field(ge=1, le=5)
    evidence: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)

    @field_validator("dimension", mode="before")
    @classmethod
    def normalise_dimension_key(cls, v: str) -> str:
        """Map display names → snake_case keys in case the model ignores the prompt."""
        return _DISPLAY_TO_KEY.get(v, v)


class _LLMEvaluationResponse(BaseModel):
    dimension_scores: list[_LLMDimensionScore]
    summary: str


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class QAEvaluationService:
    def __init__(self, llm: LLMClient, repo: EvaluationRepository) -> None:
        self._llm = llm
        self._repo = repo
        self._system = build_qa_system_prompt()

    def evaluate(self, transcript: CallTranscript) -> QAEvaluation:
        """
        Evaluate a single transcript. Returns a cached result if one already
        exists so repeated calls are cheap (idempotent).
        """
        cached = self._repo.get_by_id(transcript.call_id)
        if cached:
            logger.info("Cache hit for evaluation: %s", transcript.call_id)
            return cached

        evaluation = self._build_evaluation(transcript)
        self._repo.save(evaluation)
        return evaluation

    def evaluate_batch(self, transcripts: list[CallTranscript]) -> list[QAEvaluation]:
        """
        Evaluate transcripts with parallel LLM calls, sequential DB writes.

        LLM calls are pure network I/O and safe to parallelize. DB writes are
        kept in the calling thread to avoid SQLite write-lock contention.
        """
        cached: dict[str, QAEvaluation] = {}
        seen: set[str] = set()
        to_evaluate: list[CallTranscript] = []
        for t in transcripts:
            if t.call_id in seen:
                continue  # duplicate within batch — resolved later from cached/new
            seen.add(t.call_id)
            hit = self._repo.get_by_id(t.call_id)
            if hit:
                logger.info("Cache hit for evaluation: %s", t.call_id)
                cached[t.call_id] = hit
            else:
                to_evaluate.append(t)

        new: dict[str, QAEvaluation] = {}
        if to_evaluate:
            workers = min(5, len(to_evaluate))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(self._build_evaluation, t): t for t in to_evaluate}
                for future in as_completed(futures):
                    evaluation = future.result()  # re-raises any LLM exception
                    self._repo.save(evaluation)   # called in this thread — sequential
                    new[evaluation.call_id] = evaluation

        all_results = {**cached, **new}
        results = [all_results[t.call_id] for t in transcripts]
        logger.info(
            "Batch complete: %d evaluated, %d from cache, %d total",
            len(new), len(cached), len(results),
        )
        return results

    def _build_evaluation(self, transcript: CallTranscript) -> QAEvaluation:
        """LLM call + model construction only — no DB access. Thread-safe."""
        logger.info("Evaluating transcript: %s", transcript.call_id)
        user_prompt = build_qa_user_prompt(transcript)

        raw: _LLMEvaluationResponse = self._llm.complete_structured(
            system=self._system,
            user=user_prompt,
            response_model=_LLMEvaluationResponse,
            max_tokens=MAX_TOKENS_QA,
        )

        # Normalise dimension names to RUBRIC keys (guards against the model
        # returning display names like "Empathy & Tone" instead of "empathy_tone").
        scores_dict = {
            _DISPLAY_TO_KEY.get(d.dimension, d.dimension): d.score
            for d in raw.dimension_scores
        }
        overall = calculate_weighted_score(scores_dict)
        logger.debug("Scores for %s: %s → overall=%.2f", transcript.call_id, scores_dict, overall)

        return QAEvaluation(
            call_id=transcript.call_id,
            rep_id=transcript.rep_id,
            call_type=transcript.call_type,
            duration_seconds=transcript.duration_seconds,
            overall_score=overall,
            dimension_scores=[DimensionScore(**d.model_dump()) for d in raw.dimension_scores],
            summary=raw.summary,
            created_at=datetime.utcnow(),
        )
