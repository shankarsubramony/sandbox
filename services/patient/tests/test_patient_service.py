"""Patient Service tests."""

from datetime import date

import pytest

from libs.schemas.patient import FindOrCreateRequest, MatchStatus
from libs.schemas.prescription import Patient


@pytest.fixture
def patient_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.patient_repo import PatientRepository
    from app.services.patient_service import PatientService

    data_dir = tmp_path / "data"
    (data_dir / "patients").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    get_settings.cache_clear()
    service = PatientService(PatientRepository(data_dir / "patients"))
    yield service
    get_settings.cache_clear()


def _req(first: str = "Jane", last: str = "Smith") -> FindOrCreateRequest:
    return FindOrCreateRequest(
        patient=Patient(first_name=first, last_name=last, date_of_birth=date(1975, 3, 15), sex="F")
    )


def test_creates_new_patient(patient_service):
    result = patient_service.find_or_create(_req())
    assert result.match_status == MatchStatus.CREATED


def test_returns_existing_on_match(patient_service):
    first = patient_service.find_or_create(_req())
    second = patient_service.find_or_create(_req())
    assert second.match_status == MatchStatus.MATCHED
    assert first.patient.patient_id == second.patient.patient_id


def test_match_conflict_on_ambiguous_first_name(patient_service):
    patient_service.find_or_create(_req(first="Jane"))
    patient_service.find_or_create(_req(first="Janet"))
    conflict = patient_service.find_or_create(_req(first="Sarah"))
    assert conflict.match_status == MatchStatus.MATCH_CONFLICT
