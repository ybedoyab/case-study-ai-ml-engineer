"""Tests for src/db/setup.py"""
from __future__ import annotations

from src.db.setup import init_db


class TestInitDb:
    def test_creates_evaluations_table(self, tmp_db):
        assert "evaluations" in tmp_db.table_names()

    def test_creates_coaching_summaries_table(self, tmp_db):
        assert "coaching_summaries" in tmp_db.table_names()

    def test_evaluations_table_has_expected_columns(self, tmp_db):
        cols = {col.name for col in tmp_db["evaluations"].columns}
        assert {"call_id", "rep_id", "call_type", "overall_score",
                "dimension_scores_json", "summary", "created_at"} <= cols

    def test_coaching_summaries_table_has_expected_columns(self, tmp_db):
        cols = {col.name for col in tmp_db["coaching_summaries"].columns}
        assert {"rep_id", "summary", "action_items_json", "generated_at"} <= cols

    def test_evaluations_primary_key_is_call_id(self, tmp_db):
        assert tmp_db["evaluations"].pks == ["call_id"]

    def test_idempotent_second_call_does_not_raise(self, tmp_path):
        """Calling init_db twice on the same path must not raise."""
        path = str(tmp_path / "test.db")
        init_db(path)
        init_db(path)  # should not raise

    def test_returns_database_object(self, tmp_path):
        import sqlite_utils
        db = init_db(str(tmp_path / "x.db"))
        assert isinstance(db, sqlite_utils.Database)
