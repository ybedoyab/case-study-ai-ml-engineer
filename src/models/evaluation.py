"""Domain models for QA evaluations."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DimensionScore(BaseModel):
    dimension: str  # key matching RUBRIC
    score: int = Field(ge=1, le=5)
    evidence: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class QAEvaluation(BaseModel):
    call_id: str
    rep_id: str
    call_type: str
    duration_seconds: int
    overall_score: float
    dimension_scores: list[DimensionScore]
    summary: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)

    def get_dimension(self, dimension: str) -> DimensionScore | None:
        return next((d for d in self.dimension_scores if d.dimension == dimension), None)

    def scores_dict(self) -> dict[str, int]:
        return {d.dimension: d.score for d in self.dimension_scores}
