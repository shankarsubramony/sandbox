"""Shipping Service tests."""

from uuid import uuid4

import pytest

from libs.schemas.shipping import ShippingHandoffRequest, ShippingStatus


@pytest.fixture
def shipping_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.shipping_repo import ShippingRepository
    from app.services.shipping_service import ShippingService

    data_dir = tmp_path / "data"
    (data_dir / "shipping").mkdir(parents=True)
    (data_dir / "outbox" / "shipping").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("CRM_BASE_URL", "http://test")
    get_settings.cache_clear()
    service = ShippingService(
        ShippingRepository(data_dir / "shipping"),
        data_dir / "outbox" / "shipping",
        "http://test",
    )
    yield service
    get_settings.cache_clear()


def test_idempotent_handoff(shipping_service, monkeypatch):
    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"order_id": "CRM-123", "status": "CONFIRMED", "prescription_id": "test"}

    monkeypatch.setattr(
        "app.services.shipping_service.httpx.post",
        lambda *args, **kwargs: FakeResponse(),
    )
    pid = uuid4()
    req = ShippingHandoffRequest(prescription_id=pid)
    first = shipping_service.handoff(req)
    second = shipping_service.handoff(req)
    assert first.command_id == second.command_id
    assert second.status == ShippingStatus.CONFIRMED
