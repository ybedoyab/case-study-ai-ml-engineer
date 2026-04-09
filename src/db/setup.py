"""
Database initialisation. Call init_db() once at startup.
All table schemas are defined here — never scattered across repositories.
"""
from __future__ import annotations

import sqlite3

import sqlite_utils

from src.utils.logger import get_logger

logger = get_logger(__name__)


def init_db(path: str) -> sqlite_utils.Database:
    """Create tables if they do not exist; return the open database handle."""
    # check_same_thread=False is required because Streamlit serves requests
    # from multiple threads while @st.cache_resource holds a single connection.
    conn = sqlite3.connect(path, check_same_thread=False)
    db = sqlite_utils.Database(conn)

    if "evaluations" not in db.table_names():
        db["evaluations"].create(
            {
                "call_id": str,
                "rep_id": str,
                "call_type": str,
                "duration_seconds": int,
                "overall_score": float,
                "dimension_scores_json": str,
                "summary": str,
                "created_at": str,
            },
            pk="call_id",
        )
        db["evaluations"].create_index(["rep_id"])
        db["evaluations"].create_index(["call_type"])
        logger.info("Created table: evaluations")

    if "coaching_summaries" not in db.table_names():
        db["coaching_summaries"].create(
            {
                "id": int,
                "rep_id": str,
                "summary": str,
                "action_items_json": str,
                "strengths_json": str,
                "focus_areas_json": str,
                "generated_at": str,
            },
            pk="id",
        )
        db["coaching_summaries"].create_index(["rep_id"])
        logger.info("Created table: coaching_summaries")

    return db
