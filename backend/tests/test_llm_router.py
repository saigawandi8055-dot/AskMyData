"""Tests for Gemini-only model chain, startup validation, circuit breaker, queue wait, and secret checks."""

from __future__ import annotations

import time
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.llm.base import (
    LLMAccessDeniedError,
    LLMError,
    LLMInvalidKeyError,
    LLMModelNotFoundError,
    LLMProvider,
    LLMRateLimitError,
    LLMRequestRejectedError,
    LLMResponse,
    LLMServiceUnavailableError,
    LLMTimeoutError,
)
from app.llm.factory import create_llm_provider
from app.llm.gemini import GeminiProvider
from app.llm.router import RoutedLLMProvider


class _StubGemini(LLMProvider):
    def __init__(
        self,
        role: str,
        model: str,
        outcomes: list[LLMResponse | Exception],
        configured: bool = True,
    ) -> None:
        self.role = role
        self.provider_name = "gemini" if role == "primary" else f"gemini_{role}"
        self.model = model
        self.outcomes = list(outcomes)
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
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def ping(self, timeout_seconds: float = 10.0) -> LLMResponse:
        return self.generate("Respond with OK.", "ping", json_mode=False)


def test_gemini_chain_fallback_order_primary_to_fallback_2() -> None:
    p1 = _StubGemini("primary", "gemini-primary", [LLMRateLimitError("429", retry_after_seconds=5.0)])
    p2 = _StubGemini("fallback", "gemini-fallback", [LLMModelNotFoundError("not found")])
    p3 = _StubGemini(
        "fallback_2",
        "gemini-fallback-2",
        [LLMResponse(text='{"ok": true}', model="gemini-fallback-2", provider="gemini_fallback_2")],
    )

    router = RoutedLLMProvider([p1, p2, p3])
    configured, warnings = router.startup_check(run_pings=False)
    assert len(configured) == 3
    assert warnings == []

    resp = router.generate("sys", "usr")
    assert resp.model == "gemini-fallback-2"
    assert p1.call_count == 1
    assert p2.call_count == 1
    assert p3.call_count == 1
    assert router.last_used_label == "gemini_fallback_2:gemini-fallback-2"


def test_invalid_key_skips_remaining_models_immediately() -> None:
    p1 = _StubGemini("primary", "gemini-primary", [LLMInvalidKeyError("The AI key is invalid.", 401)])
    p2 = _StubGemini(
        "fallback",
        "gemini-fallback",
        [LLMResponse(text='{"ok": true}', model="gemini-fallback", provider="gemini_fallback")],
    )
    router = RoutedLLMProvider([p1, p2])
    with pytest.raises(LLMInvalidKeyError):
        router.generate("sys", "usr")
    assert p1.call_count == 1
    assert p2.call_count == 0


def test_startup_check_warns_on_duplicate_models_and_pings_failures() -> None:
    p1 = _StubGemini("primary", "gemini-dup", [LLMTimeoutError("timeout")])
    p2 = _StubGemini("fallback", "gemini-dup", [LLMResponse(text="OK", model="gemini-dup", provider="gemini_fallback")])
    router = RoutedLLMProvider([p1, p2])
    configured, warnings = router.startup_check(run_pings=True)
    assert len(configured) == 2
    assert any("Duplicate Gemini model" in w for w in warnings)
    assert any("timeout" in w for w in warnings)

    snap = router.status_snapshot()
    assert len(snap) == 2
    assert snap[0]["last_reason"] == "TIMEOUT"
    assert snap[1]["state"] == "healthy"


def test_circuit_breaker_opens_and_recovers() -> None:
    p1 = _StubGemini(
        "primary",
        "gemini-m1",
        [
            LLMError("boom"),
            LLMError("boom"),
            LLMResponse(text='{"recovered": true}', model="gemini-m1", provider="gemini"),
        ],
    )
    router = RoutedLLMProvider([p1], failure_threshold=2, cooldown_seconds=5.0)
    with pytest.raises(LLMError):
        router.generate("sys", "usr")
    with pytest.raises(LLMError):
        router.generate("sys", "usr")

    # Circuit is now cooling_down; next call skips p1 without calling it
    snap = router.status_snapshot()
    assert snap[0]["state"] == "cooling_down"
    assert p1.call_count == 2

    with pytest.raises(LLMServiceUnavailableError):
        router.generate("sys", "usr")
    assert p1.call_count == 2

    # Simulate cooldown expiry -> circuit recovers
    router._states[p1.label].cooldown_until = time.monotonic() - 1.0
    resp = router.generate("sys", "usr")
    assert resp.text == '{"recovered": true}'
    assert p1.call_count == 3
    assert router.status_snapshot()[0]["state"] == "healthy"


