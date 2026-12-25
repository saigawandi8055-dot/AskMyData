"""SQLite-backed observability metrics for /metrics and in-app stats."""

from __future__ import annotations

from app.db.app_db import AppDatabase, utcnow_iso
from app.models.schemas import MetricsSnapshot


class MetricsService:
    def __init__(self, db: AppDatabase) -> None:
        self.db = db

    def record(
        self,
        event_type: str,
        latency_ms: float | None = None,
        llm_calls: int = 0,
        provider_label: str | None = None,
    ) -> None:
        self.db.execute(
            """
            INSERT INTO metrics_events (event_type, latency_ms, llm_calls, provider_label, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (event_type, latency_ms, llm_calls, provider_label, utcnow_iso()),
        )

    def snapshot(self) -> MetricsSnapshot:
        counts_rows = self.db.fetch_all(
            "SELECT event_type, COUNT(*) AS cnt FROM metrics_events GROUP BY event_type"
        )
        counts = {r["event_type"]: int(r["cnt"]) for r in counts_rows}

        agg = self.db.fetch_one(
            """
            SELECT
                COALESCE(AVG(CASE WHEN latency_ms IS NOT NULL THEN latency_ms END), 0.0) AS avg_latency,
                COALESCE(SUM(llm_calls), 0) AS total_llm
            FROM metrics_events
            """
        )
        provider_rows = self.db.fetch_all(
            """
            SELECT provider_label, COALESCE(SUM(llm_calls), COUNT(*)) AS cnt
            FROM metrics_events
            WHERE provider_label IS NOT NULL AND provider_label != ''
            GROUP BY provider_label
            """
        )
        provider_usage = {r["provider_label"]: int(r["cnt"]) for r in provider_rows}

        verified_row = self.db.fetch_one("SELECT COUNT(*) AS cnt FROM verified_queries")
        wrong_row = self.db.fetch_one(
            "SELECT COUNT(*) AS cnt FROM feedback_entries WHERE verdict = 'wrong'"
        )

        answers = counts.get("answer", 0)
        clarifications = counts.get("clarification", 0)
        blocked = counts.get("blocked", 0)
        unanswerable = counts.get("unanswerable", 0)
        errors = counts.get("error", 0)
        repairs = counts.get("repair", 0)
        cache_hits = counts.get("cache_hit", 0)

        return MetricsSnapshot(
            questions_total=answers + clarifications + blocked + unanswerable + errors,
            answers_total=answers,
            clarifications_total=clarifications,
            blocked_total=blocked,
            unanswerable_total=unanswerable,
            repairs_total=repairs,
            errors_total=errors,
            cache_hits_total=cache_hits,
            avg_latency_ms=round(float(agg["avg_latency"] if agg else 0.0), 2),
            llm_calls_total=int(agg["total_llm"] if agg else 0),
            verified_queries_total=int(verified_row["cnt"] if verified_row else 0),
            wrong_feedback_total=int(wrong_row["cnt"] if wrong_row else 0),
            provider_usage=provider_usage,
        )
