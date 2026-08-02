"""Review Service dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter
from libs.auth.jwt_auth import JwtAuth

from app.config import get_settings
from app.repositories.review_repo import ReviewRepository
from app.services.review_service import ReviewService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_jwt_auth() -> JwtAuth:
    return JwtAuth(get_settings().jwt_secret)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_review_service() -> ReviewService:
    settings = get_settings()
    return ReviewService(
        repository=ReviewRepository(settings.review_dir),
        coordinator_url=settings.coordinator_url,
    )


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
