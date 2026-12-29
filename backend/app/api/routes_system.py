"""System endpoints: health, metrics, quota, wrong-feedback eval view."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import (
    AppContainer,
    SessionContext,
    enforce_rate_limit,
    get_container,
    get_session,
)
from app.llm.router import RoutedLLMProvider
from app.models.schemas import MetricsSnapshot, QuotaInfo

router = APIRouter(tags=["system"])


@router.get("/health")
def health(container: AppContainer = Depends(get_container)) -> dict:
    return {
        "status": "ok",
        "app": container.settings.app_name,
        "env": container.settings.app_env,
        "llm_provider": container.llm.provider_name,
        "llm_configured": container.llm.is_configured,
        "auth_enabled": container.settings.auth_enabled,
        "google_auth_enabled": bool(container.settings.google_client_id),
    }


@router.get("/providers/status")
def providers_status(container: AppContainer = Depends(get_container)) -> dict:
    """Return per-model health status (healthy, cooling_down, failing) with no secrets."""
    if isinstance(container.llm, RoutedLLMProvider):
        models = container.llm.status_snapshot()
        queue_wait = container.llm.estimated_queue_wait_seconds()
    else:
        models = [
            {
                "role": "primary",
                "model": container.llm.model or "(not set)",
                "state": "healthy" if container.llm.is_configured else "unconfigured",
                "last_reason": None,
                "cooldown_seconds_remaining": 0,
                "daily_remaining": container.settings.effective_daily_call_cap,
                "daily_cap": container.settings.effective_daily_call_cap,
            }
        ]
        queue_wait = 0
    return {
        "provider": "gemini",
        "configured": container.llm.is_configured,
        "models": models,
        "estimated_queue_wait_seconds": queue_wait,
    }


@router.post("/providers/reconnect")
def reconnect_providers(
    _session: SessionContext = Depends(enforce_rate_limit),
    container: AppContainer = Depends(get_container),
) -> dict:
    """Check at most one eligible model; shared cooldown and quota limits still apply."""
    message = "This provider does not support a connection check."
    if isinstance(container.llm, RoutedLLMProvider):
        message = container.llm.recover(manual=True)
    return {"message": message, **providers_status(container)}


@router.get("/metrics", response_model=MetricsSnapshot)
def metrics(container: AppContainer = Depends(get_container)) -> MetricsSnapshot:
    return container.metrics.snapshot()


@router.get("/quota", response_model=QuotaInfo)
def quota(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> QuotaInfo:
    return container.quota.get_quota(session.session_id)


@router.get("/feedback/wrong")
def list_wrong_feedback(
    dataset_id: str | None = None,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[dict]:
    if dataset_id:
        ds = container.db.fetch_one(
            "SELECT owner_session_id, user_id FROM datasets WHERE id = ?",
            (dataset_id,),
        )
        if not ds or (
            ds["owner_session_id"] != session.session_id
            and not (session.user_id and ds.get("user_id") == session.user_id)
        ):
            return []
        return container.verified.list_wrong_feedback(dataset_id)
    # Scope to datasets owned by this session/user
    if session.user_id:
        rows = container.db.fetch_all(
            """
            SELECT f.id, f.dataset_id, f.history_id, f.question, f.sql, f.verdict, f.note, f.created_at
            FROM feedback_entries f
            JOIN datasets d ON d.id = f.dataset_id
            WHERE f.verdict = 'wrong' AND (d.owner_session_id = ? OR d.user_id = ?)
            ORDER BY f.created_at DESC LIMIT 100
            """,
            (session.session_id, session.user_id),
        )
    else:
        rows = container.db.fetch_all(
            """
            SELECT f.id, f.dataset_id, f.history_id, f.question, f.sql, f.verdict, f.note, f.created_at
            FROM feedback_entries f
            JOIN datasets d ON d.id = f.dataset_id
            WHERE f.verdict = 'wrong' AND d.owner_session_id = ?
            ORDER BY f.created_at DESC LIMIT 100
            """,
            (session.session_id,),
        )
    return rows
