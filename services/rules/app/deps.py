"""Rules Service dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.rules_repo import RulesRepository
from app.services.rules_service import RulesService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_rules_service() -> RulesService:
    settings = get_settings()
    return RulesService(
        repository=RulesRepository(settings.rules_dir),
        config_rules_dir=settings.config_rules_dir,
    )


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
