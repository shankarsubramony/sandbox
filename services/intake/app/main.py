from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from libs.auth.api_key import RateLimiter
from libs.observability.logging import configure_logging, get_logger
from libs.observability.metrics import metrics_response
from libs.observability.middleware import CorrelationIdMiddleware, MetricsMiddleware

from app.config import get_settings
from app.middleware import MaxBodySizeMiddleware
from app.repositories.prescription_repo import PrescriptionRepository
from app.routes.v1 import router as prescriptions_router
from app.services.folder_watcher import FolderWatcherService

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.prescriptions_dir.mkdir(parents=True, exist_ok=True)
    settings.intake_dir.mkdir(parents=True, exist_ok=True)

    repository = PrescriptionRepository(settings.prescriptions_dir)
    watcher = FolderWatcherService(
        intake_root=settings.intake_dir,
        repository=repository,
        poll_interval=settings.folder_poll_interval,
    )
    watcher.start()
    app.state.folder_watcher = watcher
    app.state.repository = repository
    logger.info("intake.started", port=8001)
    yield
    watcher.stop()
    logger.info("intake.stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.service_name, settings.log_level)

    app = FastAPI(title="Prescription Intake Service", version="0.1.0", lifespan=lifespan)
    app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)
    app.add_middleware(MetricsMiddleware, service_name=settings.service_name)
    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(MaxBodySizeMiddleware)
    app.include_router(prescriptions_router)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        correlation_id = getattr(request.state, "correlation_id", None)
        detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        detail.setdefault("error_code", "HTTP_ERROR")
        detail.setdefault("error_category", "NON_RETRYABLE")
        detail["correlation_id"] = correlation_id
        return JSONResponse(status_code=exc.status_code, content=detail)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        correlation_id = getattr(request.state, "correlation_id", None)
        logger.warning(
            "request.validation_failed",
            correlation_id=correlation_id,
            error_count=len(exc.errors()),
        )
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
    async def ready() -> dict[str, str]:
        settings = get_settings()
        if not settings.prescriptions_dir.exists():
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready"}

    @app.get("/metrics")
    async def metrics() -> Response:
        body, content_type = metrics_response()
        return Response(content=body, media_type=content_type)

    return app


app = create_app()
