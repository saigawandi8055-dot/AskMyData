"""Shared FastAPI dependencies: app container, session resolution, ownership & rate-limit checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException, Request, Response, status

from app.config import Settings
from app.db.app_db import AppDatabase
from app.llm.base import LLMProvider
from app.services.auth import AuthService, verify_session_token
from app.services.cache import QueryCacheService
from app.services.glossary import GlossaryService
from app.services.metrics import MetricsService
from app.services.pipeline import QueryPipeline
from app.services.rate_limit import QuotaService, RateLimitExceeded, SlidingWindowRateLimiter
from app.services.verified_queries import VerifiedQueryService


@dataclass
class AppContainer:
    settings: Settings
    db: AppDatabase
    llm: LLMProvider
    auth: AuthService
    glossary: GlossaryService
    verified: VerifiedQueryService
    cache: QueryCacheService
    rate_limiter: SlidingWindowRateLimiter
    quota: QuotaService
    metrics: MetricsService
    pipeline: QueryPipeline


@dataclass
class SessionContext:
    session_id: str
    user_id: str | None
    is_guest: bool
    new_token: str | None = None


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_session(
    request: Request,
    response: Response,
    container: AppContainer = Depends(get_container),
) -> SessionContext:
    token: str | None = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
    if not token:
        token = request.cookies.get(container.settings.session_cookie_name)

    if token:
        payload = verify_session_token(token, container.settings.effective_secret_key)
        if payload and payload.get("sid"):
            return SessionContext(
                session_id=str(payload["sid"]),
                user_id=payload.get("uid"),
                is_guest=bool(payload.get("guest", True)),
            )

    # Create a new isolated guest session cookie
    sid, new_token = container.auth.new_guest_token()
    response.set_cookie(
        key=container.settings.session_cookie_name,
        value=new_token,
        httponly=True,
        secure=container.settings.session_cookie_secure,
        samesite=container.settings.session_cookie_samesite,  # type: ignore[arg-type]
        max_age=86400 * 7,
        path="/",
    )
    return SessionContext(session_id=sid, user_id=None, is_guest=True, new_token=new_token)


def enforce_rate_limit(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> SessionContext:
    try:
        container.rate_limiter.check(session.session_id)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    return session


def get_owned_dataset(
    dataset_id: str,
    session: SessionContext,
    container: AppContainer,
) -> dict[str, Any]:
    row = container.db.fetch_one("SELECT * FROM datasets WHERE id = ?", (dataset_id,))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    # Enforce per-session or per-user isolation
    if row["owner_session_id"] == session.session_id:
        return row
    if session.user_id and row.get("user_id") == session.user_id:
        return row
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this dataset.")
