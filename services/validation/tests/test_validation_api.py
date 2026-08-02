import json
from pathlib import Path
from uuid import UUID

import pytest

from libs.schemas.prescription import PrescriptionRecord, PrescriptionStatus, ReceivedVia

FIXTURES = Path(__file__).resolve().parents[3] / "test_fixtures"
HUMIRA_RX = json.loads((FIXTURES / "humira_rx.json").read_text(encoding="utf-8"))


@pytest.fixture
def tmp_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    (data_dir / "prescriptions").mkdir(parents=True)
    (data_dir / "validation").mkdir(parents=True)
    rules_dir = Path(__file__).resolve().parents[3] / "config" / "rules"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("RULES_DIR", str(rules_dir))
    monkeypatch.setenv("PROVIDER_API_KEYS", "dev-provider-key")
    get_settings.cache_clear()
    yield data_dir
    get_settings.cache_clear()


@pytest.fixture
def client(tmp_data_dir: Path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


def _save_prescription(data_dir: Path, prescription_id: str, payload: dict) -> None:
    from datetime import datetime, timezone
    from uuid import uuid4

    record = PrescriptionRecord(
        **payload,
        prescription_id=UUID(prescription_id),
        version=1,
        status=PrescriptionStatus.RECEIVED,
        received_at=datetime.now(timezone.utc),
        received_via=ReceivedVia.API,
        provider_api_key_id="dev-provider-key",
        idempotency_key="test-key",
        correlation_id=uuid4(),
    )
    path = data_dir / "prescriptions" / f"{prescription_id}.json"
    path.write_text(record.model_dump_json(indent=2), encoding="utf-8")


def test_evaluate_valid_humira(client):
    response = client.post(
        "/v1/validation/evaluate",
        json=HUMIRA_RX,
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "VALID"
    assert body["passed"] is True


def test_evaluate_missing_dob_rejected(client):
    payload = dict(HUMIRA_RX)
    payload["patient"] = {
        "first_name": "John",
        "last_name": "Doe",
        "sex": "M",
    }
    response = client.post(
        "/v1/validation/evaluate",
        json=payload,
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "REJECTED"
    assert any(v["rule_id"] == "REQ_PATIENT_DOB" for v in body["violations"])


def test_validate_persisted_prescription(client, tmp_data_dir: Path):
    prescription_id = "550e8400-e29b-41d4-a716-446655440000"
    _save_prescription(tmp_data_dir, prescription_id, HUMIRA_RX)

    response = client.post(
        "/v1/validation/validate",
        json={"prescription_id": prescription_id},
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 200
    assert response.json()["outcome"] == "VALID"

    stored = tmp_data_dir / "validation" / f"{prescription_id}.json"
    assert stored.exists()

    get_response = client.get(
        f"/v1/validation/{prescription_id}/result",
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert get_response.status_code == 200
    assert get_response.json()["outcome"] == "VALID"


def test_validate_is_idempotent(client, tmp_data_dir: Path):
    prescription_id = "660e8400-e29b-41d4-a716-446655440001"
    _save_prescription(tmp_data_dir, prescription_id, HUMIRA_RX)
    headers = {"X-API-Key": "dev-provider-key"}
    first = client.post("/v1/validation/validate", json={"prescription_id": prescription_id}, headers=headers)
    second = client.post("/v1/validation/validate", json={"prescription_id": prescription_id}, headers=headers)
    assert first.json()["evaluated_at"] == second.json()["evaluated_at"]


from app.config import get_settings  # noqa: E402
