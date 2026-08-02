"""Shared FastAPI bootstrap — Phases 3+.

Creates a standard service shell with health checks, metrics, correlation IDs,
and consistent error responses so every microservice behaves the same way.
"""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from libs.auth.api_key import RateLimiter
from libs.observability.logging import configure_logging, get_logger
from libs.observability.metrics import metrics_response
from libs.observability.middleware import CorrelationIdMiddleware, MetricsMiddleware

logger = get_logger(__name__)


def create_service_app(
    *,
    title: str,
    service_name: str,
    log_level: str,
    router: APIRouter,
    ready_check: Callable[[], bool],
    on_startup: Callable[[], None] | None = None,
    rate_limit: int = 120,
) -> FastAPI:
    """Build a FastAPI application with standard middleware and ops endpoints."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if on_startup:
            on_startup()
        logger.info("service.started", service=service_name)
        yield
        logger.info("service.stopped", service=service_name)

    configure_logging(service_name, log_level)
    app = FastAPI(title=title, version="0.1.0", lifespan=lifespan)
    app.state.rate_limiter = RateLimiter(rate_limit)
    app.add_middleware(MetricsMiddleware, service_name=service_name)
    app.add_middleware(CorrelationIdMiddleware)
    app.include_router(router)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        correlation_id = getattr(request.state, "correlation_id", None)
        detail: dict[str, Any] = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        detail.setdefault("error_code", "HTTP_ERROR")
        detail.setdefault("error_category", "NON_RETRYABLE")
        detail["correlation_id"] = correlation_id
        return JSONResponse(status_code=exc.status_code, content=detail)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        correlation_id = getattr(request.state, "correlation_id", None)
        return JSONResponse(
            status_code=422,
            content={
                "error_code": "VALIDATION_ERROR",
                "error_category": "NON_RETRYABLE",
                "message": "Request validation failed",
                "correlation_id": correlation_id,
            },
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> Response:
        if not ready_check():
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return JSONResponse(content={"status": "ready"})

    @app.get("/metrics")
    async def metrics() -> Response:
        body, content_type = metrics_response()
        return Response(content=body, media_type=content_type)

    return app
