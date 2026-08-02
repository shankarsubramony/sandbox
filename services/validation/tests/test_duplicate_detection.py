from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from app.config import get_settings
from app.repositories.prescription_reader import PrescriptionReader
from app.repositories.validation_repo import ValidationRepository
from app.services.validation_service import ValidationService
from libs.schemas.prescription import PrescriptionRecord, PrescriptionStatus, ReceivedVia
from libs.schemas.validation import ValidationOutcome


@pytest.fixture
def validation_service(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    (data_dir / "prescriptions").mkdir(parents=True)
    (data_dir / "validation").mkdir(parents=True)
    rules_dir = Path(__file__).resolve().parents[3] / "config" / "rules"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("RULES_DIR", str(rules_dir))
    get_settings.cache_clear()
    yield (
        ValidationService(
            rules_dir=rules_dir,
            validation_repo=ValidationRepository(data_dir / "validation"),
            prescription_reader=PrescriptionReader(data_dir / "prescriptions"),
        ),
        data_dir,
    )
    get_settings.cache_clear()


def _record(payload: dict) -> PrescriptionRecord:
    return PrescriptionRecord(
        **payload,
        prescription_id=uuid4(),
        version=1,
        status=PrescriptionStatus.RECEIVED,
        received_at=datetime.now(timezone.utc),
        received_via=ReceivedVia.API,
        provider_api_key_id="test",
        idempotency_key="k1",
        correlation_id=uuid4(),
    )


def test_duplicate_suspected_flags_warning(validation_service):
    service, data_dir = validation_service
    base = {
        "patient": {"first_name": "Jane", "last_name": "Smith", "date_of_birth": date(1975, 3, 15), "sex": "F"},
        "therapy": {"name": "RA", "indication": "Moderate RA"},
        "drug": {
            "name": "Humira",
            "ndc": "0074-3799-02",
            "strength": "40mg",
            "dosage_form": "Syringe",
            "quantity": 2,
            "days_supply": 30,
            "directions": "Inject every other week",
            "is_titration": False,
        },
        "prescriber": {
            "npi": "1234567893",
            "dea": "AB1234567",
            "first_name": "Robert",
            "last_name": "Johnson",
            "phone": "5551234567",
            "address": {"line1": "100 Medical Center Dr", "city": "Memphis", "state": "TN", "zip": "38103"},
        },
        "written_date": date(2026, 7, 15),
    }
    first = _record(base)
    second = _record({**base, "external_reference_id": "RX-DUP-2"})
    for record in (first, second):
        path = data_dir / "prescriptions" / f"{record.prescription_id}.json"
        path.write_text(record.model_dump_json(indent=2), encoding="utf-8")

    result = service.evaluate_prescription(second, persist=False)
    assert result.outcome.value == ValidationOutcome.VALID_WITH_WARNINGS
    assert any(w.rule_id == "DUP_SUSPECTED" for w in result.warnings)
