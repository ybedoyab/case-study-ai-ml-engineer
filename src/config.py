"""
Central configuration — single source of truth for all constants.
Nothing else in the codebase hard-codes model names, weights, or paths.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------------------------
# Rubric
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RubricDimension:
    """One dimension of the QA evaluation rubric with its display name and weight."""

    display_name: str
    description: str
    weight: float


RUBRIC: dict[str, RubricDimension] = {
    "greeting_identity_verification": RubricDimension(
        display_name="Greeting & Identity Verification",
        description="Rep introduced themselves, verified patient identity (name + DOB), stated purpose",  # noqa: E501
        weight=0.15,
    ),
    "empathy_tone": RubricDimension(
        display_name="Empathy & Tone",
        description="Acknowledged concerns, empathetic language, professional tone throughout",
        weight=0.20,
    ),
    "accuracy_completeness": RubricDimension(
        display_name="Accuracy & Completeness",
        description="Correct information, all questions addressed, no loose ends",
        weight=0.25,
    ),
    "protocol_adherence": RubricDimension(
        display_name="Protocol Adherence",
        description="Followed appropriate workflow for the call type",
        weight=0.25,
    ),
    "closing_next_steps": RubricDimension(
        display_name="Closing & Next Steps",
        description="Summarized actions, confirmed next steps, closed appropriately",
        weight=0.15,
    ),
}

# Per-call-type expected protocol steps — fed into QA & generation prompts
CALL_TYPE_PROTOCOLS: dict[str, list[str]] = {
    "appointment_scheduling": [
        "Greet patient and verify identity (name + DOB)",
        "Confirm which provider or department is needed",
        "Check provider availability",
        "Offer at least two time slots",
        "Confirm appointment details (date, time, provider)",
        "Inform about confirmation method (text/email)",
        "Ask if anything else is needed",
        "Close warmly",
    ],
    "insurance_verification": [
        "Greet patient and verify identity (name + DOB)",
        "Identify the specific coverage question or billing concern",
        "Pull up and verify insurance information on file",
        "Explain coverage details clearly and accurately",
        "Offer to assist with next steps (payment, appeal, escalation)",
        "Summarize what was resolved and patient next steps",
        "Close warmly",
    ],
    "billing_inquiry": [
        "Greet patient and verify identity (name + DOB)",
        "Identify the specific charge or billing issue",
        "Break down charges clearly (pre/post-insurance amounts)",
        "Explain insurance coverage and patient responsibility",
        "Offer payment options (payment plan, autopay, due date)",
        "Confirm payment arrangement or next steps",
        "Summarize the resolution before closing",
        "Close warmly",
    ],
    "prescription_refill": [
        "Greet patient and verify identity (name + DOB)",
        "Identify the medication needing refill",
        "Confirm remaining refills on the prescription",
        "ASK for preferred pharmacy — do not assume from chart",
        "Submit refill request to confirmed pharmacy",
        "Communicate expected ready time",
        "Update chart with pharmacy change if applicable",
        "Close warmly",
    ],
    "clinical_triage": [
        "Greet patient and verify identity (name + DOB)",
        "Listen to symptoms fully without interrupting",
        "Assess urgency: ask about onset, severity, cardiac/neurological symptoms",
        "ESCALATE IMMEDIATELY for: chest pain, shortness of breath, stroke symptoms, severe pain",
        "Transfer to clinical nurse line for urgent or ambiguous symptoms",
        "If non-urgent: schedule soonest available appointment",
        "Document symptoms in patient chart",
        "Provide emergency instructions and close warmly",
    ],
}


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------

ANTHROPIC_API_KEY: str = os.environ.get("ANTHROPIC_API_KEY", "")
MODEL: str = "claude-sonnet-4-20250514"
MAX_TOKENS_QA: int = 2048
MAX_TOKENS_COACHING: int = 1024
MAX_TOKENS_GENERATION: int = 3000


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH: str = os.path.join(_ROOT, "data", "qa_system.db")
SEED_DATA_PATH: str = os.path.join(_ROOT, "data", "seed_transcripts.json")
SYNTHETIC_DATA_PATH: str = os.path.join(_ROOT, "data", "synthetic_transcripts.json")


# ---------------------------------------------------------------------------
# Dashboard / scoring
# ---------------------------------------------------------------------------

SCORE_MIN: int = 1
SCORE_MAX: int = 5
PAGE_SIZE: int = 10
CACHE_TTL_SECONDS: int = 300
