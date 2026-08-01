import json

import pytest

from conftest import HUMIRA_RX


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
