"""Shipping Service HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from libs.schemas.shipping import ShippingHandoffRequest, ShippingRecord

from app.deps import get_rate_limiter, get_shipping_service, require_api_key
from app.services.shipping_service import ShippingService

router = APIRouter(prefix="/v1/shipping")


@router.post("/handoff", response_model=ShippingRecord)
async def handoff(
    payload: ShippingHandoffRequest,
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: ShippingService = Depends(get_shipping_service),
) -> ShippingRecord:
    """Create label and submit to CRM (idempotent)."""
    rate_limiter.check("shipping")
    return service.handoff(payload)


@router.get("/{prescription_id}", response_model=ShippingRecord)
async def get_shipping(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: ShippingService = Depends(get_shipping_service),
) -> ShippingRecord:
    """Get shipping status for a prescription."""
    record = service.get(prescription_id)
    if record is None:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "No shipping record"})
    return record


@router.post("/{prescription_id}/reconcile", response_model=ShippingRecord)
async def reconcile(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: ShippingService = Depends(get_shipping_service),
) -> ShippingRecord:
    """Reconcile UNKNOWN shipping outcome."""
    try:
        return service.reconcile(prescription_id)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "No shipping record"}) from None
