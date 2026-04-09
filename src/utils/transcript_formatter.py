"""Utilities for converting transcript objects into prompt-ready strings."""
from __future__ import annotations

from src.models.transcript import CallTranscript


def format_transcript_for_prompt(transcript: CallTranscript) -> str:
    """Return timestamped dialogue as a clean readable string."""
    return "\n".join(
        f"[{u.timestamp}] {u.speaker.upper()}: {u.text}"
        for u in transcript.transcript
    )


def transcript_one_liner(transcript: CallTranscript) -> str:
    """Short display string suitable for list views."""
    call_type = transcript.call_type.replace("_", " ").title()
    return f"{transcript.call_id} | {call_type} | {transcript.rep_id}"
