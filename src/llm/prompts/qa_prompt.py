"""
QA evaluation prompt builders.
Prompts are pure functions: same inputs → same output, no side effects.
Prompt text lives here, never in the service layer.
"""
from __future__ import annotations

from src.config import CALL_TYPE_PROTOCOLS, RUBRIC
from src.models.transcript import CallTranscript
from src.utils.transcript_formatter import format_transcript_for_prompt


def build_qa_system_prompt() -> str:
    dimension_lines = "\n".join(
        f"- `{dim_key}` — {cfg.display_name} (weight {cfg.weight * 100:.0f}%): {cfg.description}"
        for dim_key, cfg in RUBRIC.items()
    )
    return f"""You are an expert QA analyst for a healthcare call center. Evaluate call \
transcripts against a structured quality rubric and produce evidence-based, constructive feedback.

## Quality Rubric
Use the exact snake_case key (shown in backticks) as the `dimension` field in every score object.
{dimension_lines}

## Scoring Scale
1 = Poor | 2 = Below Expectations | 3 = Meets Expectations | 4 = Good | 5 = Excellent

## Instructions
- Score each dimension 1–5 based only on what is observable in the transcript.
- Provide 1–3 direct evidence quotes per dimension (verbatim or near-verbatim).
- For any score below 4, provide 1–2 specific, actionable improvement suggestions.
- For clinical_triage calls: apply highest scrutiny to protocol_adherence — \
failure to escalate cardiac/neurological symptoms is a critical deficiency.
- Be objective and constructive; critique observable behaviors, not personality."""


def build_qa_user_prompt(transcript: CallTranscript) -> str:
    protocol_steps = CALL_TYPE_PROTOCOLS.get(transcript.call_type, [])
    protocol_text = "\n".join(
        f"  {i + 1}. {step}" for i, step in enumerate(protocol_steps)
    )
    formatted = format_transcript_for_prompt(transcript)
    call_type_display = transcript.call_type.replace("_", " ").title()

    return f"""## Call Metadata
- Call ID: {transcript.call_id}
- Call Type: {call_type_display}
- Rep ID: {transcript.rep_id}
- Duration: {transcript.duration_seconds}s

## Expected Protocol for {call_type_display}
{protocol_text}

## Transcript
{formatted}

Evaluate this transcript against all five rubric dimensions. \
Return your structured evaluation using the respond tool."""
