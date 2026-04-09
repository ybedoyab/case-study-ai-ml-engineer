"""
Coaching / Self-Improvement Service — Component 2.

Aggregates per-rep evaluation history, identifies weaknesses, and generates
a personalised coaching summary via Claude.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from src.config import MAX_TOKENS_COACHING, RUBRIC
from src.llm.client import LLMClient
from src.llm.prompts.coaching_prompt import (
    build_coaching_system_prompt,
    build_coaching_user_prompt,
)
from src.models.coaching import CoachingSummary, RepPerformance
from src.repositories.coaching_repository import CoachingRepository
from src.repositories.evaluation_repository import EvaluationRepository
from src.utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# LLM response schema (internal)
# ---------------------------------------------------------------------------

class _LLMCoachingContent(BaseModel):
    summary: str
    action_items: list[str]
    strengths: list[str]
    focus_areas: list[str]


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class CoachingService:
    def __init__(
        self,
        llm: LLMClient,
        eval_repo: EvaluationRepository,
        coaching_repo: CoachingRepository,
    ) -> None:
        self._llm = llm
        self._eval_repo = eval_repo
        self._coaching_repo = coaching_repo
        self._system = build_coaching_system_prompt()

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    def get_rep_performance(self, rep_id: str) -> RepPerformance | None:
        evals = self._eval_repo.list_by_rep(rep_id)
        if not evals:
            return None

        dim_totals: dict[str, float] = {dim: 0.0 for dim in RUBRIC}
        dim_counts: dict[str, int] = {dim: 0 for dim in RUBRIC}
        overall_total = 0.0

        for ev in evals:
            overall_total += ev.overall_score
            for ds in ev.dimension_scores:
                if ds.dimension in dim_totals:
                    dim_totals[ds.dimension] += ds.score
                    dim_counts[ds.dimension] += 1

        avg_dims = {
            dim: round(dim_totals[dim] / dim_counts[dim], 2)
            for dim in RUBRIC
            if dim_counts[dim] > 0
        }

        sorted_dims = sorted(avg_dims.items(), key=lambda x: x[1])
        weakest = [d for d, _ in sorted_dims[:2]]
        strongest = [d for d, _ in reversed(sorted_dims[-2:])]

        trend = self._compute_trend(evals)

        return RepPerformance(
            rep_id=rep_id,
            call_count=len(evals),
            avg_overall_score=round(overall_total / len(evals), 2),
            avg_dimension_scores=avg_dims,
            weakest_dimensions=weakest,
            strongest_dimensions=strongest,
            recent_trend=trend,
        )

    def list_rep_ids(self) -> list[str]:
        return self._eval_repo.list_rep_ids()

    # ------------------------------------------------------------------
    # Coaching generation
    # ------------------------------------------------------------------

    def generate_coaching_summary(self, rep_id: str) -> CoachingSummary | None:
        performance = self.get_rep_performance(rep_id)
        if not performance:
            return None

        evals = self._eval_repo.list_by_rep(rep_id)
        call_summaries = [
            f"Call {e.call_id} ({e.call_type}): {e.overall_score:.1f}/5 — {e.summary}"
            for e in evals[:5]
        ]

        user_prompt = build_coaching_user_prompt(performance, call_summaries)
        raw: _LLMCoachingContent = self._llm.complete_structured(
            system=self._system,
            user=user_prompt,
            response_model=_LLMCoachingContent,
            max_tokens=MAX_TOKENS_COACHING,
        )

        summary = CoachingSummary(
            rep_id=rep_id,
            summary=raw.summary,
            action_items=raw.action_items,
            strengths=raw.strengths,
            focus_areas=raw.focus_areas,
            generated_at=datetime.utcnow(),
        )

        self._coaching_repo.save(summary)
        return summary

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_trend(evals: list) -> str:
        """Compare first-half vs second-half average score."""
        half = len(evals) // 2
        if half == 0:
            return "stable"
        # evals are ordered newest-first; so evals[:half] = recent, evals[half:] = older
        recent_avg = sum(e.overall_score for e in evals[:half]) / half
        older_avg = sum(e.overall_score for e in evals[half:]) / half
        diff = recent_avg - older_avg
        if diff > 0.2:
            return "improving"
        if diff < -0.2:
            return "declining"
        return "stable"
