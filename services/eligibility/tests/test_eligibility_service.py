"""Eligibility Service tests."""

from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from libs.schemas.eligibility import CoverageStatus, EligibilityVerifyRequest


@pytest.fixture
def eligibility_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.eligibility_repo import EligibilityRepository
    from app.services.eligibility_service import EligibilityService

    data_dir = tmp_path / "data"
    (data_dir / "eligibility").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    get_settings.cache_clear()
    service = EligibilityService(
        EligibilityRepository(data_dir / "eligibility"),
        pbm_base_url="http://mock",
        timeout=2.0,
    )
    yield service
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_aggregate_single_covered(eligibility_service):
    from libs.schemas.eligibility import PbmResponse

    status, pbm = eligibility_service._aggregate(None, [
        PbmResponse(pbm_id="express-scripts", status=CoverageStatus.COVERED),
        PbmResponse(pbm_id="cvs-caremark", status=CoverageStatus.NOT_COVERED),
    ])
    assert status == CoverageStatus.COVERED
    assert pbm == "express-scripts"


@pytest.mark.asyncio
async def test_verify_with_mock_pbm(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.eligibility_repo import EligibilityRepository
    from app.services.eligibility_service import EligibilityService
    from mocks.pbm.app.main import app as pbm_app

    data_dir = tmp_path / "data"
    (data_dir / "eligibility").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    get_settings.cache_clear()

    transport = ASGITransport(app=pbm_app)
    async with AsyncClient(transport=transport, base_url="http://test") as pbm_client:
        service = EligibilityService(EligibilityRepository(data_dir / "eligibility"), "http://test", 2.0)
        # Patch httpx to use our transport - simpler: call pbm directly in integration
        req = EligibilityVerifyRequest(
            prescription_id=uuid4(),
            patient_id=uuid4(),
            drug_ndc="0074-3799-02",
            payer_id="ESRX",
        )
        # Use real URL via ASGI - override service to use transport
        import httpx

        original = httpx.AsyncClient

        class PatchedClient(original):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = transport
                kwargs["base_url"] = "http://test"
                super().__init__(*args, **kwargs)

        monkeypatch.setattr("app.services.eligibility_service.httpx.AsyncClient", PatchedClient)
        result = await service.verify(req)
        assert result.status == CoverageStatus.COVERED
        assert result.pbm_responses[0].prior_auth_required is True

    get_settings.cache_clear()
