"""Coordinator HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from libs.schemas.workflow import PipelineStartRequest, WorkflowCheckpoint

from app.deps import get_coordinator_service, get_rate_limiter, require_api_key
from app.services.coordinator_service import CoordinatorService

router = APIRouter(prefix="/v1/pipeline")


@router.post("/start", response_model=WorkflowCheckpoint)
async def start_pipeline(
    payload: PipelineStartRequest,
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: CoordinatorService = Depends(get_coordinator_service),
) -> WorkflowCheckpoint:
    """Start end-to-end pipeline for a prescription (idempotent)."""
    rate_limiter.check("coordinator")
    return service.start(payload)


@router.get("/{prescription_id}/status", response_model=WorkflowCheckpoint)
async def get_status(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: CoordinatorService = Depends(get_coordinator_service),
) -> WorkflowCheckpoint:
    """Get current pipeline status."""
    checkpoint = service.get_status(prescription_id)
    if checkpoint is None:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "Workflow not found"})
    return checkpoint


@router.post("/{prescription_id}/resume", response_model=WorkflowCheckpoint)
async def resume_pipeline(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: CoordinatorService = Depends(get_coordinator_service),
) -> WorkflowCheckpoint:
    """Resume pipeline after pharmacist approval."""
    try:
        return service.resume(prescription_id)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "Workflow not found"}) from None


@router.post("/{prescription_id}/retry", response_model=WorkflowCheckpoint)
async def retry_pipeline(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: CoordinatorService = Depends(get_coordinator_service),
) -> WorkflowCheckpoint:
    """Retry a failed pipeline step."""
    try:
        return service.retry(prescription_id)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "Workflow not found"}) from None
