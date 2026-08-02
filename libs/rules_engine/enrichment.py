from __future__ import annotations

import re
from datetime import date
from typing import Any


def compute_age_from_dob(dob: date, today: date | None = None) -> int | None:
    if dob is None:
        return None
    reference = today or date.today()
    age = reference.year - dob.year
    if (reference.month, reference.day) < (dob.month, dob.day):
        age -= 1
    return age


def npi_luhn_valid(npi: str | None) -> bool:
    if not npi or not re.fullmatch(r"\d{10}", npi):
        return False
    digits = [int(d) for d in f"80840{npi}"]
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            doubled = digit * 2
            total += doubled - 9 if doubled > 9 else doubled
        else:
            total += digit
    return total % 10 == 0


def dea_format_valid(dea: str | None) -> bool:
    if not dea:
        return False
    normalized = dea.upper()
    return bool(re.fullmatch(r"[A-Z]{2}\d{7}", normalized))


def ndc_format_valid(ndc: str | None) -> bool:
    if not ndc:
        return False
    normalized = re.sub(r"\D", "", ndc)
    if len(normalized) == 10:
        normalized = f"0{normalized}"
    return len(normalized) == 11 and normalized.isdigit()


def titration_schedule_valid(drug: dict[str, Any]) -> bool:
    if not drug.get("is_titration"):
        return True
    schedule = drug.get("titration_schedule") or []
    return len(schedule) > 0


def enrich_prescription_context(
    context: dict[str, Any],
    *,
    is_duplicate_suspected: bool = False,
    today: date | None = None,
) -> dict[str, Any]:
    reference = today or date.today()
    patient = context.get("patient") or {}
    prescriber = context.get("prescriber") or {}
    drug = context.get("drug") or {}
    written_date_raw = context.get("written_date")

    written_date: date | None = None
    if isinstance(written_date_raw, date):
        written_date = written_date_raw
    elif isinstance(written_date_raw, str) and written_date_raw:
        try:
            written_date = date.fromisoformat(written_date_raw)
        except ValueError:
            written_date = None

    dob: date | None = None
    dob_raw = patient.get("date_of_birth")
    if isinstance(dob_raw, date):
        dob = dob_raw
    elif isinstance(dob_raw, str) and dob_raw:
        try:
            dob = date.fromisoformat(dob_raw)
        except ValueError:
            dob = None

    days_ago: int | None = None
    in_future = False
    if written_date is not None:
        days_ago = (reference - written_date).days
        in_future = written_date > reference

    enriched = dict(context)
    enriched["_derived"] = {
        "patient": {
            "age_from_dob": compute_age_from_dob(dob, reference) if dob else None,
        },
        "prescriber": {
            "npi_luhn_valid": npi_luhn_valid(prescriber.get("npi")),
            "dea_format_valid": dea_format_valid(prescriber.get("dea")),
        },
        "drug": {
            "ndc_format_valid": ndc_format_valid(drug.get("ndc")),
        },
        "written_date_days_ago": days_ago,
        "written_date_in_future": in_future,
        "is_duplicate_suspected": is_duplicate_suspected,
        "titration_schedule_valid": titration_schedule_valid(drug),
    }
    return enriched
