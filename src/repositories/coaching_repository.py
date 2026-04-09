"""SQLite-backed repository for CoachingSummary entities."""
from __future__ import annotations

import json
from datetime import datetime

import sqlite_utils

from src.models.coaching import CoachingSummary
from src.repositories.base import BaseRepository
from src.utils.logger import get_logger

logger = get_logger(__name__)


class CoachingRepository(BaseRepository[CoachingSummary]):
    def __init__(self, db: sqlite_utils.Database) -> None:
        self._table = db["coaching_summaries"]
        self._db = db

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    def save(self, summary: CoachingSummary) -> None:
        self._table.insert(
            {
                "rep_id": summary.rep_id,
                "summary": summary.summary,
                "action_items_json": json.dumps(summary.action_items),
                "strengths_json": json.dumps(summary.strengths),
                "focus_areas_json": json.dumps(summary.focus_areas),
                "generated_at": summary.generated_at.isoformat(),
            }
        )
        logger.info("Saved coaching summary for rep %s", summary.rep_id)

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def get_by_id(self, id: str) -> CoachingSummary | None:
        try:
            row = self._table.get(int(id))
            return self._to_model(row)
        except Exception:
            return None

    def get_latest_for_rep(self, rep_id: str) -> CoachingSummary | None:
        rows = list(
            self._table.rows_where(
                "rep_id = ?", [rep_id], order_by="generated_at desc", limit=1
            )
        )
        return self._to_model(rows[0]) if rows else None

    def list_all(self) -> list[CoachingSummary]:
        rows = list(self._table.rows_where(order_by="generated_at desc"))
        return [self._to_model(r) for r in rows]

    def list_by_rep(self, rep_id: str) -> list[CoachingSummary]:
        rows = list(
            self._table.rows_where("rep_id = ?", [rep_id], order_by="generated_at desc")
        )
        return [self._to_model(r) for r in rows]

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    @staticmethod
    def _to_model(row: dict) -> CoachingSummary:
        return CoachingSummary(
            rep_id=row["rep_id"],
            summary=row["summary"],
            action_items=json.loads(row["action_items_json"]),
            strengths=json.loads(row["strengths_json"]),
            focus_areas=json.loads(row["focus_areas_json"]),
            generated_at=datetime.fromisoformat(row["generated_at"]),
        )
