from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.prescription_repo import PrescriptionRepository


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter() -> RateLimiter:
    settings = get_settings()
    return RateLimiter(settings.rate_limit_per_minute)


def get_repository() -> PrescriptionRepository:
    settings = get_settings()
    return PrescriptionRepository(settings.prescriptions_dir)


async def require_api_key(
    request: Request,
    auth: ApiKeyAuth = Depends(get_api_key_auth),
) -> str:
    return await auth.dependency(request)
