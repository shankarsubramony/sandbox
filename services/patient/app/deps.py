from fastapi import Depends, Request

from libs.auth.api_key import ApiKeyAuth, RateLimiter

from app.config import get_settings
from app.repositories.patient_repo import PatientRepository
from app.services.patient_service import PatientService


def get_api_key_auth() -> ApiKeyAuth:
    return ApiKeyAuth(get_settings().api_keys)


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter


def get_patient_service() -> PatientService:
    settings = get_settings()
    return PatientService(PatientRepository(settings.patients_dir))


async def require_api_key(request: Request, auth: ApiKeyAuth = Depends(get_api_key_auth)) -> str:
    return await auth.dependency(request)
