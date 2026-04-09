"""Domain models for rep performance and coaching."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RepPerformance(BaseModel):
    rep_id: str
    call_count: int
    avg_overall_score: float
    avg_dimension_scores: dict[str, float]
    weakest_dimensions: list[str]   # sorted worst → best
    strongest_dimensions: list[str] # sorted best → worst
    recent_trend: str               # "improving" | "declining" | "stable"


class CoachingSummary(BaseModel):
    rep_id: str
    summary: str
    action_items: list[str]
    strengths: list[str]
    focus_areas: list[str]
    generated_at: datetime = Field(default_factory=datetime.utcnow)