def test_rpm_queue_waits_when_limit_hit() -> None:
    p1 = _StubGemini(
        "primary",
        "gemini-m1",
        [
            LLMResponse(text='{"n": 1}', model="gemini-m1", provider="gemini"),
            LLMResponse(text='{"n": 2}', model="gemini-m1", provider="gemini"),
        ],
    )
    router = RoutedLLMProvider([p1], rpm_per_model=1, queue_max_wait_seconds=2.0)
    router.generate("sys", "usr")
    # Make the recorded call look 59.85s old so queue waits ~0.15s instead of failing
    router._states[p1.label].minute_calls[0] = time.monotonic() - 59.85
    resp2 = router.generate("sys", "usr")
    assert resp2.text == '{"n": 2}'
    assert resp2.wait_seconds >= 0.05


def test_factory_and_production_secret_validation() -> None:
    empty_cfg = Settings(
        gemini_api_key="",
        gemini_model="",
        gemini_fallback_model="",
        gemini_fallback_model_2="",
    )
    provider = create_llm_provider(empty_cfg)
    assert isinstance(provider, RoutedLLMProvider)
    assert provider.is_configured is False
    configured, warnings = provider.startup_check(run_pings=False)
    assert configured == []
    assert len(warnings) >= 1

    prod_bad = Settings(app_env="production", session_secret="change-me")
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        prod_bad.validate_production_secrets()

    prod_ok = Settings(app_env="production", session_secret="a-real-random-secret-key-xyz-987654")
    prod_ok.validate_production_secrets()


def test_gemini_provider_http_error_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    def _mock_post(status_code: int, body: dict | None = None, headers: dict | None = None):
        class _Resp:
            def __init__(self) -> None:
                self.status_code = status_code
                self.headers = headers or {}
                self.text = str(body or "")

            def json(self) -> dict:
                return body or {}

        class _Client:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, *args, **kwargs):
                return _Resp()

        return _Client

    prov = GeminiProvider(api_key="fake-key", model="gemini-test", max_retries=1, timeout_seconds=1.0)

    monkeypatch.setattr(httpx, "Client", _mock_post(401))
    with pytest.raises(LLMInvalidKeyError):
        prov.generate("s", "u")

    monkeypatch.setattr(
        httpx,
        "Client",
        _mock_post(400, {"error": {"status": "INVALID_ARGUMENT", "message": "ACCESS_TOKEN_TYPE_UNSUPPORTED"}}),
    )
    with pytest.raises(LLMInvalidKeyError, match="Google rejected this API key"):
        prov.generate("s", "u")

    monkeypatch.setattr(httpx, "Client", _mock_post(403, {"error": {"message": "Permission denied"}}))
    with pytest.raises(LLMAccessDeniedError):
        prov.generate("s", "u")
    monkeypatch.setattr(httpx, "Client", _mock_post(503))
    with pytest.raises(LLMServiceUnavailableError):
        prov.generate("s", "u")
    monkeypatch.setattr(httpx, "Client", _mock_post(429, {"error": {"message": "Quota exceeded for metric: requests per minute"}}))
    with pytest.raises(LLMRateLimitError) as exc_minute:
        prov.generate("s", "u")
    assert not exc_minute.value.is_daily_quota

    monkeypatch.setattr(httpx, "Client", _mock_post(404))
    with pytest.raises(LLMModelNotFoundError):
        prov.generate("s", "u")

    monkeypatch.setattr(httpx, "Client", _mock_post(429, {"error": {"message": "PerDay quota"}}, {"Retry-After": "12"}))
    with pytest.raises(LLMRateLimitError) as exc_info:
        prov.generate("s", "u")
    assert exc_info.value.is_daily_quota is True
    assert exc_info.value.retry_after_seconds == 12.0

    class _TimeoutClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "Client", _TimeoutClient)
    with pytest.raises(LLMTimeoutError):
        prov.generate("s", "u")


