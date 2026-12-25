"""Provider-agnostic LLM interface and error hierarchy."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

BUSY_MESSAGE = "The AI is busy. Please try again in a few minutes."


class LLMError(Exception):
    """Base error for LLM operations."""


class LLMNotConfiguredError(LLMError):
    """Raised when no API key or model is configured for the selected provider."""


class LLMRateLimitError(LLMError):
    """Raised when the provider returns 429 / quota exhausted."""

    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class LLMAuthOrBillingError(LLMError):
    """Raised on 401/402 (invalid key or billing required). Router skips without retrying."""

    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProvider(ABC):
    """Abstract interface so Gemini, OpenRouter, Groq, or any other provider plugs in cleanly."""

    provider_name: str = "unknown"
    model: str = ""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials and valid model name are configured."""

    @property
    def label(self) -> str:
        return f"{self.provider_name}:{self.model}" if self.model else self.provider_name

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Send a prompt and return raw text response."""
