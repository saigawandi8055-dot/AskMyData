"""FastAPI application entrypoint with structured logging, request IDs, CORS, TTL cleanup, and error handling."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    deps,
    routes_auth,
    routes_datasets,
    routes_glossary,
    routes_practice,
    routes_query,
    routes_study,
    routes_system,
)
from app.config import Settings, get_settings
from app.db.app_db import AppDatabase
from app.llm.base import LLMProvider
from app.llm.factory import create_llm_provider
from app.llm.router import RoutedLLMProvider
from app.logging_config import configure_logging, get_logger, request_id_var
from app.services.auth import AuthService
from app.services.cache import QueryCacheService
from app.services.cleanup import cleanup_expired_datasets
from app.services.glossary import GlossaryService
from app.services.metrics import MetricsService
from app.services.pipeline import QueryPipeline
from app.services.rate_limit import QuotaService, SlidingWindowRateLimiter
from app.services.verified_queries import VerifiedQueryService

logger = get_logger(__name__)


def build_container(settings: Settings, llm_override: LLMProvider | None = None) -> deps.AppContainer:
    settings.ensure_dirs()
    db = AppDatabase(settings.app_db_path)
    llm = llm_override or create_llm_provider(settings)
    auth = AuthService(db, settings.effective_secret_key, settings.google_client_id)
    glossary = GlossaryService(db)
    verified = VerifiedQueryService(db)
    cache = QueryCacheService(db)
    rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_requests_per_minute)
    quota = QuotaService(db, settings.effective_daily_call_cap)
    metrics = MetricsService(db)
    pipeline = QueryPipeline(
        db=db,
        settings=settings,
        llm=llm,
        glossary=glossary,
        verified=verified,
        cache=cache,
        quota=quota,
        metrics=metrics,
    )
    return deps.AppContainer(
        settings=settings,
        db=db,
        llm=llm,
        auth=auth,
        glossary=glossary,
        verified=verified,
        cache=cache,
        rate_limiter=rate_limiter,
        quota=quota,
        metrics=metrics,
        pipeline=pipeline,
    )


def create_app(
    settings: Settings | None = None,
    llm_override: LLMProvider | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    cfg.validate_production_secrets()
    configure_logging("INFO")
    if cfg.has_placeholder_secret():
        logger.warning(
            "Using placeholder session secret in development mode. Set SESSION_SECRET or AUTH_SECRET before deploying."
        )
    container = build_container(cfg, llm_override=llm_override)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # Run TTL cleanup at startup and periodically
        cleanup_expired_datasets(container.db)
        stop_event = asyncio.Event()

        async def _periodic_cleanup() -> None:
            interval = max(60, cfg.cleanup_interval_minutes * 60)
            while not stop_event.is_set():
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=interval)
                except TimeoutError:
                    cleanup_expired_datasets(container.db)

        async def _recover_models() -> None:
            # A single server-wide worker, not a probe per visitor or status poll.
            while not stop_event.is_set():
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=20)
                except TimeoutError:
                    if isinstance(container.llm, RoutedLLMProvider):
                        try:
                            await asyncio.to_thread(container.llm.recover)
                        except Exception:
                            logger.warning("AI recovery check failed unexpectedly")

        recovery_task = None
        task = asyncio.create_task(_periodic_cleanup())
        if isinstance(container.llm, RoutedLLMProvider):
            configured, warnings = await asyncio.to_thread(container.llm.startup_check, run_pings=cfg.llm_startup_check)
            if cfg.llm_auto_recovery:
                recovery_task = asyncio.create_task(_recover_models())
            logger.info(
                "AskMyData backend started",
                extra={"extra_fields": {"configured_providers": configured, "provider_warnings": warnings}},
            )
        else:
            logger.info("AskMyData backend started", extra={"extra_fields": {"provider": cfg.llm_provider}})
        try:
            yield
        finally:
            stop_event.set()
            task.cancel()
            if recovery_task is not None:
                recovery_task.cancel()

    app = FastAPI(
        title="AskMyData API",
        description="Ask your data. It asks back when it's unsure.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.container = container

    # CORS restricted strictly to configured origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_var.set(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed = round((time.perf_counter() - start) * 1000.0, 2)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            logger.info(
                "HTTP request",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "latency_ms": elapsed,
                    }
                },
            )
            return response
        finally:
            request_id_var.reset(token)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request payload.", "errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        # Never expose raw stack traces to clients
        logger.error("Unhandled server error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal error occurred. Please try again.",
                "request_id": request_id_var.get(),
            },
        )

    # Versioned routes under /api/v1
    prefix = cfg.api_prefix
    app.include_router(routes_system.router, prefix=prefix)
    app.include_router(routes_auth.router, prefix=prefix)
    app.include_router(routes_datasets.router, prefix=prefix)
    app.include_router(routes_glossary.router, prefix=prefix)
    app.include_router(routes_query.router, prefix=prefix)
    app.include_router(routes_study.router, prefix=prefix)
    app.include_router(routes_practice.router, prefix=prefix)

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "app": cfg.app_name,
            "tagline": "Ask your data. It asks back when it's unsure.",
            "docs": "/docs",
            "health": f"{prefix}/health",
        }

    return app


app = create_app()
