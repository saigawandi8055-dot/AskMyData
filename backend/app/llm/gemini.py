"""Gemini free-tier LLM provider via REST API with 429 backoff."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.llm.base import (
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
        model: str = "gemini-2.5-flash",
        max_retries: int = 3,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key.strip()
        self.model = model.strip() or "gemini-2.5-flash"
        self.max_retries = max(1, max_retries)
        self.timeout_seconds = timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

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
                "GEMINI_API_KEY is not set. Add it to your .env file to enable live AI queries."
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
                    extra={"extra_fields": {"attempt": attempt, "error": str(exc)}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError("Could not reach the Gemini API. Please retry shortly.") from exc

            if resp.status_code == 429:
                retry_after_hdr = resp.headers.get("Retry-After")
                retry_after = float(retry_after_hdr) if retry_after_hdr and retry_after_hdr.isdigit() else float(2**attempt)
                logger.warning(
                    "Gemini rate limit (429)",
                    extra={"extra_fields": {"attempt": attempt, "retry_after": retry_after}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(retry_after, 10.0))
                    continue
                raise LLMRateLimitError(
                    "The free-tier AI quota is temporarily rate-limited. Please wait a minute and try again.",
                    retry_after_seconds=retry_after,
                )

            if resp.status_code >= 500:
                logger.warning(
                    "Gemini server error",
                    extra={"extra_fields": {"status": resp.status_code, "attempt": attempt}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError("The AI provider returned a temporary server error. Please retry.")

            if resp.status_code >= 400:
                raise LLMError(f"AI provider rejected the request (HTTP {resp.status_code}).")

            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMError("AI provider returned no candidates.")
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
