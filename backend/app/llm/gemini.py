"""Gemini LLM provider via Google AI Studio REST API with timeout, backoff+jitter, and specific errors."""

from __future__ import annotations

import base64
import re
import secrets
import time
from typing import Any

import httpx

from app.config import is_placeholder_value
from app.llm.base import (
    LLMAccessDeniedError,
    LLMError,
    LLMInvalidKeyError,
    LLMModelNotFoundError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMRateLimitError,
    LLMRequestRejectedError,
    LLMResponse,
    LLMServiceUnavailableError,
    LLMTimeoutError,
)
from app.logging_config import get_logger

logger = get_logger(__name__)

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _parse_retry_after(resp: httpx.Response, default_seconds: float) -> float:
    hdr = resp.headers.get("Retry-After") or resp.headers.get("retry-after")
    if hdr:
        hdr_s = hdr.strip()
        try:
            return max(0.5, float(hdr_s))
        except ValueError:
            pass
    # Google API sometimes returns retryDelay like "12s" in JSON body
    try:
        body = resp.text or ""
        m = re.search(r'"retryDelay"\s*:\s*"([0-9.]+)s"', body)
        if m:
            return max(0.5, float(m.group(1)))
    except ValueError:
        return default_seconds
    return default_seconds


def _is_daily_quota_error(resp: httpx.Response) -> bool:
    text = (resp.text or "").lower()
    return any(
        hint in text
        for hint in ("perday", "per day", "daily", "requestsperday", "per_day")
    )


def _is_invalid_key_body(resp: httpx.Response) -> bool:
    text = (resp.text or "").lower()
    return (
        "api_key_invalid" in text
        or "api key not valid" in text
        or "access_token_type_unsupported" in text
        or "api key was reported as leaked" in text
        or "api key has expired" in text
    )


class GeminiProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        max_retries: int = 3,
        timeout_seconds: float = 30.0,
        role: str = "primary",
    ) -> None:
        self._api_key = api_key.strip()
        self.model = model.strip()
        self.role = role
        self.max_retries = max(1, max_retries)
        self.timeout_seconds = timeout_seconds
        self.provider_name = "gemini" if role == "primary" else f"gemini_{role}"

    @property
    def is_configured(self) -> bool:
        return bool(
            self._api_key
            and not is_placeholder_value(self._api_key)
            and self.model
            and not is_placeholder_value(self.model)
        )

    def _backoff_delay(self, attempt: int, base: float | None = None) -> float:
        raw = base if base is not None else float(min(2**attempt, 8))
        jitter = 0.05 + (secrets.randbelow(400) / 1000.0)
        return min(raw + jitter, 10.0)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
        images: list[tuple[str, bytes]] | None = None,
        max_retries_override: int | None = None,
        timeout_override: float | None = None,
    ) -> LLMResponse:
        if not self.is_configured:
            raise LLMNotConfiguredError(
                "No AI API key or model is configured. Set GEMINI_API_KEY and GEMINI_MODEL in .env."
            )

        url = f"{_GEMINI_API_BASE}/{self.model}:generateContent"
        generation_config: dict[str, Any] = {"temperature": temperature}
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        user_parts: list[dict[str, Any]] = [{"text": user_prompt}]
        if images:
            for mime_type, raw_bytes in images:
                user_parts.append(
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": base64.b64encode(raw_bytes).decode("ascii"),
                        }
                    }
                )

        payload: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": user_parts}],
            "generationConfig": generation_config,
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }

        retries = max(1, max_retries_override) if max_retries_override is not None else self.max_retries
        timeout = timeout_override if timeout_override is not None else self.timeout_seconds
        last_err: Exception | None = None

        for attempt in range(1, retries + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.post(url, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                last_err = exc
                logger.warning(
                    "Gemini request timed out",
                    extra={"extra_fields": {"provider": self.label, "attempt": attempt, "timeout_s": timeout}},
                )
                if attempt < retries:
                    time.sleep(self._backoff_delay(attempt))
                    continue
                raise LLMTimeoutError(f"The AI is not responding (timeout on {self.model}).") from exc
            except httpx.HTTPError as exc:
                last_err = exc
                logger.warning(
                    "Gemini HTTP error",
                    extra={"extra_fields": {"provider": self.label, "attempt": attempt}},
                )
                if attempt < retries:
                    time.sleep(self._backoff_delay(attempt))
                    continue
                raise LLMError(f"The AI is not responding ({self.model}).") from exc

            if resp.status_code == 401 or (resp.status_code in {400, 403} and _is_invalid_key_body(resp)):
                raise LLMInvalidKeyError(
                    LLMInvalidKeyError.user_message,
                    status_code=resp.status_code,
                )

            if resp.status_code in {402, 403}:
                raise LLMAccessDeniedError(LLMAccessDeniedError.user_message)

            if resp.status_code == 404:
                raise LLMModelNotFoundError(
                    f"Model not found, check the model ID ({self.model})."
                )

            if resp.status_code == 429:
                daily = _is_daily_quota_error(resp)
                retry_after = _parse_retry_after(resp, float(2**attempt))
                logger.warning(
                    "Gemini rate limit (429)",
                    extra={
                        "extra_fields": {
                            "provider": self.label,
                            "attempt": attempt,
                            "retry_after": retry_after,
                            "daily_quota": daily,
                        }
                    },
                )
                if not daily and attempt < retries:
                    time.sleep(self._backoff_delay(attempt, retry_after))
                    continue
                msg = "Free limit reached, try again later"
                raise LLMRateLimitError(msg, retry_after_seconds=retry_after, is_daily_quota=daily)

            if resp.status_code >= 500:
                logger.warning(
                    "Gemini server error",
                    extra={
                        "extra_fields": {
                            "provider": self.label,
                            "status": resp.status_code,
                            "attempt": attempt,
                        }
                    },
                )
                if attempt < retries:
                    time.sleep(self._backoff_delay(attempt))
                    continue
                raise LLMServiceUnavailableError(f"The AI is not responding (HTTP {resp.status_code} on {self.model}).")

            if resp.status_code >= 400:
                raise LLMRequestRejectedError(f"Gemini rejected the request (HTTP {resp.status_code}).")

            try:
                data = resp.json()
            except ValueError as exc:
                raise LLMError("Gemini returned invalid JSON.") from exc
            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMRequestRejectedError("Gemini returned no candidates.")
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if not text or candidates[0].get("finishReason") in {"MAX_TOKENS", "SAFETY", "RECITATION"}:
                raise LLMRequestRejectedError("Gemini returned an empty or incomplete answer.")
            usage = data.get("usageMetadata") or {}
            return LLMResponse(
                text=text,
                model=self.model,
                provider=self.provider_name,
                prompt_tokens=int(usage.get("promptTokenCount") or 0),
                completion_tokens=int(usage.get("candidatesTokenCount") or 0),
            )

        raise LLMError(f"Gemini request failed: {last_err}")

    def ping(self, timeout_seconds: float = 10.0) -> LLMResponse:
        """Tiny validation call used at startup to verify key, model ID, and quota."""
        return self.generate(
            "Respond with OK.",
            "ping",
            json_mode=False,
            temperature=0.0,
            max_retries_override=1,
            timeout_override=timeout_seconds,
        )
