"""Central application metadata SQLite database (users, datasets, glossary, history, cache, metrics)."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    password_hash TEXT,
    auth_provider TEXT NOT NULL DEFAULT 'local',
    email_verified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS email_tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    purpose TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS study_documents (
    id TEXT PRIMARY KEY,
    owner_session_id TEXT NOT NULL,
    user_id TEXT,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    page_count INTEGER NOT NULL DEFAULT 0,
    pages_json TEXT NOT NULL,
    analysis_study_json TEXT,
    analysis_work_json TEXT,
    created_at TEXT NOT NULL,
    expires_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_study_docs_owner ON study_documents(owner_session_id);
CREATE INDEX IF NOT EXISTS idx_study_docs_user ON study_documents(user_id);

CREATE TABLE IF NOT EXISTS study_glossary_entries (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    term TEXT NOT NULL,
    term_normalized TEXT NOT NULL,
    definition TEXT NOT NULL,
    source_pages_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'ai_extracted',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(document_id, term_normalized),
    FOREIGN KEY(document_id) REFERENCES study_documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS study_chat_messages (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    owner_session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations_json TEXT NOT NULL DEFAULT '[]',
    has_image INTEGER NOT NULL DEFAULT 0,
    image_name TEXT,
    basic_mode INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(document_id) REFERENCES study_documents(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_study_chat_doc ON study_chat_messages(document_id, created_at ASC);

CREATE TABLE IF NOT EXISTS study_chat_cache (
    cache_key TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(document_id) REFERENCES study_documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY,
    owner_session_id TEXT NOT NULL,
    user_id TEXT,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0,
    db_path TEXT NOT NULL,
    schema_json TEXT NOT NULL,
    schema_hash TEXT NOT NULL,
    relationships_json TEXT NOT NULL DEFAULT '[]',
    total_rows INTEGER NOT NULL DEFAULT 0,
    table_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    expires_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_datasets_owner ON datasets(owner_session_id);
CREATE INDEX IF NOT EXISTS idx_datasets_user ON datasets(user_id);
CREATE INDEX IF NOT EXISTS idx_datasets_expires ON datasets(expires_at);

CREATE TABLE IF NOT EXISTS glossary_entries (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    term TEXT NOT NULL,
    term_normalized TEXT NOT NULL,
    definition TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(dataset_id, term_normalized),
    FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_glossary_dataset ON glossary_entries(dataset_id);

CREATE TABLE IF NOT EXISTS pending_clarifications (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    owner_session_id TEXT NOT NULL,
    question TEXT NOT NULL,
    terms_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0,
    previous_context TEXT,
    FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS query_history (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    owner_session_id TEXT NOT NULL,
    question TEXT NOT NULL,
    status TEXT NOT NULL,
    sql TEXT,
    explanation TEXT,
    assumptions_json TEXT NOT NULL DEFAULT '[]',
    confidence REAL,
    confidence_label TEXT,
    columns_json TEXT NOT NULL DEFAULT '[]',
    rows_json TEXT NOT NULL DEFAULT '[]',
    row_count INTEGER NOT NULL DEFAULT 0,
    truncated INTEGER NOT NULL DEFAULT 0,
    execution_time_ms REAL NOT NULL DEFAULT 0,
    chart_json TEXT,
    warnings_json TEXT NOT NULL DEFAULT '[]',
    applied_glossary_json TEXT NOT NULL DEFAULT '[]',
    repair_attempts INTEGER NOT NULL DEFAULT 0,
    llm_calls INTEGER NOT NULL DEFAULT 0,
    cached INTEGER NOT NULL DEFAULT 0,
    message TEXT,
    feedback TEXT,
    feedback_note TEXT,
    answered_without_ai INTEGER NOT NULL DEFAULT 0,
    demo_answer INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_history_dataset ON query_history(dataset_id, created_at DESC);

CREATE TABLE IF NOT EXISTS verified_queries (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    question TEXT NOT NULL,
    sql TEXT NOT NULL,
    explanation TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_verified_dataset ON verified_queries(dataset_id);

CREATE TABLE IF NOT EXISTS feedback_entries (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    history_id TEXT NOT NULL,
    question TEXT NOT NULL,
    sql TEXT,
    verdict TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS query_cache (
    cache_key TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS session_quota (
    session_id TEXT NOT NULL,
    quota_date TEXT NOT NULL,
    llm_calls INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(session_id, quota_date)
);

CREATE TABLE IF NOT EXISTS metrics_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    latency_ms REAL,
    llm_calls INTEGER NOT NULL DEFAULT 0,
    provider_label TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_metrics_type ON metrics_events(event_type);
"""


class AppDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(SCHEMA_SQL)
                # Safe additive migrations for pre-existing SQLite metadata DBs
                self._ensure_column(conn, "users", "email_verified", "INTEGER NOT NULL DEFAULT 0")
                self._ensure_column(conn, "metrics_events", "provider_label", "TEXT")
                self._ensure_column(conn, "pending_clarifications", "previous_context", "TEXT")
                self._ensure_column(conn, "query_history", "answered_without_ai", "INTEGER NOT NULL DEFAULT 0")
                self._ensure_column(conn, "query_history", "demo_answer", "INTEGER NOT NULL DEFAULT 0")
                conn.commit()
            finally:
                conn.close()

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
        existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = self._connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        with self.connection() as conn:
            conn.execute(sql, params)

    def fetch_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row is not None else None

    def fetch_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def json_dumps(self, value: Any) -> str:
        return json.dumps(value, default=str)
