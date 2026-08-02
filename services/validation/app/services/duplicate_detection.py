from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from libs.schemas.prescription import PrescriptionRecord


def _parse_date(value: Any) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _patient_key(patient: dict[str, Any]) -> tuple[str, str, str] | None:
    last_name = patient.get("last_name")
    dob = _parse_date(patient.get("date_of_birth"))
    sex = patient.get("sex")
    if not last_name or dob is None or not sex:
        return None
    return str(last_name).strip().lower(), dob.isoformat(), str(sex)


def is_duplicate_suspected(
    context: dict[str, Any],
    other_prescriptions: list[PrescriptionRecord],
    *,
    exclude_prescription_id: UUID | None = None,
    window_days: int = 30,
) -> bool:
    patient = context.get("patient") or {}
    drug = context.get("drug") or {}
    prescriber = context.get("prescriber") or {}
    written_date = _parse_date(context.get("written_date"))

    patient_key = _patient_key(patient)
    ndc = drug.get("ndc")
    npi = prescriber.get("npi")
    if not patient_key or not ndc or not npi or written_date is None:
        return False

    for record in other_prescriptions:
        if exclude_prescription_id and record.prescription_id == exclude_prescription_id:
            continue
        other_context = record.model_dump(mode="json")
        other_patient_key = _patient_key(other_context.get("patient") or {})
        other_written = _parse_date(other_context.get("written_date"))
        if other_patient_key != patient_key:
            continue
        if (other_context.get("drug") or {}).get("ndc") != ndc:
            continue
        if (other_context.get("prescriber") or {}).get("npi") != npi:
            continue
        if other_written is None:
            continue
        if abs((written_date - other_written).days) <= window_days:
            return True
    return False
