"""Routed multi-provider LLM client with automatic fallback and startup checks."""

from __future__ import annotations

from app.llm.base import (
    BUSY_MESSAGE,
    LLMAuthOrBillingError,
    LLMError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMRateLimitError,
    LLMResponse,
)
from app.llm.openrouter import OpenRouterProvider
from app.logging_config import get_logger

logger = get_logger(__name__)


class RoutedLLMProvider(LLMProvider):
    """Tries providers in order: primary Gemini -> fallback Gemini -> OpenRouter (:free)."""

    provider_name = "router"

    def __init__(self, providers: list[LLMProvider]) -> None:
        self.providers = providers
        self.last_used_label: str = ""

    @property
    def active_providers(self) -> list[LLMProvider]:
        return [p for p in self.providers if p.is_configured]

    @property
    def is_configured(self) -> bool:
        return len(self.active_providers) > 0

    def startup_check(self) -> tuple[list[str], list[str]]:
        configured: list[str] = []
        warnings: list[str] = []
        for p in self.providers:
            if isinstance(p, OpenRouterProvider) and p.rejected_reason:
                warnings.append(p.rejected_reason)
                continue
            if p.is_configured:
                configured.append(p.label)
        if not configured:
            warnings.append(
                "No LLM provider is fully configured. Set GEMINI_API_KEY + GEMINI_MODEL "
                "(and optionally GEMINI_FALLBACK_MODEL or OPENROUTER_API_KEY + :free OPENROUTER_MODEL) in .env."
            )
        logger.info(
            "LLM provider startup check",
            extra={"extra_fields": {"configured_providers": configured, "warnings": warnings}},
        )
        return configured, warnings

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
    ) -> LLMResponse:
        candidates = self.active_providers
        if not candidates:
            raise LLMNotConfiguredError(
                "No AI provider is configured. Add GEMINI_API_KEY and GEMINI_MODEL in your .env file."
            )

        last_err: Exception | None = None
        for idx, provider in enumerate(candidates):
            try:
                resp = provider.generate(
                    system_prompt,
                    user_prompt,
                    json_mode=json_mode,
                    temperature=temperature,
                )
                self.last_used_label = f"{resp.provider}:{resp.model}"
                if idx > 0:
                    logger.info(
                        "LLM fallback succeeded",
                        extra={"extra_fields": {"provider": self.last_used_label, "fallback_index": idx}},
                    )
                return resp
            except LLMAuthOrBillingError as exc:
                last_err = exc
                logger.warning(
                    "Skipping LLM provider due to auth/billing error",
                    extra={"extra_fields": {"provider": provider.label, "status_code": exc.status_code}},
                )
                continue
            except LLMRateLimitError as exc:
                last_err = exc
                logger.warning(
                    "LLM provider rate-limited; falling back to next provider",
                    extra={"extra_fields": {"provider": provider.label}},
                )
                continue
            except LLMError as exc:
                last_err = exc
                logger.warning(
                    "LLM provider error; falling back to next provider",
                    extra={"extra_fields": {"provider": provider.label}},
                )
                continue

        logger.error(
            "All configured LLM providers failed",
            extra={"extra_fields": {"attempted": [p.label for p in candidates], "last_error_type": type(last_err).__name__}},
        )
        raise LLMRateLimitError(BUSY_MESSAGE) from last_err
