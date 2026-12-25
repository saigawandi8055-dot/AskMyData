"""TTL cleanup for temporary guest datasets and their SQLite files."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from app.db.app_db import AppDatabase
from app.logging_config import get_logger

logger = get_logger(__name__)


def delete_dataset_files_and_record(db: AppDatabase, dataset_id: str, db_path_str: str) -> None:
    db_path = Path(db_path_str)
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            try:
                p.unlink()
            except OSError as exc:
                logger.warning(
                    "Failed to delete dataset DB file",
                    extra={"extra_fields": {"dataset_id": dataset_id, "error": str(exc)}},
                )
    db.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))


def cleanup_expired_datasets(db: AppDatabase, now_iso: str | None = None) -> int:
    cutoff = now_iso or datetime.now(UTC).isoformat()
    expired = db.fetch_all(
        "SELECT id, db_path FROM datasets WHERE expires_at IS NOT NULL AND expires_at <= ?",
        (cutoff,),
    )
    for row in expired:
        delete_dataset_files_and_record(db, row["id"], row["db_path"])
    expired_docs = db.fetch_all(
        "SELECT id FROM study_documents WHERE expires_at IS NOT NULL AND expires_at <= ?",
        (cutoff,),
    )
    for doc in expired_docs:
        db.execute("DELETE FROM study_documents WHERE id = ?", (doc["id"],))
    if expired or expired_docs:
        logger.info(
            "Cleaned up expired temporary data",
            extra={"extra_fields": {"deleted_datasets": len(expired), "deleted_study_docs": len(expired_docs)}},
        )
    return len(expired) + len(expired_docs)
