"""Prior Auth Service HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from libs.schemas.prior_auth import PaCase, PaEvaluateRequest

from app.deps import get_pa_service, get_rate_limiter, require_api_key
from app.services.pa_service import PriorAuthService

router = APIRouter(prefix="/v1/prior-auth")


@router.post("/evaluate", response_model=PaCase)
async def evaluate_pa(
    payload: PaEvaluateRequest,
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: PriorAuthService = Depends(get_pa_service),
) -> PaCase:
    """Evaluate PA requirement and create a case if needed."""
    rate_limiter.check("prior_auth")
    return service.evaluate(payload)


@router.get("/{prescription_id}", response_model=PaCase)
async def get_pa(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: PriorAuthService = Depends(get_pa_service),
) -> PaCase:
    """Get PA case status for a prescription."""
    case = service.get(prescription_id)
    if case is None:
        raise HTTPException(status_code=404, detail={"error_code": "PA_NOT_FOUND", "message": "No PA case"})
    return case


@router.post("/{prescription_id}/approve", response_model=PaCase)
async def approve_pa(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: PriorAuthService = Depends(get_pa_service),
) -> PaCase:
    """Manually approve a pending PA case."""
    try:
        return service.approve(prescription_id)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "PA_NOT_FOUND", "message": "No PA case"}) from None


@router.post("/{prescription_id}/deny", response_model=PaCase)
async def deny_pa(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: PriorAuthService = Depends(get_pa_service),
) -> PaCase:
    """Manually deny a pending PA case."""
    try:
        return service.deny(prescription_id)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "PA_NOT_FOUND", "message": "No PA case"}) from None
