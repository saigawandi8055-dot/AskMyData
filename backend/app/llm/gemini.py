"""Gemini free-tier LLM provider via Google AI Studio REST API with 429 exponential backoff."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.llm.base import (
    LLMAuthOrBillingError,
    LLMError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMRateLimitError,
    LLMResponse,
)
from app.logging_config import get_logger

logger = get_logger(__name__)

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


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
        self.max_retries = max(1, max_retries)
        self.timeout_seconds = timeout_seconds
        self.provider_name = "gemini" if role == "primary" else "gemini_fallback"

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key and self.model)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
    ) -> LLMResponse:
        if not self.is_configured:
            raise LLMNotConfiguredError(
                f"{self.provider_name} is not configured (requires GEMINI_API_KEY and model env var)."
            )

        url = f"{_GEMINI_API_BASE}/{self.model}:generateContent"
        generation_config: dict[str, Any] = {"temperature": temperature}
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": generation_config,
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }

        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.post(url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                last_err = exc
                logger.warning(
                    "Gemini HTTP error",
                    extra={"extra_fields": {"provider": self.label, "attempt": attempt}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError(f"Could not reach Gemini ({self.model}).") from exc

            if resp.status_code in {401, 402}:
                raise LLMAuthOrBillingError(
                    f"Gemini rejected credentials or billing (HTTP {resp.status_code}).",
                    status_code=resp.status_code,
                )

            if resp.status_code == 429:
                retry_after_hdr = resp.headers.get("Retry-After")
                retry_after = (
                    float(retry_after_hdr)
                    if retry_after_hdr and retry_after_hdr.isdigit()
                    else float(2**attempt)
                )
                logger.warning(
                    "Gemini rate limit (429)",
                    extra={
                        "extra_fields": {
                            "provider": self.label,
                            "attempt": attempt,
                            "retry_after": retry_after,
                        }
                    },
                )
                if attempt < self.max_retries:
                    time.sleep(min(retry_after, 10.0))
                    continue
                raise LLMRateLimitError(
                    f"Gemini quota exhausted for {self.model}.",
                    retry_after_seconds=retry_after,
                )

            if resp.status_code >= 500:
                logger.warning(
                    "Gemini server error",
                    extra={"extra_fields": {"provider": self.label, "status": resp.status_code, "attempt": attempt}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError(f"Gemini server error (HTTP {resp.status_code}).")

            if resp.status_code >= 400:
                raise LLMError(f"Gemini rejected the request (HTTP {resp.status_code}).")

            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMError("Gemini returned no candidates.")
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts).strip()
            usage = data.get("usageMetadata") or {}
            return LLMResponse(
                text=text,
                model=self.model,
                provider=self.provider_name,
                prompt_tokens=int(usage.get("promptTokenCount") or 0),
                completion_tokens=int(usage.get("candidatesTokenCount") or 0),
            )

        raise LLMError(f"Gemini request failed: {last_err}")
