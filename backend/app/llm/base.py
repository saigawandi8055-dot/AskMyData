"""Provider-agnostic LLM interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class LLMError(Exception):
    """Base error for LLM operations."""


class LLMNotConfiguredError(LLMError):
    """Raised when no API key is configured for the selected provider."""


class LLMRateLimitError(LLMError):
    """Raised when the provider returns 429 / quota exhausted."""

    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProvider(ABC):
    """Abstract interface so Gemini, Groq, or any other provider plugs in cleanly."""

    provider_name: str = "unknown"

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials are configured."""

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
