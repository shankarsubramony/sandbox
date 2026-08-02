from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel

from libs.observability.logging import get_logger
from libs.observability.metrics import VALIDATION_RESULTS_TOTAL
from libs.schemas.validation import ValidationResult

from app.deps import get_rate_limiter, get_validation_service, require_api_key
from app.services.validation_service import ValidationService

logger = get_logger(__name__)
router = APIRouter(prefix="/v1/validation")


class ValidateRequest(BaseModel):
    prescription_id: UUID


@router.post("/validate", response_model=ValidationResult)
async def validate_prescription(
    payload: ValidateRequest,
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: ValidationService = Depends(get_validation_service),
) -> ValidationResult:
    rate_limiter.check("validation")
    try:
        result = service.validate_by_id(payload.prescription_id)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "PRESCRIPTION_NOT_FOUND",
                "error_category": "NON_RETRYABLE",
                "message": "Prescription not found",
            },
        ) from None

    VALIDATION_RESULTS_TOTAL.labels(outcome=result.outcome.value).inc()
    logger.info(
        "validation.completed",
        prescription_id=str(result.prescription_id),
        outcome=result.outcome.value,
        violation_count=len(result.violations),
        warning_count=len(result.warnings),
    )
    return result


@router.post("/evaluate", response_model=ValidationResult)
async def evaluate_prescription(
    payload: dict[str, Any] = Body(...),
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: ValidationService = Depends(get_validation_service),
) -> ValidationResult:
    """Evaluate a prescription payload directly without persisting a validation record."""
    rate_limiter.check("validation")
    result = service.evaluate_context(payload, prescription_id=uuid4(), persist=False)
    VALIDATION_RESULTS_TOTAL.labels(outcome=result.outcome.value).inc()
    return result


@router.get("/{prescription_id}/result", response_model=ValidationResult)
async def get_validation_result(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: ValidationService = Depends(get_validation_service),
) -> ValidationResult:
    result = service.get_result(prescription_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "VALIDATION_RESULT_NOT_FOUND",
                "error_category": "NON_RETRYABLE",
                "message": "Validation result not found",
            },
        )
    return result
