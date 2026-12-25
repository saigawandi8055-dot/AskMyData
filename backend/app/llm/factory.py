"""Factory for constructing the configured RoutedLLMProvider from environment variables."""

from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from app.llm.openrouter import OpenRouterProvider
from app.llm.router import RoutedLLMProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "groq":
        return GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            max_retries=settings.gemini_max_retries,
            timeout_seconds=settings.gemini_timeout_seconds,
        )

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
    if settings.openrouter_api_key.strip() or settings.openrouter_model.strip():
        chain.append(
            OpenRouterProvider(
                api_key=settings.openrouter_api_key,
                model=settings.openrouter_model,
                referer=settings.openrouter_referer,
                app_title=settings.openrouter_title,
                max_retries=max(1, settings.gemini_max_retries - 1),
                timeout_seconds=settings.gemini_timeout_seconds,
            )
        )
    return RoutedLLMProvider(chain)
