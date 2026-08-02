"""Prior Auth Service dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.pa_repo import PriorAuthRepository
from app.services.pa_service import PriorAuthService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_pa_service() -> PriorAuthService:
    settings = get_settings()
    return PriorAuthService(
        repository=PriorAuthRepository(settings.prior_auth_dir),
        rules_dir=settings.rules_dir,
        rule_set_id=settings.rule_set_id,
        rule_set_version=settings.rule_set_version,
        auto_approve_seconds=settings.pa_auto_approve_seconds,
    )


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
