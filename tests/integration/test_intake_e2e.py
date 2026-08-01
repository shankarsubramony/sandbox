import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).resolve().parents[2] / "test_fixtures"
HUMIRA_RX = json.loads((FIXTURES / "humira_rx.json").read_text(encoding="utf-8"))


@pytest.fixture
def e2e_client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    for sub in (
        "prescriptions",
        "intake/incoming",
        "intake/quarantine",
        "intake/processed",
        "intake/failed",
    ):
        (data_dir / sub).mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("PROVIDER_API_KEYS", "dev-provider-key")

    from app.config import get_settings
    from app.main import create_app

    get_settings.cache_clear()
    with TestClient(create_app()) as client:
        yield client, data_dir
    get_settings.cache_clear()


def test_intake_e2e_api_and_folder(e2e_client):
    client, data_dir = e2e_client

    api_response = client.post(
        "/v1/prescriptions",
        json=HUMIRA_RX,
        headers={"X-API-Key": "dev-provider-key"},
    )
    assert api_response.status_code == 201
    prescription_id = api_response.json()["prescription_id"]
    assert (data_dir / "prescriptions" / f"{prescription_id}.json").exists()

    folder_payload = dict(HUMIRA_RX)
    folder_payload["external_reference_id"] = "RX-FOLDER-E2E"
    incoming = data_dir / "intake" / "incoming" / "e2e-rx.json"
    incoming.write_text(json.dumps(folder_payload), encoding="utf-8")

    from app.repositories.prescription_repo import PrescriptionRepository
    from app.services.folder_watcher import FolderWatcherService

    watcher = FolderWatcherService(data_dir / "intake", PrescriptionRepository(data_dir / "prescriptions"))
    watcher._process_file(incoming)

    assert (data_dir / "intake" / "processed" / "e2e-rx.json").exists()
    assert len(list((data_dir / "prescriptions").glob("*.json"))) == 2
