import pytest

from conftest import HUMIRA_PATIENT_REQUEST


@pytest.fixture
def client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    (data_dir / "patients").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("PROVIDER_API_KEYS", "dev-provider-key")
    from app.config import get_settings

    get_settings.cache_clear()
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def test_find_or_create_api(client):
    response = client.post(
        "/v1/patients/find-or-create",
        json=HUMIRA_PATIENT_REQUEST,
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert response.status_code == 200
    assert response.json()["match_status"] == "CREATED"
