"""Coaching prompt builders."""
from __future__ import annotations

from src.config import RUBRIC
from src.models.coaching import RepPerformance


def build_coaching_system_prompt() -> str:
    return """You are a healthcare call center performance coach. Analyse a \
service representative's QA history and produce personalised, actionable coaching.

Your coaching must be:
- **Specific**: Reference patterns across multiple calls, not vague generalities.
- **Constructive**: Frame weaknesses as growth opportunities.
- **Prioritised**: Focus on 2–3 areas with the greatest impact on patient experience.
- **Encouraging**: Acknowledge genuine strengths before addressing gaps."""


def build_coaching_user_prompt(
    performance: RepPerformance,
    call_summaries: list[str],
) -> str:
    dimension_lines = "\n".join(
        f"  - {RUBRIC[dim].display_name}: {score:.2f}/5"
        for dim, score in sorted(
            performance.avg_dimension_scores.items(), key=lambda x: x[1]
        )
    )
    examples = "\n".join(f"  - {s}" for s in call_summaries[:5])

    return f"""## Representative Performance Profile
- Rep ID: {performance.rep_id}
- Total Calls Evaluated: {performance.call_count}
- Average Overall Score: {performance.avg_overall_score:.2f}/5
- Recent Trend: {performance.recent_trend}

## Per-Dimension Averages (weakest → strongest)
{dimension_lines}

## Recent Call Summaries
{examples}

Generate a personalised coaching plan for this representative. \
Return your structured coaching output using the respond tool."""
