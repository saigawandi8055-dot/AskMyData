"""Query result caching keyed by dataset + schema + glossary + normalized question."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from app.db.app_db import AppDatabase, utcnow_iso


def build_cache_key(
    dataset_id: str,
    schema_hash: str,
    glossary_hash: str,
    question: str,
) -> str:
    norm_q = re.sub(r"\s+", " ", question.strip().lower())
    raw = f"{dataset_id}|{schema_hash}|{glossary_hash}|{norm_q}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class QueryCacheService:
    def __init__(self, db: AppDatabase) -> None:
        self.db = db

    def get(self, cache_key: str) -> dict[str, Any] | None:
        row = self.db.fetch_one(
            "SELECT response_json FROM query_cache WHERE cache_key = ?",
            (cache_key,),
        )
        if not row:
            return None
        try:
            return json.loads(row["response_json"])
        except json.JSONDecodeError:
            return None

    def set(self, cache_key: str, dataset_id: str, response_dict: dict[str, Any]) -> None:
        self.db.execute(
            """
            INSERT OR REPLACE INTO query_cache (cache_key, dataset_id, response_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (cache_key, dataset_id, json.dumps(response_dict, default=str), utcnow_iso()),
        )

    def invalidate_dataset(self, dataset_id: str) -> None:
        self.db.execute("DELETE FROM query_cache WHERE dataset_id = ?", (dataset_id,))
