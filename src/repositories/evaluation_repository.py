"""SQLite-backed repository for QAEvaluation entities."""
from __future__ import annotations

import json
from datetime import datetime

import sqlite_utils

from src.models.evaluation import DimensionScore, QAEvaluation
from src.repositories.base import BaseRepository
from src.utils.logger import get_logger

logger = get_logger(__name__)


class EvaluationRepository(BaseRepository[QAEvaluation]):
    def __init__(self, db: sqlite_utils.Database) -> None:
        self._table = db["evaluations"]

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    def save(self, evaluation: QAEvaluation) -> None:
        self._table.upsert(
            {
                "call_id": evaluation.call_id,
                "rep_id": evaluation.rep_id,
                "call_type": evaluation.call_type,
                "duration_seconds": evaluation.duration_seconds,
                "overall_score": evaluation.overall_score,
                "dimension_scores_json": json.dumps(
                    [d.model_dump() for d in evaluation.dimension_scores]
                ),
                "summary": evaluation.summary,
                "created_at": evaluation.created_at.isoformat(),
            },
            pk="call_id",
        )
        logger.info("Saved evaluation: %s", evaluation.call_id)

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def get_by_id(self, call_id: str) -> QAEvaluation | None:
        try:
            row = self._table.get(call_id)
            return self._to_model(row)
        except Exception:
            return None

    def list_all(self) -> list[QAEvaluation]:
        rows = list(self._table.rows_where(order_by="created_at desc"))
        return [self._to_model(r) for r in rows]

    def list_by_rep(self, rep_id: str) -> list[QAEvaluation]:
        rows = list(
            self._table.rows_where(
                "rep_id = ?", [rep_id], order_by="created_at desc"
            )
        )
        return [self._to_model(r) for r in rows]

    def list_rep_ids(self) -> list[str]:
        return sorted({row["rep_id"] for row in self._table.rows})

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    @staticmethod
    def _to_model(row: dict) -> QAEvaluation:
        dim_data = json.loads(row["dimension_scores_json"])
        return QAEvaluation(
            call_id=row["call_id"],
            rep_id=row["rep_id"],
            call_type=row["call_type"],
            duration_seconds=row["duration_seconds"],
            overall_score=row["overall_score"],
            dimension_scores=[DimensionScore(**d) for d in dim_data],
            summary=row.get("summary", ""),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
