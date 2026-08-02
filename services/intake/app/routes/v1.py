from __future__ import annotations

from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from libs.observability.logging import get_logger
from libs.observability.metrics import INTAKE_FILES_TOTAL
from libs.schemas.prescription import (
    PrescriptionInput,
    PrescriptionRecord,
    PrescriptionResponse,
    PrescriptionSummary,
    ReceivedVia,
)

from app.deps import get_rate_limiter, get_repository, require_api_key
from app.config import get_settings
from app.services.normalization import compute_idempotency_key, normalize_prescription, to_response

logger = get_logger(__name__)

router = APIRouter(prefix="/v1/prescriptions")


def _parse_correlation_uuid(correlation_id: str | None) -> UUID | None:
    if not correlation_id:
        return None
    try:
        return UUID(correlation_id)
    except ValueError:
        return None


@router.post("", response_model=PrescriptionResponse)
async def create_prescription(
    payload: PrescriptionInput,
    request: Request,
    response: Response,
    provider_api_key_id: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    repository=Depends(get_repository),
) -> PrescriptionResponse:
    rate_limiter.check(provider_api_key_id)

    correlation_id = getattr(request.state, "correlation_id", None)
    correlation_uuid = _parse_correlation_uuid(correlation_id)

    idempotency_key = compute_idempotency_key(
        provider_api_key_id, payload.external_reference_id
    )

    record = normalize_prescription(
        payload,
        provider_api_key_id=provider_api_key_id,
        received_via=ReceivedVia.API,
        correlation_id=correlation_uuid,
    )
    saved, created = repository.save_with_idempotency(record, idempotency_key)
    if not created:
        logger.info(
            "prescription.idempotent_hit",
            prescription_id=str(saved.prescription_id),
            correlation_id=correlation_id,
        )
        INTAKE_FILES_TOTAL.labels(channel="api", result="idempotent").inc()
        response.status_code = status.HTTP_200_OK
        return to_response(saved, idempotent_replay=True)
    logger.info(
        "prescription.received",
        prescription_id=str(saved.prescription_id),
        correlation_id=str(saved.correlation_id),
        received_via="api",
    )
    INTAKE_FILES_TOTAL.labels(channel="api", result="processed").inc()
    response.status_code = status.HTTP_201_CREATED
    _maybe_start_pipeline(saved.prescription_id, correlation_uuid)
    return to_response(saved)


def _maybe_start_pipeline(prescription_id: UUID, correlation_id: UUID | None) -> None:
    """If COORDINATOR_URL is set, notify the pipeline coordinator to start processing."""
    coordinator_url = get_settings().coordinator_url
    if not coordinator_url:
        return
    try:
        httpx.post(
            f"{coordinator_url.rstrip('/')}/v1/pipeline/start",
            json={"prescription_id": str(prescription_id), "correlation_id": str(correlation_id) if correlation_id else None},
            headers={"X-API-Key": "dev-provider-key"},
            timeout=10.0,
        )
    except httpx.HTTPError:
        logger.warning("coordinator.start_failed", prescription_id=str(prescription_id))


@router.get("/{prescription_id}", response_model=PrescriptionRecord)
async def get_prescription(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    repository=Depends(get_repository),
) -> PrescriptionRecord:
    record = repository.get(prescription_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "PRESCRIPTION_NOT_FOUND",
                "error_category": "NON_RETRYABLE",
                "message": "Prescription not found",
            },
        )
    return record


@router.get("", response_model=list[PrescriptionSummary])
async def list_prescriptions(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: str = Depends(require_api_key),
    repository=Depends(get_repository),
) -> list[PrescriptionSummary]:
    records = repository.list_all()
    if status_filter:
        records = [record for record in records if record.status.value == status_filter]
    records.sort(key=lambda item: item.received_at, reverse=True)
    page = records[offset : offset + limit]
    return [
        PrescriptionSummary(
            prescription_id=record.prescription_id,
            status=record.status,
            received_at=record.received_at,
            received_via=record.received_via,
            external_reference_id=record.external_reference_id,
            patient_last_name=record.patient.last_name,
            drug_name=record.drug.name,
        )
        for record in page
    ]
