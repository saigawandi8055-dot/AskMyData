"""OpenRouter free-tier provider (OpenAI-compatible) with strict ':free' model guard."""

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

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def is_free_openrouter_model(model: str) -> bool:
    """Strictly require OpenRouter model IDs to end with ':free' so paid models can never be used."""
    return model.strip().endswith(":free")


class OpenRouterProvider(LLMProvider):
    provider_name = "openrouter"

    def __init__(
        self,
        api_key: str,
        model: str,
        referer: str = "http://localhost:3000",
        app_title: str = "AskMyData",
        max_retries: int = 2,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key.strip()
        self.model = model.strip()
        self.referer = referer.strip() or "http://localhost:3000"
        self.app_title = app_title.strip() or "AskMyData"
        self.max_retries = max(1, max_retries)
        self.timeout_seconds = timeout_seconds
        self.rejected_reason: str | None = None

        if self._api_key and self.model and not is_free_openrouter_model(self.model):
            self.rejected_reason = (
                f"OpenRouter model '{self.model}' rejected: model ID must end with ':free' "
                "to prevent accidental paid usage."
            )
            logger.warning(self.rejected_reason)

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key and self.model and is_free_openrouter_model(self.model))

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
                self.rejected_reason
                or "OpenRouter is not configured (requires OPENROUTER_API_KEY and a ':free' OPENROUTER_MODEL)."
            )

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": self.referer,
            "X-Title": self.app_title,
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.post(_OPENROUTER_URL, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                logger.warning(
                    "OpenRouter HTTP error",
                    extra={"extra_fields": {"provider": self.label, "attempt": attempt}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError("Could not reach OpenRouter API.") from exc

            if resp.status_code in {401, 402}:
                raise LLMAuthOrBillingError(
                    f"OpenRouter rejected credentials or billing (HTTP {resp.status_code}).",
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
                    "OpenRouter rate limit (429)",
                    extra={"extra_fields": {"provider": self.label, "attempt": attempt}},
                )
                if attempt < self.max_retries:
                    time.sleep(min(retry_after, 10.0))
                    continue
                raise LLMRateLimitError(
                    f"OpenRouter rate limit reached for {self.model}.",
                    retry_after_seconds=retry_after,
                )

            if resp.status_code >= 500:
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError(f"OpenRouter server error (HTTP {resp.status_code}).")

            if resp.status_code >= 400:
                raise LLMError(f"OpenRouter rejected request (HTTP {resp.status_code}).")

            data = resp.json()
            text = data["choices"][0]["message"]["content"].strip()
            usage = data.get("usage") or {}
            return LLMResponse(
                text=text,
                model=self.model,
                provider=self.provider_name,
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
            )

        raise LLMError("OpenRouter request failed after retries.")
