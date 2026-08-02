"""Prior Auth Service tests."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from libs.schemas.prior_auth import PaEvaluateRequest, PaStatus


@pytest.fixture
def pa_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.pa_repo import PriorAuthRepository
    from app.services.pa_service import PriorAuthService

    rules_src = Path(__file__).resolve().parents[3] / "config" / "rules"
    data_dir = tmp_path / "data"
    (data_dir / "prior_auth").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("RULES_DIR", str(rules_src))
    monkeypatch.setenv("PA_AUTO_APPROVE_SECONDS", "0.2")
    get_settings.cache_clear()
    service = PriorAuthService(
        PriorAuthRepository(data_dir / "prior_auth"),
        rules_dir=rules_src,
        rule_set_id="prior_auth_v1",
        rule_set_version="1.0.0",
        auto_approve_seconds=0.2,
    )
    yield service
    get_settings.cache_clear()


def test_humira_requires_pa(pa_service):
    humira = json.loads((Path(__file__).resolve().parents[3] / "test_fixtures" / "humira_rx.json").read_text())
    case = pa_service.evaluate(
        PaEvaluateRequest(prescription_id=uuid4(), prescription_context=humira, pbm_prior_auth_required=True)
    )
    assert case.required
    assert case.status == PaStatus.PENDING


def test_lisinopril_not_required(pa_service):
    context = {
        "patient": {"first_name": "John", "last_name": "Doe", "date_of_birth": "1980-01-01", "sex": "M"},
        "drug": {"name": "Lisinopril", "ndc": "68180-0517-01"},
    }
    case = pa_service.evaluate(PaEvaluateRequest(prescription_id=uuid4(), prescription_context=context))
    assert case.status == PaStatus.NOT_REQUIRED


def test_auto_approve(pa_service):
    humira = json.loads((Path(__file__).resolve().parents[3] / "test_fixtures" / "humira_rx.json").read_text())
    pid = uuid4()
    pa_service.evaluate(PaEvaluateRequest(prescription_id=pid, prescription_context=humira, pbm_prior_auth_required=True))
    resolved = pa_service.wait_for_resolution(pid, timeout=2.0)
    assert resolved is not None
    assert resolved.status == PaStatus.APPROVED
