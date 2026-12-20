"""Per-dataset isolated SQLite writer and hardened read-only query executor."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote


class QueryExecutionError(Exception):
    """Raised when SQLite execution fails safely."""


class QueryTimeoutError(QueryExecutionError):
    """Raised when query execution exceeds timeout or step limit."""


@dataclass
class QueryExecutionResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    truncated: bool
    execution_time_ms: float


# SQLite authorizer action codes allowed for read-only SELECT execution
_ALLOWED_AUTH_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}

# Disallowed functions even inside SELECT expressions
_BLOCKED_FUNCTIONS = {
    "load_extension",
    "sqlite_compileoption_get",
    "sqlite_compileoption_used",
    "sqlite_source_id",
    "sqlite_version",
    "randomblob",
    "zeroblob",
}

_BLOCKED_TABLES = {"sqlite_master", "sqlite_schema", "sqlite_temp_master", "sqlite_temp_schema"}


def _readonly_authorizer(
    action: int,
    arg1: str | None,
    arg2: str | None,
    dbname: str | None,
    source: str | None,
) -> int:
    if action not in _ALLOWED_AUTH_ACTIONS:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_READ and arg1 and arg1.lower() in _BLOCKED_TABLES:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and arg2 and arg2.lower() in _BLOCKED_FUNCTIONS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def build_readonly_uri(db_path: Path) -> str:
    resolved = db_path.resolve().as_posix()
    # Windows drive paths need leading slash: file:///C:/...
    if not resolved.startswith("/"):
        resolved = "/" + resolved
    encoded = quote(resolved, safe="/:")
    return f"file://{encoded}?mode=ro"


def execute_readonly_query(
    db_path: Path,
    sql: str,
    max_rows: int = 500,
    timeout_seconds: float = 5.0,
    progress_steps: int = 10_000,
) -> QueryExecutionResult:
    if not db_path.exists():
        raise QueryExecutionError("Dataset database file does not exist.")

    uri = build_readonly_uri(db_path)
    conn: sqlite3.Connection | None = None
    start = time.perf_counter()
    deadline = start + timeout_seconds

    def _progress_handler() -> int:
        if time.perf_counter() >= deadline:
            return 1  # abort query
        return 0

    try:
        conn = sqlite3.connect(uri, uri=True, timeout=timeout_seconds)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        conn.set_progress_handler(_progress_handler, progress_steps)
        conn.set_authorizer(_readonly_authorizer)

        cursor = conn.execute(sql)
        fetched = cursor.fetchmany(max_rows + 1)
        columns = [desc[0] for desc in (cursor.description or [])]
        truncated = len(fetched) > max_rows
        rows_raw = fetched[:max_rows]
        rows = [
            {col: _normalize_value(row[col]) for col in columns}
            for row in rows_raw
        ]
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return QueryExecutionResult(
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            execution_time_ms=round(elapsed_ms, 2),
        )
    except sqlite3.OperationalError as exc:
        msg = str(exc)
        if "interrupted" in msg.lower():
            raise QueryTimeoutError(
                f"Query exceeded the {timeout_seconds:.1f}s execution timeout."
            ) from exc
        if "not authorized" in msg.lower():
            raise QueryExecutionError("Query attempted a disallowed database operation.") from exc
        raise QueryExecutionError(msg) from exc
    except sqlite3.DatabaseError as exc:
        raise QueryExecutionError(str(exc)) from exc
    finally:
        if conn is not None:
            conn.close()


def _normalize_value(val: Any) -> Any:
    if val is None or isinstance(val, (int, float, str, bool)):
        return val
    if isinstance(val, bytes):
        return f"<{len(val)} bytes>"
    return str(val)
