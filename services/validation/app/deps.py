from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.prescription_reader import PrescriptionReader
from app.repositories.validation_repo import ValidationRepository
from app.services.validation_service import ValidationService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_validation_service() -> ValidationService:
    settings = get_settings()
    return ValidationService(
        rules_dir=settings.rules_dir,
        validation_repo=ValidationRepository(settings.validation_dir),
        prescription_reader=PrescriptionReader(settings.prescriptions_dir),
        rule_set_id=settings.rule_set_id,
        rule_set_version=settings.rule_set_version,
    )


async def require_api_key(
    request: Request,
    auth: ApiKeyAuth = Depends(get_api_key_auth),
) -> str:
    return await auth.dependency(request)
