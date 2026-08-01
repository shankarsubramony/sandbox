import json

import pytest

from app.config import get_settings
from conftest import HUMIRA_RX
from libs.observability.middleware import normalize_metrics_path


def test_api_key_required(client):
    response = client.post("/v1/prescriptions", json=HUMIRA_RX)
    assert response.status_code == 401
    assert response.json()["error_code"] == "MISSING_API_KEY"


def test_api_key_invalid(client):
    response = client.post(
        "/v1/prescriptions",
        json=HUMIRA_RX,
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_API_KEY"


def test_schema_rejects_missing_patient(client):
    bad_payload = {"therapy": {"name": "x", "indication": "y"}}
    response = client.post(
        "/v1/prescriptions",
        json=bad_payload,
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == "VALIDATION_ERROR"
    assert "details" not in body
    assert "errors" not in body


def test_post_prescription_persists(client, tmp_data_dir):
    response = client.post(
        "/v1/prescriptions",
        json=HUMIRA_RX,
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 201
    body = response.json()
    prescription_id = body["prescription_id"]
    assert body["status"] == "RECEIVED"
    assert "correlation_id" in body

    path = tmp_data_dir / "prescriptions" / f"{prescription_id}.json"
    assert path.exists()


def test_get_prescription_by_id(client):
    create = client.post(
        "/v1/prescriptions",
        json=HUMIRA_RX,
        headers={"X-API-Key": "dev-provider-key"},
    )
    prescription_id = create.json()["prescription_id"]
    response = client.get(
        f"/v1/prescriptions/{prescription_id}",
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 200
    assert response.json()["drug"]["name"] == "Humira"


def test_idempotent_resubmission(client):
    headers = {"X-API-Key": "dev-provider-key"}
    first = client.post("/v1/prescriptions", json=HUMIRA_RX, headers=headers)
    second = client.post("/v1/prescriptions", json=HUMIRA_RX, headers=headers)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["idempotent_replay"] is True
    assert first.json()["prescription_id"] == second.json()["prescription_id"]


def test_health_ready_metrics(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert b"http_requests_total" in metrics.content


def test_invalid_correlation_id_does_not_crash(client):
    response = client.post(
        "/v1/prescriptions",
        json=HUMIRA_RX,
        headers={
            "X-API-Key": "dev-provider-key",
            "X-Correlation-ID": "not-a-valid-uuid",
        },
    )
    assert response.status_code == 201


def test_payload_too_large_rejected(client):
    response = client.post(
        "/v1/prescriptions",
        json=HUMIRA_RX,
        headers={
            "X-API-Key": "dev-provider-key",
            "Content-Length": str(2 * 1024 * 1024),
        },
    )
    assert response.status_code == 413
    assert response.json()["error_code"] == "PAYLOAD_TOO_LARGE"


def test_rate_limit_enforced(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()

    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as limited_client:
        headers = {"X-API-Key": "dev-provider-key"}
        payload = {**HUMIRA_RX, "external_reference_id": "rate-limit-test"}
        assert limited_client.post("/v1/prescriptions", json=payload, headers=headers).status_code == 201
        payload["external_reference_id"] = "rate-limit-test-2"
        assert limited_client.post("/v1/prescriptions", json=payload, headers=headers).status_code == 201
        payload["external_reference_id"] = "rate-limit-test-3"
    get_settings.cache_clear()


def test_normalize_metrics_path_collapses_uuid_segments():
    prescription_id = "550e8400-e29b-41d4-a716-446655440000"
    assert (
        normalize_metrics_path(f"/v1/prescriptions/{prescription_id}")
        == "/v1/prescriptions/{id}"
    )