def test_placeholder_models_are_marked_not_configured(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        gemini_api_key="AIzaFakePlaceholderKeyForUnitTestOnly",
        gemini_model="your-primary-gemini-model-id",
        gemini_fallback_model="another_model_id_here",
        gemini_fallback_model_2="",
        llm_startup_check=False,
    )
    assert cfg.configured_gemini_models == []
    assert cfg.llm_configured is False
    provider = create_llm_provider(cfg)
    assert provider.is_configured is False
    snap = provider.status_snapshot()
    assert all(m["state"] == "unconfigured" and m["status_label"] == "Not configured" for m in snap)


def test_status_distinguishes_configured_from_verified():
    p = _StubGemini("primary", "gemini-test", [LLMResponse(text="OK", model="gemini-test", provider="gemini")])
    router = RoutedLLMProvider([p])
    assert router.status_snapshot()[0]["verified"] is False
    router.startup_check(run_pings=True)
    assert router.status_snapshot()[0]["verified"] is True


def test_recovery_probe_recovers_temporary_failure_without_restart():
    p = _StubGemini("primary", "main", [
        LLMServiceUnavailableError("503"), LLMResponse(text="OK", model="main", provider="gemini")
    ])
    r = RoutedLLMProvider([p])
    r.startup_check(run_pings=True)
    assert r.status_snapshot()[0]["state"] == "failing"
    assert r.recover() == "main recovered."
    assert r.status_snapshot()[0]["state"] == "healthy"
    assert r.status_snapshot()[0]["daily_remaining"] == 98
    assert p.call_count == 2
    r.recover(manual=True)
    assert p.call_count == 2


def test_recovery_preserves_healthy_fallback_and_does_not_probe_auth_or_quota_failures():
    main = _StubGemini("primary", "main", [LLMInvalidKeyError()])
    fallback = _StubGemini("fallback", "fallback", [LLMResponse(text="OK", model="fallback", provider="gemini_fallback")])
    r = RoutedLLMProvider([main, fallback])
    r.startup_check(run_pings=True)
    r.recover()
    assert main.call_count == 1 and fallback.call_count == 0
    p = _StubGemini("primary", "capped", [LLMRateLimitError(is_daily_quota=True)])
    r2 = RoutedLLMProvider([p])
    r2.startup_check(run_pings=True)
    r2.recover(manual=True)
    assert p.call_count == 1


def test_verified_fallback_is_used_first_after_primary_timeout():
    main = _StubGemini("primary", "main", [LLMTimeoutError("timeout")])
    fallback = _StubGemini("fallback", "fallback", [LLMResponse(text="OK", model="fallback", provider="gemini_fallback")])
    r = RoutedLLMProvider([main, fallback])
    r.startup_check(run_pings=True)
    assert r.generate("s", "u").model == "fallback"
    assert main.call_count == 1


def test_request_rejection_does_not_pollute_healthy_model_state():
    p = _StubGemini("primary", "main", [
        LLMResponse(text="OK", model="main", provider="gemini"), LLMRequestRejectedError()
    ])
    r = RoutedLLMProvider([p])
    r.startup_check(run_pings=True)
    with pytest.raises(LLMRequestRejectedError):
        r.generate("s", "u")
    assert r.status_snapshot()[0]["state"] == "healthy"


def test_manual_reconnect_respects_cooldown_and_local_cap():
    p = _StubGemini("primary", "main", [LLMTimeoutError("timeout")])
    r = RoutedLLMProvider([p], daily_quota_per_model=2)
    r.startup_check(run_pings=True)
    r.recover(manual=True)
    assert p.call_count == 2
    r._last_probe_at = time.monotonic() - 120
    r._states[p.label].cooldown_until = 0
    r.recover(manual=True)
    assert p.call_count == 2


def test_reconnect_endpoint_and_read_only_status(tmp_settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    p = _StubGemini("primary", "main", [LLMResponse(text="OK", model="main", provider="gemini")])
    r = RoutedLLMProvider([p])
    app = create_app(settings=tmp_settings.model_copy(update={"llm_startup_check": False, "llm_auto_recovery": False}), llm_override=r)
    with TestClient(app) as client:
        for _ in range(3):
            assert client.get("/api/v1/providers/status").status_code == 200
        assert p.call_count == 0
        response = client.post("/api/v1/providers/reconnect")
        assert response.status_code == 200
        assert response.json()["models"][0]["verified"]
        assert response.json()["models"][0]["state"] == "healthy"
        assert p.call_count == 1
        assert client.post("/api/v1/providers/reconnect").status_code == 200
        assert p.call_count == 1
