from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import ValidationError

from libs.schemas.prescription import (
    PrescriptionInput,
    PrescriptionRecord,
    PrescriptionResponse,
    PrescriptionStatus,
    ReceivedVia,
)

SAFE_FILENAME = re.compile(r"^[A-Za-z0-9._-]+\.json$")


def compute_idempotency_key(provider_api_key_id: str, external_reference_id: str | None) -> str | None:
    if not external_reference_id:
        return None
    raw = f"{provider_api_key_id}:{external_reference_id}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_age_from_dob(dob: date) -> int:
    today = date.today()
    age = today.year - dob.year
    if (today.month, today.day) < (dob.month, dob.day):
        age -= 1
    return age


def normalize_prescription(
    payload: PrescriptionInput,
    *,
    provider_api_key_id: str,
    received_via: ReceivedVia,
    correlation_id: UUID | None = None,
) -> PrescriptionRecord:
    correlation = correlation_id or uuid4()
    if payload.patient.age is None:
        payload.patient.age = compute_age_from_dob(payload.patient.date_of_birth)

    return PrescriptionRecord(
        prescription_id=uuid4(),
        version=1,
        status=PrescriptionStatus.RECEIVED,
        received_at=datetime.now(timezone.utc),
        received_via=received_via,
        provider_api_key_id=provider_api_key_id,
        idempotency_key=compute_idempotency_key(provider_api_key_id, payload.external_reference_id) or "",
        correlation_id=correlation,
        patient=payload.patient,
        therapy=payload.therapy,
        drug=payload.drug,
        prescriber=payload.prescriber,
        written_date=payload.written_date,
        external_reference_id=payload.external_reference_id,
    )


def to_response(record: PrescriptionRecord, *, idempotent_replay: bool = False) -> PrescriptionResponse:
    return PrescriptionResponse(
        prescription_id=record.prescription_id,
        status=record.status,
        received_at=record.received_at,
        received_via=record.received_via,
        correlation_id=record.correlation_id,
        idempotency_key=record.idempotency_key,
        idempotent_replay=idempotent_replay,
    )


def validate_filename(filename: str) -> None:
    if ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError("Invalid filename: path traversal detected")
    if not SAFE_FILENAME.match(filename):
        raise ValueError("Invalid filename: must match [A-Za-z0-9._-]+.json")


def validate_file_size(path: Path, max_bytes: int = 1_048_576) -> None:
    if path.stat().st_size > max_bytes:
        raise ValueError("File exceeds maximum size of 1MB")


def parse_prescription_json(raw: str) -> PrescriptionInput:
    try:
        return PrescriptionInput.model_validate_json(raw)
    except ValidationError as exc:
        raise ValueError(f"Schema validation failed: {exc.errors()[0]['msg']}") from exc
