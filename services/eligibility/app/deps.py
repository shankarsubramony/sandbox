"""Eligibility Service dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.eligibility_repo import EligibilityRepository
from app.services.eligibility_service import EligibilityService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_eligibility_service() -> EligibilityService:
    settings = get_settings()
    return EligibilityService(
        repository=EligibilityRepository(settings.eligibility_dir),
        pbm_base_url=settings.pbm_base_url,
        timeout=settings.pbm_timeout_seconds,
    )


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
