"""Audit Service dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.audit_repo import AuditRepository
from app.services.audit_service import AuditService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_audit_service() -> AuditService:
    settings = get_settings()
    return AuditService(
        repository=AuditRepository(settings.audit_dir),
        signing_key=settings.audit_signing_key,
    )


async def require_service_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
