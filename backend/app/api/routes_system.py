"""System endpoints: health, metrics, quota, wrong-feedback eval view."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import AppContainer, SessionContext, get_container, get_session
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
