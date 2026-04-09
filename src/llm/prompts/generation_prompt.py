"""Synthetic transcript generation prompt builders."""
from __future__ import annotations

from src.config import CALL_TYPE_PROTOCOLS


_QUALITY_GUIDANCE: dict[str, str] = {
    "excellent": (
        "Rep follows every protocol step, is warm and patient-centred throughout. "
        "Patient fully satisfied. No gaps."
    ),
    "good": (
        "Rep follows most steps with minor omissions. Patient satisfied. "
        "1–2 small quality gaps (e.g., forgets to repeat back one detail)."
    ),
    "average": (
        "Rep follows some steps but has noticeable gaps. Patient somewhat satisfied. "
        "Tone adequate but not warm."
    ),
    "poor": (
        "Rep misses multiple protocol steps. Rushed or slightly dismissive tone. "
        "Patient frustrated."
    ),
    "critical_failure": (
        "Rep makes a serious protocol violation that could harm the patient "
        "(e.g., no triage escalation for cardiac symptoms, skips identity verification). "
        "Patient unsatisfied or alarmed."
    ),
}


def build_generation_system_prompt() -> str:
    return """You are generating realistic synthetic call transcripts for a healthcare \
call center QA training dataset.

Each transcript must:
- Sound like a genuine phone conversation with natural speech patterns.
- Use realistic patient names, timestamps (MM:SS format), and medical details.
- Follow or deliberately violate the expected protocol (as instructed) to create \
training diversity.
- Vary in length naturally (6–20 utterances)."""


def build_generation_user_prompt(
    call_type: str,
    scenario: str,
    quality_level: str,
    rep_id: str,
) -> str:
    protocol = CALL_TYPE_PROTOCOLS.get(call_type, [])
    protocol_text = "\n".join(f"  {i + 1}. {step}" for i, step in enumerate(protocol))
    guidance = _QUALITY_GUIDANCE.get(quality_level, _QUALITY_GUIDANCE["average"])
    call_type_display = call_type.replace("_", " ").title()

    return f"""Generate a realistic call transcript for the scenario below.

## Call Type: {call_type_display}
## Rep ID to use: {rep_id}
## Scenario: {scenario}
## Quality Level: {quality_level}
## Quality Guidance: {guidance}

## Expected Protocol
{protocol_text}

Return the transcript using the respond tool. Include realistic names, timestamps, \
and an honest ground-truth QA assessment reflecting actual call quality."""
