"""JSON file-backed repository for CallTranscript entities."""
from __future__ import annotations

import json
from pathlib import Path

from src.models.transcript import CallTranscript
from src.repositories.base import BaseRepository
from src.utils.logger import get_logger

logger = get_logger(__name__)


class TranscriptRepository(BaseRepository[CallTranscript]):
    def __init__(self, seed_path: str) -> None:
        self._seed_path = Path(seed_path)
        self._cache: dict[str, CallTranscript] = {}
        self._load_seed()

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    def save(self, transcript: CallTranscript) -> None:
        self._cache[transcript.call_id] = transcript

    def save_many(self, transcripts: list[CallTranscript], output_path: str | None = None) -> None:
        for t in transcripts:
            self.save(t)
        dest = Path(output_path) if output_path else self._seed_path.parent / "synthetic_transcripts.json"
        dest.write_text(
            json.dumps(
                [t.model_dump(mode="json") for t in transcripts],
                indent=2,
                default=str,
            )
        )
        logger.info("Persisted %d synthetic transcripts → %s", len(transcripts), dest)

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def get_by_id(self, call_id: str) -> CallTranscript | None:
        return self._cache.get(call_id)

    def list_all(self) -> list[CallTranscript]:
        return list(self._cache.values())

    def list_by_type(self, call_type: str) -> list[CallTranscript]:
        return [t for t in self._cache.values() if t.call_type == call_type]

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _load_seed(self) -> None:
        if not self._seed_path.exists():
            logger.warning("Seed file not found: %s", self._seed_path)
            return
        data = json.loads(self._seed_path.read_text())
        for item in data:
            t = CallTranscript(**item)
            self._cache[t.call_id] = t
        logger.info("Loaded %d transcripts from seed", len(self._cache))
