"""Groq provider implementation (OpenAI-compatible endpoint) demonstrating drop-in swap."""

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

_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqProvider(LLMProvider):
    provider_name = "groq"

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        max_retries: int = 3,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key.strip()
        self.model = model.strip() or "llama-3.3-70b-versatile"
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
                "GROQ_API_KEY is not set. Add it to your .env file to use Groq."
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
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.post(_GROQ_URL, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 8))
                    continue
                raise LLMError("Could not reach the Groq API.") from exc

            if resp.status_code == 429:
                if attempt < self.max_retries:
                    time.sleep(min(2**attempt, 10))
                    continue
                raise LLMRateLimitError("Groq rate limit reached. Please try again shortly.")
            if resp.status_code >= 400:
                raise LLMError(f"Groq API error (HTTP {resp.status_code}).")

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
        raise LLMError("Groq request failed after retries.")
