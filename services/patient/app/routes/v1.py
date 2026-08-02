"""Patient Service HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from libs.schemas.patient import FindOrCreateRequest, FindOrCreateResponse, PatientRecord

from app.deps import get_patient_service, require_api_key
from app.services.patient_service import PatientService

router = APIRouter(prefix="/v1/patients")


@router.post("/find-or-create", response_model=FindOrCreateResponse)
async def find_or_create(
    payload: FindOrCreateRequest,
    _: str = Depends(require_api_key),
    service: PatientService = Depends(get_patient_service),
) -> FindOrCreateResponse:
    return service.find_or_create(payload)


@router.get("/{patient_id}", response_model=PatientRecord)
async def get_patient(
    patient_id: UUID,
    _: str = Depends(require_api_key),
    service: PatientService = Depends(get_patient_service),
) -> PatientRecord:
    record = service.get(patient_id)
    if record is None:
        raise HTTPException(status_code=404, detail={"error_code": "PATIENT_NOT_FOUND", "message": "Not found"})
    return record


@router.get("", response_model=list[PatientRecord])
async def search_patients(
    last_name: str | None = Query(default=None),
    _: str = Depends(require_api_key),
    service: PatientService = Depends(get_patient_service),
) -> list[PatientRecord]:
    return service.search(last_name=last_name)
