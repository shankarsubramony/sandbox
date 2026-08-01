import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[3] / "test_fixtures"
HUMIRA_RX = json.loads((FIXTURES / "humira_rx.json").read_text(encoding="utf-8"))


@pytest.fixture
def tmp_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    (data_dir / "prescriptions").mkdir(parents=True)
    (data_dir / "intake" / "incoming").mkdir(parents=True)
    (data_dir / "intake" / "quarantine").mkdir(parents=True)
    (data_dir / "intake" / "processed").mkdir(parents=True)
    (data_dir / "intake" / "failed").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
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


from app.config import get_settings  # noqa: E402
