"""Factory for constructing the Gemini-only RoutedLLMProvider from environment variables."""

from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.gemini import GeminiProvider
from app.llm.router import RoutedLLMProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    chain: list[LLMProvider] = [
        GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            max_retries=settings.gemini_max_retries,
            timeout_seconds=settings.gemini_timeout_seconds,
            role="primary",
        )
    ]
    if settings.gemini_fallback_model.strip():
        chain.append(
            GeminiProvider(
                api_key=settings.gemini_api_key,
                model=settings.gemini_fallback_model,
                max_retries=settings.gemini_max_retries,
                timeout_seconds=settings.gemini_timeout_seconds,
                role="fallback",
            )
        )
    if settings.gemini_fallback_model_2.strip():
        chain.append(
            GeminiProvider(
                api_key=settings.gemini_api_key,
                model=settings.gemini_fallback_model_2,
                max_retries=settings.gemini_max_retries,
                timeout_seconds=settings.gemini_timeout_seconds,
                role="fallback_2",
            )
        )
    return RoutedLLMProvider(
        chain,
        failure_threshold=settings.llm_circuit_failure_threshold,
        cooldown_seconds=settings.llm_circuit_cooldown_seconds,
        queue_max_wait_seconds=settings.llm_queue_max_wait_seconds,
        rpm_per_model=settings.llm_rpm_per_model,
        daily_quota_per_model=settings.llm_daily_quota_per_model,
    )
