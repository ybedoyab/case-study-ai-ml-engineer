"""
Pure scoring utilities — no side effects, no imports from services.
All weighted-score logic lives here so it is never duplicated.
"""
from __future__ import annotations

from src.config import RUBRIC


def calculate_weighted_score(dimension_scores: dict[str, int]) -> float:
    """Compute weighted QA score using RUBRIC weights. Returns value in [1, 5]."""
    total = sum(
        dimension_scores[dim] * RUBRIC[dim].weight
        for dim in RUBRIC
        if dim in dimension_scores
    )
    return round(total, 2)


def score_label(score: float) -> str:
    """Map numeric score to a human-readable performance label."""
    if score >= 4.5:
        return "Excellent"
    if score >= 3.5:
        return "Good"
    if score >= 2.5:
        return "Needs Improvement"
    return "Poor"


def score_color(score: float) -> str:
    """Return a hex color corresponding to score quality (for dashboard use)."""
    if score >= 4.5:
        return "#22c55e"  # green
    if score >= 3.5:
        return "#84cc16"  # lime
    if score >= 2.5:
        return "#f59e0b"  # amber
    return "#ef4444"      # red
