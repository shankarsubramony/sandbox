"""Audit Service tests."""

from uuid import uuid4

import pytest

from libs.schemas.audit import AuditLogRequest


@pytest.fixture
def audit_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.audit_repo import AuditRepository
    from app.services.audit_service import AuditService

    data_dir = tmp_path / "data"
    (data_dir / "audit").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("AUDIT_SIGNING_KEY", "test-signing-key")
    get_settings.cache_clear()
    service = AuditService(AuditRepository(data_dir / "audit"), "test-signing-key")
    yield service
    get_settings.cache_clear()


def test_append_and_verify(audit_service):
    pid = uuid4()
    audit_service.append(AuditLogRequest(prescription_id=pid, event="RECEIVED", new_status="RECEIVED"))
    audit_service.append(
        AuditLogRequest(prescription_id=pid, event="VALIDATED", previous_status="RECEIVED", new_status="VALIDATED")
    )
    result = audit_service.verify(pid)
    assert result.valid
    assert result.entry_count == 2
