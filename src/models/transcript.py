"""Domain models for call transcripts. Pure Pydantic — no business logic."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class Utterance(BaseModel):
    timestamp: str
    speaker: Literal["rep", "patient"]
    text: str


class GroundTruthDimensionScores(BaseModel):
    greeting_identity_verification: int
    empathy_tone: int
    accuracy_completeness: int
    protocol_adherence: int
    closing_next_steps: int


class GroundTruthQA(BaseModel):
    overall_score: float
    reviewer_notes: str
    dimension_scores: GroundTruthDimensionScores


class CallTranscript(BaseModel):
    call_id: str
    call_type: str
    duration_seconds: int
    rep_id: str
    patient_satisfaction_score: float | None = None
    ground_truth_qa: GroundTruthQA | None = None
    transcript: list[Utterance]
