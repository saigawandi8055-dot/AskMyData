"""Gemini model-chain router with per-model quota tracking, circuit breaker, and brief RPM queue."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.llm.base import (
    LLMError,
    LLMInvalidKeyError,
    LLMModelNotFoundError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMRateLimitError,
    LLMResponse,
    LLMTimeoutError,
)
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class _ModelState:
    role: str
    model: str
    provider_name: str
    configured: bool
    state: str = "healthy"  # healthy | cooling_down | failing | unconfigured
    last_reason: str = ""
    consecutive_failures: int = 0
    cooldown_until: float = 0.0
    daily_used: int = 0
    daily_cap: int = 100
    quota_date: str = ""
    minute_calls: deque[float] = field(default_factory=deque)

    def refresh_day(self) -> None:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        if self.quota_date != today:
            self.quota_date = today
            self.daily_used = 0

    def prune_minute(self, now: float) -> None:
        cutoff = now - 60.0
        while self.minute_calls and self.minute_calls[0] <= cutoff:
            self.minute_calls.popleft()


class RoutedLLMProvider(LLMProvider):
    """Tries configured Gemini models in order: primary -> fallback -> optional fallback_2."""

    provider_name = "gemini"

    def __init__(
        self,
        providers: list[LLMProvider],
        *,
        failure_threshold: int = 2,
        cooldown_seconds: float = 60.0,
        queue_max_wait_seconds: float = 20.0,
        rpm_per_model: int = 15,
        daily_quota_per_model: int = 100,
    ) -> None:
        self.providers = providers
        self.failure_threshold = max(1, failure_threshold)
        self.cooldown_seconds = max(5.0, cooldown_seconds)
        self.queue_max_wait_seconds = max(0.0, queue_max_wait_seconds)
        self.rpm_per_model = max(1, rpm_per_model)
        self.daily_quota_per_model = max(1, daily_quota_per_model)
        self.last_used_label: str = ""
        self.last_wait_seconds: float = 0.0
        self._lock = threading.Lock()
        self._states: dict[str, _ModelState] = {}
        for idx, p in enumerate(providers):
            role = getattr(p, "role", f"model_{idx}")
            key = p.label
            self._states[key] = _ModelState(
                role=role,
                model=p.model,
                provider_name=p.provider_name,
                configured=p.is_configured,
                state="healthy" if p.is_configured else "unconfigured",
                daily_cap=self.daily_quota_per_model,
                quota_date=datetime.now(UTC).strftime("%Y-%m-%d"),
            )

    @property
    def active_providers(self) -> list[LLMProvider]:
        return [p for p in self.providers if p.is_configured]

    @property
    def is_configured(self) -> bool:
        return len(self.active_providers) > 0

    def _get_state(self, provider: LLMProvider) -> _ModelState:
        st = self._states.get(provider.label)
        if st is None:
            st = _ModelState(
                role=getattr(provider, "role", "model"),
                model=provider.model,
                provider_name=provider.provider_name,
                configured=provider.is_configured,
                state="healthy" if provider.is_configured else "unconfigured",
                daily_cap=self.daily_quota_per_model,
                quota_date=datetime.now(UTC).strftime("%Y-%m-%d"),
            )
            self._states[provider.label] = st
        return st

    def _record_success(self, provider: LLMProvider) -> None:
        now = time.monotonic()
        with self._lock:
            st = self._get_state(provider)
            st.refresh_day()
            st.state = "healthy"
            st.last_reason = ""
            st.consecutive_failures = 0
            st.cooldown_until = 0.0
            st.daily_used += 1
            st.minute_calls.append(now)

    def _record_failure(self, provider: LLMProvider, exc: LLMError) -> None:
        now = time.monotonic()
        with self._lock:
            st = self._get_state(provider)
            st.refresh_day()
            st.consecutive_failures += 1
            st.last_reason = exc.reason_code

            if isinstance(exc, LLMInvalidKeyError):
                st.state = "failing"
                st.cooldown_until = now + max(self.cooldown_seconds, 300.0)
            elif isinstance(exc, LLMModelNotFoundError):
                st.state = "failing"
                st.cooldown_until = now + max(self.cooldown_seconds, 600.0)
            elif isinstance(exc, LLMRateLimitError):
                delay = exc.retry_after_seconds or self.cooldown_seconds
                if exc.is_daily_quota:
                    st.state = "cooling_down"
                    st.cooldown_until = now + max(delay, 3600.0)
                    st.daily_used = st.daily_cap
                else:
                    st.state = "cooling_down"
                    st.cooldown_until = now + max(delay, 5.0)
            else:
                if st.consecutive_failures >= self.failure_threshold:
                    st.state = "cooling_down"
                    st.cooldown_until = now + self.cooldown_seconds
                else:
                    st.state = "failing"

    def _is_available(self, provider: LLMProvider, now: float) -> bool:
        with self._lock:
            st = self._get_state(provider)
            st.refresh_day()
            if not provider.is_configured:
                return False
            if st.cooldown_until > now:
                return False
            if st.cooldown_until and st.cooldown_until <= now:
                # Circuit breaker recovery after cool-down
                st.state = "healthy"
                st.cooldown_until = 0.0
                st.consecutive_failures = 0
            return True

    def _wait_for_rpm_slot(self, provider: LLMProvider) -> float:
        """If the per-minute limit for this model is reached, wait briefly up to queue_max_wait_seconds."""
        waited = 0.0
        while True:
            now = time.monotonic()
            with self._lock:
                st = self._get_state(provider)
                st.prune_minute(now)
                if len(st.minute_calls) < self.rpm_per_model:
                    return waited
                oldest = st.minute_calls[0]
                needed = max(0.05, (oldest + 60.0) - now)
            if waited + needed > self.queue_max_wait_seconds:
                return -1.0  # would exceed max queue wait
            sleep_for = min(needed, 2.0)
            time.sleep(sleep_for)
            waited += sleep_for

    def estimated_queue_wait_seconds(self) -> int:
        """Estimate seconds until the next available model slot if all are at RPM limit."""
        now = time.monotonic()
        min_wait: float | None = None
        with self._lock:
            for p in self.active_providers:
                st = self._get_state(p)
                st.prune_minute(now)
                if st.cooldown_until > now:
                    continue
                if len(st.minute_calls) < self.rpm_per_model:
                    return 0
                needed = max(1.0, (st.minute_calls[0] + 60.0) - now)
                if min_wait is None or needed < min_wait:
                    min_wait = needed
        return int(round(min_wait)) if min_wait is not None else 0

    def startup_check(self, run_pings: bool = False) -> tuple[list[str], list[str]]:
        configured: list[str] = []
        warnings: list[str] = []
        seen_models: set[str] = set()

        for p in self.providers:
            if not p.is_configured:
                if p.model:
                    warnings.append(f"{p.model}: Not configured (placeholder or missing key)")
                continue
            if p.model in seen_models:
                warnings.append(
                    f"Duplicate Gemini model configured: '{p.model}'. Use distinct models for independent free-tier quotas."
                )
            seen_models.add(p.model)
            configured.append(p.label)

            if run_pings and hasattr(p, "ping"):
                try:
                    p.ping()
                    self._record_success(p)
                    logger.info(
                        "Startup model check passed",
                        extra={"extra_fields": {"model": p.model, "role": getattr(p, "role", "primary"), "status": "healthy"}},
                    )
                except LLMInvalidKeyError as exc:
                    self._record_failure(p, exc)
                    warnings.append(f"{p.model}: invalid API key")
                    logger.warning("Startup model check failed", extra={"extra_fields": {"model": p.model, "reason": "invalid key"}})
                except LLMModelNotFoundError as exc:
                    self._record_failure(p, exc)
                    warnings.append(f"{p.model}: model not found")
                    logger.warning("Startup model check failed", extra={"extra_fields": {"model": p.model, "reason": "model not found"}})
                except LLMRateLimitError as exc:
                    self._record_failure(p, exc)
                    warnings.append(f"{p.model}: quota reached")
                    logger.warning("Startup model check failed", extra={"extra_fields": {"model": p.model, "reason": "quota reached"}})
                except LLMTimeoutError as exc:
                    self._record_failure(p, exc)
                    warnings.append(f"{p.model}: timeout")
                    logger.warning("Startup model check failed", extra={"extra_fields": {"model": p.model, "reason": "timeout"}})
                except LLMError as exc:
                    self._record_failure(p, exc)
                    warnings.append(f"{p.model}: failing")
                    logger.warning("Startup model check failed", extra={"extra_fields": {"model": p.model, "reason": exc.reason_code}})

        if not configured:
            warnings.append(
                "No Gemini model is configured. Set GEMINI_API_KEY and GEMINI_MODEL in .env. "
                "Simple questions and schema browsing still work without AI."
            )
        logger.info(
            "LLM provider startup check",
            extra={"extra_fields": {"configured_models": configured, "warnings": warnings}},
        )
        return configured, warnings

    def status_snapshot(self) -> list[dict[str, Any]]:
        """Return safe per-model status without secrets."""
        now = time.monotonic()
        items: list[dict[str, Any]] = []
        with self._lock:
            for p in self.providers:
                st = self._get_state(p)
                st.refresh_day()
                st.prune_minute(now)
                display_state = st.state
                cooldown_remaining = 0
                if st.cooldown_until > now:
                    cooldown_remaining = int(round(st.cooldown_until - now))
                    if display_state == "healthy":
                        display_state = "cooling_down"
                elif st.cooldown_until and st.cooldown_until <= now:
                    st.state = "healthy"
                    st.cooldown_until = 0.0
                    st.consecutive_failures = 0
                    display_state = "healthy"

                items.append(
                    {
                        "role": st.role,
                        "model": st.model or "(not set)",
                        "state": display_state,
                        "status_label": (
                            "Not configured"
                            if display_state == "unconfigured"
                            else "Healthy"
                            if display_state == "healthy"
                            else "Cooling down"
                            if display_state == "cooling_down"
                            else "Failing"
                        ),
                        "last_reason": st.last_reason or None,
                        "message": (
                            "Not configured"
                            if display_state == "unconfigured"
                            else LLMInvalidKeyError.user_message
                            if st.last_reason == "INVALID_KEY"
                            else LLMModelNotFoundError.user_message
                            if st.last_reason == "MODEL_NOT_FOUND"
                            else LLMRateLimitError.user_message
                            if st.last_reason == "QUOTA_EXHAUSTED"
                            else LLMTimeoutError.user_message
                            if st.last_reason == "TIMEOUT"
                            else None
                        ),
                        "cooldown_seconds_remaining": cooldown_remaining,
                        "daily_remaining": max(0, st.daily_cap - st.daily_used),
                        "daily_cap": st.daily_cap,
                    }
                )
        return items

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
        images: list[tuple[str, bytes]] | None = None,
    ) -> LLMResponse:
        candidates = self.active_providers
        if not candidates:
            raise LLMNotConfiguredError(
                "No AI API key or model is configured. Set GEMINI_API_KEY and GEMINI_MODEL in .env."
            )

        now = time.monotonic()
        last_err: LLMError | None = None
        total_wait = 0.0
        attempted: list[str] = []

        for idx, provider in enumerate(candidates):
            if not self._is_available(provider, now):
                logger.info(
                    "Skipping Gemini model in cool-down",
                    extra={"extra_fields": {"provider": provider.label}},
                )
                continue

            waited = self._wait_for_rpm_slot(provider)
            if waited < 0:
                last_err = LLMRateLimitError(
                    "Today's free AI limit is reached.",
                    retry_after_seconds=float(self.queue_max_wait_seconds),
                    is_daily_quota=False,
                )
                continue
            total_wait += waited

            attempted.append(provider.label)
            try:
                call_kwargs: dict[str, Any] = {
                    "json_mode": json_mode,
                    "temperature": temperature,
                }
                if images:
                    call_kwargs["images"] = images
                resp = provider.generate(
                    system_prompt,
                    user_prompt,
                    **call_kwargs,
                )
                resp.wait_seconds = total_wait
                self._record_success(provider)
                self.last_used_label = f"{resp.provider}:{resp.model}"
                self.last_wait_seconds = total_wait
                if idx > 0:
                    logger.info(
                        "Gemini fallback model succeeded",
                        extra={"extra_fields": {"provider": self.last_used_label, "fallback_index": idx}},
                    )
                return resp
            except LLMInvalidKeyError as exc:
                self._record_failure(provider, exc)
                last_err = exc
                logger.warning(
                    "Gemini key rejected; skipping remaining models",
                    extra={"extra_fields": {"provider": provider.label}},
                )
                raise exc
            except LLMModelNotFoundError as exc:
                self._record_failure(provider, exc)
                last_err = exc
                logger.warning(
                    "Gemini model not found; trying next fallback",
                    extra={"extra_fields": {"provider": provider.label}},
                )
                continue
            except LLMRateLimitError as exc:
                self._record_failure(provider, exc)
                last_err = exc
                logger.warning(
                    "Gemini model rate-limited; trying next fallback",
                    extra={"extra_fields": {"provider": provider.label, "daily": exc.is_daily_quota}},
                )
                continue
            except LLMError as exc:
                self._record_failure(provider, exc)
                last_err = exc
                logger.warning(
                    "Gemini model error; trying next fallback",
                    extra={"extra_fields": {"provider": provider.label, "reason": exc.reason_code}},
                )
                continue

        logger.error(
            "All configured Gemini models failed or are cooling down",
            extra={
                "extra_fields": {
                    "attempted": attempted,
                    "last_error_type": type(last_err).__name__ if last_err else "AllCoolingDown",
                }
            },
        )
        if last_err is not None:
            raise last_err
        raise LLMRateLimitError(
            "Today's free AI limit is reached.",
            retry_after_seconds=self.cooldown_seconds,
            is_daily_quota=False,
        )
