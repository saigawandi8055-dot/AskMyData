"""Provider-agnostic LLM interface and specific error hierarchy."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

BUSY_MESSAGE = "The AI is not responding right now. Please try again in a few minutes."

FALLBACK_HELP_SUFFIX = (
    " You can still run simple questions (row count, column names, null counts, min/max/sum/average, top values),"
    " view cached answers, browse the schema and glossary, or try again later."
)


class LLMError(Exception):
    """Base error for LLM operations."""

    reason_code: str = "LLM_ERROR"
    user_message: str = "The AI is not responding."


class LLMNotConfiguredError(LLMError):
    """Raised when no API key or model is configured."""

    reason_code = "LLM_NOT_CONFIGURED"
    user_message = "No AI API key or model is configured."


class LLMInvalidKeyError(LLMError):
    """Raised on 401/403/ACCESS_TOKEN_TYPE_UNSUPPORTED (invalid or unsupported API key)."""

    reason_code = "INVALID_KEY"
    user_message = (
        "Google rejected this API key. Create a new key in Google AI Studio "
        "(a new project may help) and test it with the command in the README"
    )

    def __init__(
        self,
        message: str = (
            "Google rejected this API key. Create a new key in Google AI Studio "
            "(a new project may help) and test it with the command in the README"
        ),
        status_code: int = 401,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMAuthOrBillingError(LLMInvalidKeyError):
    """Backwards-compatible alias for auth/billing failures."""


class LLMModelNotFoundError(LLMError):
    """Raised on 404 (selected model ID does not exist)."""

    reason_code = "MODEL_NOT_FOUND"
    user_message = "Model not found, check the model ID"


class LLMTimeoutError(LLMError):
    """Raised when a model call exceeds its hard timeout."""

    reason_code = "TIMEOUT"
    user_message = "The AI is not responding"


class LLMRateLimitError(LLMError):
    """Raised when the provider returns 429 / quota exhausted."""

    reason_code = "QUOTA_EXHAUSTED"
    user_message = "Free limit reached, try again later"

    def __init__(
        self,
        message: str = "Free limit reached, try again later",
        retry_after_seconds: float | None = None,
        is_daily_quota: bool = False,
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds
        self.is_daily_quota = is_daily_quota


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    wait_seconds: float = 0.0


class LLMProvider(ABC):
    """Abstract interface so Gemini (or any future provider) plugs in cleanly."""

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
