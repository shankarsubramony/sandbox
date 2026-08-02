"""Coordinator dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.workflow_repo import WorkflowRepository
from app.services.coordinator_service import CoordinatorService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_coordinator_service() -> CoordinatorService:
    settings = get_settings()
    return CoordinatorService(
        repository=WorkflowRepository(settings.workflow_dir),
        prescriptions_dir=settings.prescriptions_dir,
        services_config=settings.services_config,
        service_api_key=settings.service_api_keys.split(",")[0].strip(),
        pa_wait_timeout=settings.pa_wait_timeout_seconds,
    )


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
