"""Shipping Service dependencies."""

from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.shipping_repo import ShippingRepository
from app.services.shipping_service import ShippingService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_shipping_service() -> ShippingService:
    settings = get_settings()
    return ShippingService(
        repository=ShippingRepository(settings.shipping_dir),
        outbox_dir=settings.outbox_dir,
        crm_base_url=settings.crm_base_url,
    )


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
