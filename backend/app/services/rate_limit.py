"""Per-session sliding-window rate limiting and daily LLM call quota cap."""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import UTC, datetime

from app.db.app_db import AppDatabase
from app.models.schemas import QuotaInfo


class RateLimitExceeded(Exception):
    """Raised when per-session RPM limit is exceeded."""


class DailyQuotaExceeded(Exception):
    """Raised when per-session daily LLM call cap is exceeded."""


class SlidingWindowRateLimiter:
    def __init__(self, requests_per_minute: int = 30) -> None:
        self.rpm = requests_per_minute
        self._window_seconds = 60.0
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, session_id: str) -> None:
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            dq = self._buckets.setdefault(session_id, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.rpm:
                raise RateLimitExceeded(
                    f"Rate limit exceeded ({self.rpm} requests/minute). Please slow down briefly."
                )
            dq.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class QuotaService:
    def __init__(self, db: AppDatabase, daily_cap: int = 100) -> None:
        self.db = db
        self.daily_cap = daily_cap

    def _today(self) -> str:
        return datetime.now(UTC).strftime("%Y-%m-%d")

    def get_quota(self, session_id: str) -> QuotaInfo:
        today = self._today()
        row = self.db.fetch_one(
            "SELECT llm_calls FROM session_quota WHERE session_id = ? AND quota_date = ?",
            (session_id, today),
        )
        used = int(row["llm_calls"]) if row else 0
        return QuotaInfo(
            used_today=used,
            cap=self.daily_cap,
            remaining=max(0, self.daily_cap - used),
            reset_date=today,
        )

    def assert_available(self, session_id: str) -> QuotaInfo:
        info = self.get_quota(session_id)
        if info.remaining <= 0:
            raise DailyQuotaExceeded(
                f"Daily AI call limit ({self.daily_cap}) reached for this session. Try again tomorrow."
            )
        return info

    def consume(self, session_id: str, calls: int) -> QuotaInfo:
        if calls <= 0:
            return self.get_quota(session_id)
        today = self._today()
        self.db.execute(
            """
            INSERT INTO session_quota (session_id, quota_date, llm_calls)
            VALUES (?, ?, ?)
            ON CONFLICT(session_id, quota_date)
            DO UPDATE SET llm_calls = llm_calls + excluded.llm_calls
            """,
            (session_id, today, calls),
        )
        return self.get_quota(session_id)
