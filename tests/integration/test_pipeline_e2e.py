"""Full pipeline E2E test — submit Humira Rx through to SHIPPED."""

from __future__ import annotations

import importlib
import json
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).resolve().parents[2] / "test_fixtures"
HUMIRA_RX = json.loads((FIXTURES / "humira_rx.json").read_text(encoding="utf-8"))
RULES_SRC = Path(__file__).resolve().parents[2] / "config" / "rules"
ROOT = Path(__file__).resolve().parents[2]
BASE_PATHS = [str(ROOT / "libs"), str(ROOT)]


def _purge_app_modules() -> None:
    for mod in list(sys.modules):
        if mod == "app" or mod.startswith("app."):
            del sys.modules[mod]


def _make_client(service_dir: str, *, create: bool = False, mock: bool = False) -> TestClient:
    """Load one service app with isolated sys.path so `app` resolves correctly."""
    service_path = str(ROOT / service_dir)
    _purge_app_modules()
    sys.path = [p for p in sys.path if "/services/" not in p and "/mocks/" not in p]
    for p in reversed([service_path, *BASE_PATHS]):
        if p not in sys.path:
            sys.path.insert(0, p)
    if mock:
        main = importlib.import_module("app.main")
        return TestClient(main.app)
    cfg = importlib.import_module("app.config")
    cfg.get_settings.cache_clear()
    main = importlib.import_module("app.main")
    app = main.create_app() if create else main.app
    return TestClient(app)


@pytest.fixture
def pipeline_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    for sub in (
        "prescriptions",
        "validation",
        "patients",
        "eligibility",
        "prior_auth",
        "review",
        "shipping",
        "workflow",
        "audit",
        "outbox/shipping",
        "intake/incoming",
        "intake/quarantine",
        "intake/processed",
        "intake/failed",
    ):
        (data_dir / sub).mkdir(parents=True)

    services = {
        "intake": "http://intake",
        "validation": "http://validation",
        "patient": "http://patient",
        "eligibility": "http://eligibility",
        "prior_auth": "http://prior-auth",
        "review": "http://review",
        "shipping": "http://shipping",
        "coordinator": "http://coordinator",
        "audit": "http://audit",
    }
    services_file = tmp_path / "services.json"
    services_file.write_text(json.dumps(services), encoding="utf-8")

    for key, val in {
        "DATA_DIR": str(data_dir),
        "RULES_DIR": str(RULES_SRC),
        "CONFIG_RULES_DIR": str(RULES_SRC),
        "PROVIDER_API_KEYS": "dev-provider-key",
        "SERVICE_API_KEYS": "dev-service-key",
        "AUDIT_SIGNING_KEY": "test-audit-key",
        "JWT_SECRET": "test-jwt-secret",
        "PBM_BASE_URL": "http://pbm",
        "CRM_BASE_URL": "http://crm",
        "PA_AUTO_APPROVE_SECONDS": "0.3",
        "PA_WAIT_TIMEOUT_SECONDS": "5",
        "SERVICES_CONFIG": str(services_file),
        "COORDINATOR_URL": "http://coordinator",
    }.items():
        monkeypatch.setenv(key, val)

    clients = {
        "intake": _make_client("services/intake", create=True),
        "validation": _make_client("services/validation", create=True),
        "patient": _make_client("services/patient"),
        "eligibility": _make_client("services/eligibility"),
        "prior-auth": _make_client("services/prior_auth"),
        "review": _make_client("services/review"),
        "shipping": _make_client("services/shipping"),
        "coordinator": _make_client("services/coordinator"),
        "audit": _make_client("services/audit"),
        "pbm": _make_client("mocks/pbm", mock=True),
        "crm": _make_client("mocks/crm", mock=True),
    }

    def route_request(request: httpx.Request) -> httpx.Response:
        host = request.url.host or ""
        client = clients.get(host)
        if client is None:
            return httpx.Response(404, json={"error": f"unknown host {host}"})
        path = request.url.path or "/"
        headers = {k.decode(): v.decode() for k, v in request.headers.raw}
        body = json.loads(request.content) if request.content else None
        if request.method == "GET":
            resp = client.get(path, headers=headers)
        elif request.method == "POST":
            resp = client.post(path, json=body, headers=headers)
        else:
            return httpx.Response(405)
        try:
            content = resp.json()
        except Exception:
            content = {"raw": resp.text}
        return httpx.Response(resp.status_code, json=content)

    original_client = httpx.Client
    original_async_client = httpx.AsyncClient
    mock_transport = httpx.MockTransport(route_request)

    def routed_client(*args, **kwargs):
        kwargs["transport"] = mock_transport
        return original_client(*args, **kwargs)

    def routed_async_client(*args, **kwargs):
        kwargs["transport"] = mock_transport
        return original_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", routed_client)
    monkeypatch.setattr(httpx, "AsyncClient", routed_async_client)

    def routed_post(url, **kwargs):
        with routed_client() as c:
            return c.post(url, **kwargs)

    def routed_get(url, **kwargs):
        with routed_client() as c:
            return c.get(url, **kwargs)

    monkeypatch.setattr(httpx, "post", routed_post)
    monkeypatch.setattr(httpx, "get", routed_get)

    yield clients, data_dir


def test_pipeline_e2e_humira_to_shipped(pipeline_env):
    clients, data_dir = pipeline_env
    headers = {"X-API-Key": "dev-provider-key"}

    intake_resp = clients["intake"].post("/v1/prescriptions", json=HUMIRA_RX, headers=headers)
    assert intake_resp.status_code == 201
    prescription_id = intake_resp.json()["prescription_id"]

    coord_resp = clients["coordinator"].post(
        "/v1/pipeline/start",
        json={"prescription_id": prescription_id},
        headers=headers,
    )
    assert coord_resp.status_code == 200, coord_resp.text

    deadline = time.time() + 10
    while time.time() < deadline:
        st = clients["coordinator"].get(f"/v1/pipeline/{prescription_id}/status", headers=headers)
        if st.json().get("status") == "WAITING":
            break
        time.sleep(0.2)

    review = clients["review"].get(f"/v1/review/{prescription_id}", headers=headers)
    assert review.status_code == 200
    version = review.json()["version"]

    login = clients["review"].post("/v1/review/login", json={"username": "pharmacist", "password": "pharmacist"})
    token = login.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}", "If-Match": str(version)}

    approve = clients["review"].post(
        f"/v1/review/{prescription_id}/approve",
        json={"notes": "E2E approve"},
        headers=auth_headers,
    )
    assert approve.status_code == 200

    shipped_deadline = time.time() + 20
    final_status = None
    while time.time() < shipped_deadline:
        st = clients["coordinator"].get(f"/v1/pipeline/{prescription_id}/status", headers=headers)
        final_status = st.json()
        if final_status.get("status") == "COMPLETED" and final_status.get("current_step") == "SHIPPED":
            break
        time.sleep(0.3)

    assert final_status is not None
    assert final_status["status"] == "COMPLETED"
    assert final_status["current_step"] == "SHIPPED"

    shipping = clients["shipping"].get(f"/v1/shipping/{prescription_id}", headers=headers)
    assert shipping.status_code == 200
    assert shipping.json()["status"] == "CONFIRMED"

    audit = clients["audit"].get(f"/v1/audit/{prescription_id}/verify", headers={"X-API-Key": "dev-service-key"})
    assert audit.status_code == 200
    assert audit.json()["valid"] is True
