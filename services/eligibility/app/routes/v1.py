"""Eligibility Service HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from libs.schemas.eligibility import EligibilityResult, EligibilityVerifyRequest

from app.deps import get_eligibility_service, get_rate_limiter, require_api_key
from app.services.eligibility_service import EligibilityService

router = APIRouter(prefix="/v1/eligibility")


@router.post("/verify", response_model=EligibilityResult)
async def verify_coverage(
    payload: EligibilityVerifyRequest,
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: EligibilityService = Depends(get_eligibility_service),
) -> EligibilityResult:
    """Verify insurance coverage by fanning out to PBM adapters."""
    rate_limiter.check("eligibility")
    return await service.verify(payload)


@router.get("/{prescription_id}/result", response_model=EligibilityResult)
async def get_result(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: EligibilityService = Depends(get_eligibility_service),
) -> EligibilityResult:
    """Get stored eligibility result including all PBM responses."""
    result = service.get_result(str(prescription_id))
    if result is None:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "No eligibility result"})
    return result


@router.post("/{prescription_id}/reconcile", response_model=EligibilityResult)
async def reconcile(
    prescription_id: UUID,
    payload: EligibilityVerifyRequest,
    _: str = Depends(require_api_key),
    service: EligibilityService = Depends(get_eligibility_service),
) -> EligibilityResult:
    """Re-query PBMs for PENDING or UNKNOWN outcomes."""
    payload.prescription_id = prescription_id
    return await service.verify(payload)
