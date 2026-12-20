"""Tests for glossary CRUD/reuse and verified query TF-IDF retrieval."""

from __future__ import annotations

from pathlib import Path

from app.db.app_db import AppDatabase, utcnow_iso
from app.services.glossary import GlossaryService
from app.services.verified_queries import VerifiedQueryService


def _seed_dataset(db: AppDatabase, ds_id: str = "ds_1") -> None:
    db.execute(
        """
        INSERT INTO datasets (id, owner_session_id, name, source_type, db_path, schema_json, schema_hash, created_at)
        VALUES (?, 'g:1', 'Test', 'sample', '/tmp/x.sqlite', '[]', 'abc', ?)
        """,
        (ds_id, utcnow_iso()),
    )


def test_glossary_crud_and_matching(tmp_path: Path) -> None:
    db = AppDatabase(tmp_path / "app.sqlite")
    _seed_dataset(db)
    gs = GlossaryService(db)

    entry = gs.upsert_entry("ds_1", "Best Customer", "Highest SUM(orders.total_amount)", source="user_choice")
    assert entry.term == "Best Customer"
    assert len(gs.list_entries("ds_1")) == 1

    # Matching works case-insensitively and handles pluralization
    matched = gs.match_question_terms("ds_1", "Who are my best customers in New York?")
    assert len(matched) == 1
    assert "total_amount" in matched[0]["definition"]

    # Upsert updates rather than duplicates
    updated_upsert = gs.upsert_entry("ds_1", "best customer", "Most delivered orders", source="user_choice")
    assert updated_upsert.id == entry.id
    assert len(gs.list_entries("ds_1")) == 1

    # Edit and delete
    edited = gs.update_entry("ds_1", entry.id, definition="Most recent order_date")
    assert edited is not None and edited.source == "user_edit"
    assert gs.delete_entry("ds_1", entry.id) is True
    assert gs.list_entries("ds_1") == []


def test_verified_query_similarity_retrieval(tmp_path: Path) -> None:
    db = AppDatabase(tmp_path / "app.sqlite")
    _seed_dataset(db)
    vq = VerifiedQueryService(db)

    vq.save_verified("ds_1", "Total revenue by city", "SELECT city, SUM(total_amount) FROM orders JOIN customers ON orders.customer_id = customers.customer_id GROUP BY city")
    vq.save_verified("ds_1", "Count of cancelled orders", "SELECT COUNT(*) FROM orders WHERE status = 'cancelled'")
    vq.save_verified("ds_1", "Monthly revenue trend", "SELECT strftime('%Y-%m', order_date), SUM(total_amount) FROM orders GROUP BY 1")

    results = vq.retrieve_similar("ds_1", "Show revenue by city", top_k=2)
    assert len(results) >= 1
    assert results[0]["question"] == "Total revenue by city"
