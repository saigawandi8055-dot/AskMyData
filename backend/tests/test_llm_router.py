"""Tests for multi-provider LLM routing, Gemini fallback, OpenRouter ':free' guard, and startup check."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.llm.base import (
    BUSY_MESSAGE,
    LLMAuthOrBillingError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMRateLimitError,
    LLMResponse,
)
from app.llm.factory import create_llm_provider
from app.llm.openrouter import OpenRouterProvider, is_free_openrouter_model
from app.llm.router import RoutedLLMProvider


class _StubProvider(LLMProvider):
    def __init__(
        self,
        name: str,
        model: str,
        outcome: LLMResponse | Exception,
        configured: bool = True,
    ) -> None:
        self.provider_name = name
        self.model = model
        self.outcome = outcome
        self._configured = configured
        self.call_count = 0

    @property
    def is_configured(self) -> bool:
        return self._configured

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
    ) -> LLMResponse:
        self.call_count += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def test_openrouter_free_model_guard() -> None:
    assert is_free_openrouter_model("meta-llama/llama-3.3-70b-instruct:free") is True
    assert is_free_openrouter_model("openai/gpt-4o") is False
    assert is_free_openrouter_model("anthropic/claude-3.5-sonnet") is False

    paid = OpenRouterProvider(api_key="sk-or-test", model="openai/gpt-4o")
    assert paid.is_configured is False
    assert paid.rejected_reason is not None
    assert ":free" in paid.rejected_reason

    with pytest.raises(LLMNotConfiguredError, match=":free"):
        paid.generate("sys", "usr")

    free = OpenRouterProvider(api_key="sk-or-test", model="meta-llama/llama-3.3-70b-instruct:free")
    assert free.is_configured is True
    assert free.rejected_reason is None


def test_router_fallback_order_429_and_401() -> None:
    primary = _StubProvider("gemini", "gemini-primary", LLMRateLimitError("429"))
    fallback = _StubProvider("gemini_fallback", "gemini-fallback", LLMAuthOrBillingError("401", 401))
    openrouter = _StubProvider(
        "openrouter",
        "meta-llama/llama-3.3-70b-instruct:free",
        LLMResponse(text='{"ok": true}', model="meta-llama/llama-3.3-70b-instruct:free", provider="openrouter"),
    )

    router = RoutedLLMProvider([primary, fallback, openrouter])
    configured, warnings = router.startup_check()
    assert len(configured) == 3
    assert warnings == []

    resp = router.generate("sys", "usr")
    assert resp.provider == "openrouter"
    assert primary.call_count == 1
    assert fallback.call_count == 1
    assert openrouter.call_count == 1
    assert router.last_used_label == "openrouter:meta-llama/llama-3.3-70b-instruct:free"


def test_router_total_failure_returns_friendly_busy_message() -> None:
    p1 = _StubProvider("gemini", "m1", LLMRateLimitError("429"))
    p2 = _StubProvider("openrouter", "m2:free", LLMAuthOrBillingError("402", 402))
    router = RoutedLLMProvider([p1, p2])

    with pytest.raises(LLMRateLimitError, match=BUSY_MESSAGE):
        router.generate("sys", "usr")


def test_router_factory_and_unconfigured_startup_warning() -> None:
    empty_cfg = Settings(
        gemini_api_key="",
        gemini_model="",
        gemini_fallback_model="",
        openrouter_api_key="",
        openrouter_model="paid/model",
    )
    provider = create_llm_provider(empty_cfg)
    assert isinstance(provider, RoutedLLMProvider)
    assert provider.is_configured is False
    configured, warnings = provider.startup_check()
    assert configured == []
    assert len(warnings) >= 1

    # Setting a paid OpenRouter model triggers rejection warning
    bad_or = Settings(
        gemini_api_key="",
        openrouter_api_key="sk-or-fake",
        openrouter_model="openai/gpt-4o",
    )
    provider2 = create_llm_provider(bad_or)
    assert isinstance(provider2, RoutedLLMProvider)
    assert provider2.is_configured is False
    _c, w = provider2.startup_check()
    assert any(":free" in msg for msg in w)
