"""
Synthetic Data Generator — augments seed data with 15-30 realistic transcripts.
Randomises call_type, quality level, scenario, and rep to ensure coverage of
edge cases (critical failures, protocol gaps, excellent calls) across all rep IDs.
"""
from __future__ import annotations

import random

from pydantic import BaseModel, Field

from src.config import CALL_TYPE_PROTOCOLS, MAX_TOKENS_GENERATION, SYNTHETIC_DATA_PATH
from src.llm.client import LLMClient
from src.llm.prompts.generation_prompt import (
    build_generation_system_prompt,
    build_generation_user_prompt,
)
from src.models.transcript import (
    CallTranscript,
    GroundTruthDimensionScores,
    GroundTruthQA,
    Utterance,
)
from src.repositories.transcript_repository import TranscriptRepository
from src.utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Scenario library
# ---------------------------------------------------------------------------

SCENARIOS: dict[str, list[str]] = {
    "appointment_scheduling": [
        "Patient needs to reschedule an urgent cancelled appointment",
        "Patient wants the first available slot with a specific doctor",
        "Patient is confused about which department to schedule with",
        "Routine follow-up, patient very cooperative",
    ],
    "insurance_verification": [
        "Patient disputes a charge after their insurance plan changed",
        "Patient does not understand their explanation of benefits",
        "Patient has dual coverage and asks about primary vs secondary",
        "Patient's insurance was entered incorrectly in the system",
    ],
    "billing_inquiry": [
        "Patient receives an unexpectedly large bill after surgery",
        "Patient on a payment plan wants to modify the terms",
        "Patient is disputing what appears to be a duplicate charge",
        "Patient asks about financial assistance programs",
    ],
    "prescription_refill": [
        "Patient urgently needs a refill before travelling abroad",
        "Controlled substance refill requiring additional verification",
        "Patient switched pharmacies last week",
        "Refill was denied and requires prior authorization",
    ],
    "clinical_triage": [
        "Patient reports chest tightness and shortness of breath (CRITICAL)",
        "Patient has mild cold symptoms and wants guidance",
        "Elderly patient reports sudden weakness and confusion (CRITICAL)",
        "Post-surgery patient concerned about wound healing",
    ],
}

QUALITY_LEVELS = ["excellent", "good", "average", "poor", "critical_failure"]
QUALITY_WEIGHTS = [0.20, 0.30, 0.25, 0.15, 0.10]
REP_IDS = ["REP-0042", "REP-0015", "REP-0078", "REP-0091", "REP-0056"]
_CALL_ID_START = 500


# ---------------------------------------------------------------------------
# LLM response schema (internal)
# ---------------------------------------------------------------------------

class _GeneratedUtterance(BaseModel):
    timestamp: str
    speaker: str
    text: str


class _LLMTranscriptResponse(BaseModel):
    duration_seconds: int
    patient_satisfaction_score: float = Field(ge=1.0, le=5.0)
    utterances: list[_GeneratedUtterance]
    gt_overall_score: float = Field(ge=1.0, le=5.0)
    gt_reviewer_notes: str
    gt_score_greeting: int = Field(ge=1, le=5)
    gt_score_empathy: int = Field(ge=1, le=5)
    gt_score_accuracy: int = Field(ge=1, le=5)
    gt_score_protocol: int = Field(ge=1, le=5)
    gt_score_closing: int = Field(ge=1, le=5)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class SyntheticDataService:
    def __init__(self, llm: LLMClient, transcript_repo: TranscriptRepository) -> None:
        self._llm = llm
        self._repo = transcript_repo
        self._system = build_generation_system_prompt()

    def generate(self, count: int = 20) -> list[CallTranscript]:
        """Generate `count` synthetic transcripts and persist them."""
        call_types = list(CALL_TYPE_PROTOCOLS.keys())
        generated: list[CallTranscript] = []

        for i in range(count):
            call_type = call_types[i % len(call_types)]
            scenario = random.choice(SCENARIOS.get(call_type, ["Standard call"]))
            quality = random.choices(QUALITY_LEVELS, weights=QUALITY_WEIGHTS)[0]
            rep_id = random.choice(REP_IDS)
            call_id = f"TWH-2026-{_CALL_ID_START + i:05d}"

            try:
                transcript = self._generate_one(call_type, scenario, quality, rep_id, call_id)
                generated.append(transcript)
                logger.info("Generated %s (%s / %s)", call_id, call_type, quality)
            except Exception as exc:
                logger.error("Failed to generate %s: %s", call_id, exc)

        if generated:
            self._repo.save_many(generated, output_path=SYNTHETIC_DATA_PATH)

        return generated

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _generate_one(
        self,
        call_type: str,
        scenario: str,
        quality: str,
        rep_id: str,
        call_id: str,
    ) -> CallTranscript:
        user_prompt = build_generation_user_prompt(call_type, scenario, quality, rep_id)
        raw: _LLMTranscriptResponse = self._llm.complete_structured(
            system=self._system,
            user=user_prompt,
            response_model=_LLMTranscriptResponse,
            max_tokens=MAX_TOKENS_GENERATION,
        )

        utterances = [
            Utterance(
                timestamp=u.timestamp,
                speaker=u.speaker if u.speaker in ("rep", "patient") else "rep",
                text=u.text,
            )
            for u in raw.utterances
        ]

        gt = GroundTruthQA(
            overall_score=raw.gt_overall_score,
            reviewer_notes=raw.gt_reviewer_notes,
            dimension_scores=GroundTruthDimensionScores(
                greeting_identity_verification=raw.gt_score_greeting,
                empathy_tone=raw.gt_score_empathy,
                accuracy_completeness=raw.gt_score_accuracy,
                protocol_adherence=raw.gt_score_protocol,
                closing_next_steps=raw.gt_score_closing,
            ),
        )

        return CallTranscript(
            call_id=call_id,
            call_type=call_type,
            duration_seconds=raw.duration_seconds,
            rep_id=rep_id,
            patient_satisfaction_score=raw.patient_satisfaction_score,
            ground_truth_qa=gt,
            transcript=utterances,
        )
