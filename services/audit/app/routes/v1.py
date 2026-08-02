"""Audit Service HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends

from libs.schemas.audit import AuditEntry, AuditLogRequest, AuditVerifyResult

from app.deps import get_audit_service, get_rate_limiter, require_service_key
from app.services.audit_service import AuditService

router = APIRouter(prefix="/v1/audit")


@router.post("/log", response_model=AuditEntry)
async def log_event(
    payload: AuditLogRequest,
    _: str = Depends(require_service_key),
    rate_limiter=Depends(get_rate_limiter),
    service: AuditService = Depends(get_audit_service),
) -> AuditEntry:
    """Append a signed audit entry (internal services only)."""
    rate_limiter.check("audit")
    return service.append(payload)


@router.get("/{prescription_id}", response_model=list[AuditEntry])
async def get_trail(
    prescription_id: UUID,
    _: str = Depends(require_service_key),
    service: AuditService = Depends(get_audit_service),
) -> list[AuditEntry]:
    """Retrieve the full audit trail for a prescription."""
    return service.get_trail(prescription_id)


@router.get("/{prescription_id}/verify", response_model=AuditVerifyResult)
async def verify_trail(
    prescription_id: UUID,
    _: str = Depends(require_service_key),
    service: AuditService = Depends(get_audit_service),
) -> AuditVerifyResult:
    """Verify hash chain and HMAC integrity."""
    return service.verify(prescription_id)
