"""Verified question-SQL pair storage and TF-IDF keyword similarity retrieval (embedding-free)."""

from __future__ import annotations

import math
import re
import uuid
from collections import Counter

from app.db.app_db import AppDatabase, utcnow_iso

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "of", "for",
    "to", "and", "or", "by", "what", "which", "who", "how", "many", "much", "show",
    "me", "my", "list", "get", "give", "with", "from", "all",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]


def _tfidf_cosine_similarity(query: str, docs: list[str]) -> list[float]:
    if not docs:
        return []
    q_tokens = _tokenize(query)
    doc_tokens = [_tokenize(d) for d in docs]
    all_docs = doc_tokens + [q_tokens]
    n_docs = len(all_docs)

    df: Counter[str] = Counter()
    for tokens in all_docs:
        for tok in set(tokens):
            df[tok] += 1

    def to_vec(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        vec: dict[str, float] = {}
        for tok, count in tf.items():
            idf = math.log((1 + n_docs) / (1 + df[tok])) + 1.0
            vec[tok] = (1 + math.log(count)) * idf
        return vec

    q_vec = to_vec(q_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
    if q_norm == 0:
        return [0.0] * len(docs)

    scores: list[float] = []
    for tokens in doc_tokens:
        d_vec = to_vec(tokens)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
        if d_norm == 0:
            scores.append(0.0)
            continue
        dot = sum(val * d_vec.get(tok, 0.0) for tok, val in q_vec.items())
        scores.append(dot / (q_norm * d_norm))
    return scores


class VerifiedQueryService:
    def __init__(self, db: AppDatabase) -> None:
        self.db = db

    def save_verified(self, dataset_id: str, question: str, sql: str, explanation: str = "") -> str:
        existing = self.db.fetch_one(
            "SELECT id FROM verified_queries WHERE dataset_id = ? AND lower(question) = lower(?)",
            (dataset_id, question.strip()),
        )
        now = utcnow_iso()
        if existing:
            self.db.execute(
                "UPDATE verified_queries SET sql = ?, explanation = ?, created_at = ? WHERE id = ?",
                (sql, explanation, now, existing["id"]),
            )
            return existing["id"]
        vid = f"vq_{uuid.uuid4().hex[:10]}"
        self.db.execute(
            """
            INSERT INTO verified_queries (id, dataset_id, question, sql, explanation, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (vid, dataset_id, question.strip(), sql, explanation, now),
        )
        return vid

    def retrieve_similar(self, dataset_id: str, question: str, top_k: int = 3) -> list[dict[str, str]]:
        rows = self.db.fetch_all(
            "SELECT question, sql, explanation FROM verified_queries WHERE dataset_id = ?",
            (dataset_id,),
        )
        if not rows:
            return []
        scores = _tfidf_cosine_similarity(question, [r["question"] for r in rows])
        ranked = sorted(zip(scores, rows, strict=True), key=lambda pair: pair[0], reverse=True)
        return [
            {"question": r["question"], "sql": r["sql"], "explanation": r["explanation"]}
            for score, r in ranked[:top_k]
            if score > 0.05
        ]

    def list_wrong_feedback(self, dataset_id: str | None = None) -> list[dict]:
        if dataset_id:
            return self.db.fetch_all(
                """
                SELECT id, dataset_id, history_id, question, sql, verdict, note, created_at
                FROM feedback_entries
                WHERE dataset_id = ? AND verdict = 'wrong'
                ORDER BY created_at DESC
                """,
                (dataset_id,),
            )
        return self.db.fetch_all(
            """
            SELECT id, dataset_id, history_id, question, sql, verdict, note, created_at
            FROM feedback_entries
            WHERE verdict = 'wrong'
            ORDER BY created_at DESC
            LIMIT 100
            """
        )
