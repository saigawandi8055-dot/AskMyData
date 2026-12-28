"""Shared pytest fixtures including a scripted MockLLMProvider."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings  # noqa: E402
from app.llm.base import LLMProvider, LLMResponse  # noqa: E402
from app.main import create_app  # noqa: E402


class MockLLMProvider(LLMProvider):
    """Deterministic programmable LLM for testing without network or API keys."""

    provider_name = "mock"

    def __init__(self, responses: list[str | dict[str, Any] | Exception] | None = None) -> None:
        self.responses: list[str | dict[str, Any] | Exception] = list(responses or [])
        self.calls: list[tuple[str, str]] = []
        self.image_calls: list[list[tuple[str, bytes]]] = []

    @property
    def is_configured(self) -> bool:
        return True

    def queue(self, *items: str | dict[str, Any] | Exception) -> None:
        self.responses.extend(items)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
        images: list[tuple[str, bytes]] | None = None,
    ) -> LLMResponse:
        self.calls.append((system_prompt, user_prompt))
        self.image_calls.append(list(images or []))
        if not self.responses:
            raise AssertionError("MockLLMProvider ran out of queued responses!")
        nxt = self.responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        text = nxt if isinstance(nxt, str) else json.dumps(nxt)
        return LLMResponse(text=text, model="mock-v1", provider="mock", prompt_tokens=10, completion_tokens=10)


@pytest.fixture
def tmp_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-key-not-for-prod-1234567890",
        cors_origins="http://localhost:3000",
        rate_limit_requests_per_minute=100,
        daily_llm_call_cap_per_session=50,
        demo_mode=False,
    )


@pytest.fixture
def mock_llm() -> MockLLMProvider:
    return MockLLMProvider()


@pytest.fixture
def client(tmp_settings: Settings, mock_llm: MockLLMProvider) -> TestClient:
    app = create_app(settings=tmp_settings, llm_override=mock_llm)
    with TestClient(app) as tc:
        yield tc
