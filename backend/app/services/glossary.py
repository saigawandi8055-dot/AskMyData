"""Per-dataset business glossary CRUD and term matching."""

from __future__ import annotations

import re
import uuid

from app.db.app_db import AppDatabase, utcnow_iso
from app.models.schemas import GlossaryEntry


def normalize_term(term: str) -> str:
    return re.sub(r"\s+", " ", term.strip().lower())


def _row_to_entry(row: dict) -> GlossaryEntry:
    return GlossaryEntry(
        id=row["id"],
        dataset_id=row["dataset_id"],
        term=row["term"],
        definition=row["definition"],
        source=row["source"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class GlossaryService:
    def __init__(self, db: AppDatabase) -> None:
        self.db = db

    def list_entries(self, dataset_id: str) -> list[GlossaryEntry]:
        rows = self.db.fetch_all(
            "SELECT * FROM glossary_entries WHERE dataset_id = ? ORDER BY updated_at DESC",
            (dataset_id,),
        )
        return [_row_to_entry(r) for r in rows]

    def get_entry(self, dataset_id: str, entry_id: str) -> GlossaryEntry | None:
        row = self.db.fetch_one(
            "SELECT * FROM glossary_entries WHERE dataset_id = ? AND id = ?",
            (dataset_id, entry_id),
        )
        return _row_to_entry(row) if row else None

    def upsert_entry(
        self,
        dataset_id: str,
        term: str,
        definition: str,
        source: str = "user_choice",
    ) -> GlossaryEntry:
        clean_term = term.strip()
        norm = normalize_term(clean_term)
        now = utcnow_iso()
        existing = self.db.fetch_one(
            "SELECT * FROM glossary_entries WHERE dataset_id = ? AND term_normalized = ?",
            (dataset_id, norm),
        )
        if existing:
            self.db.execute(
                """
                UPDATE glossary_entries
                SET term = ?, definition = ?, source = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_term, definition.strip(), source, now, existing["id"]),
            )
            updated = self.db.fetch_one("SELECT * FROM glossary_entries WHERE id = ?", (existing["id"],))
            assert updated is not None
            return _row_to_entry(updated)

        entry_id = f"gl_{uuid.uuid4().hex[:10]}"
        self.db.execute(
            """
            INSERT INTO glossary_entries (id, dataset_id, term, term_normalized, definition, source, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (entry_id, dataset_id, clean_term, norm, definition.strip(), source, now, now),
        )
        row = self.db.fetch_one("SELECT * FROM glossary_entries WHERE id = ?", (entry_id,))
        assert row is not None
        return _row_to_entry(row)

    def update_entry(
        self,
        dataset_id: str,
        entry_id: str,
        term: str | None = None,
        definition: str | None = None,
    ) -> GlossaryEntry | None:
        existing = self.db.fetch_one(
            "SELECT * FROM glossary_entries WHERE dataset_id = ? AND id = ?",
            (dataset_id, entry_id),
        )
        if not existing:
            return None
        new_term = term.strip() if term is not None else existing["term"]
        new_norm = normalize_term(new_term)
        new_def = definition.strip() if definition is not None else existing["definition"]
        now = utcnow_iso()
        self.db.execute(
            """
            UPDATE glossary_entries
            SET term = ?, term_normalized = ?, definition = ?, source = 'user_edit', updated_at = ?
            WHERE id = ? AND dataset_id = ?
            """,
            (new_term, new_norm, new_def, now, entry_id, dataset_id),
        )
        updated = self.db.fetch_one("SELECT * FROM glossary_entries WHERE id = ?", (entry_id,))
        return _row_to_entry(updated) if updated else None

    def delete_entry(self, dataset_id: str, entry_id: str) -> bool:
        existing = self.get_entry(dataset_id, entry_id)
        if not existing:
            return False
        self.db.execute(
            "DELETE FROM glossary_entries WHERE dataset_id = ? AND id = ?",
            (dataset_id, entry_id),
        )
        return True

    def match_question_terms(self, dataset_id: str, question: str) -> list[dict[str, str]]:
        """Return glossary definitions whose normalized term appears in the question (word-boundary match)."""
        entries = self.list_entries(dataset_id)
        q_norm = normalize_term(question)
        matched: list[dict[str, str]] = []
        for entry in entries:
            term_norm = normalize_term(entry.term)
            if not term_norm:
                continue
            pattern = r"\b" + re.escape(term_norm) + r"s?\b"
            if re.search(pattern, q_norm):
                matched.append(
                    {"term": entry.term, "definition": entry.definition, "source": entry.source}
                )
        return matched

    def as_prompt_list(self, dataset_id: str) -> list[dict[str, str]]:
        return [
            {"term": e.term, "definition": e.definition}
            for e in self.list_entries(dataset_id)
        ]

    def glossary_hash(self, dataset_id: str) -> str:
        import hashlib

        entries = sorted(
            [(normalize_term(e.term), e.definition) for e in self.list_entries(dataset_id)]
        )
        return hashlib.sha256(str(entries).encode("utf-8")).hexdigest()[:16]
