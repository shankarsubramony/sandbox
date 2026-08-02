"""Review Service tests."""

from uuid import uuid4

import pytest

from libs.schemas.review import EnqueueReviewRequest, ReviewStatus


@pytest.fixture
def review_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.review_repo import ReviewRepository
    from app.services.review_service import ReviewService

    data_dir = tmp_path / "data"
    (data_dir / "review").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    get_settings.cache_clear()
    service = ReviewService(ReviewRepository(data_dir / "review"), coordinator_url="http://localhost:8009")
    yield service
    get_settings.cache_clear()


def test_enqueue_and_approve(review_service):
    pid = uuid4()
    task = review_service.enqueue(EnqueueReviewRequest(prescription_id=pid, evidence_snapshot={"drug_name": "Humira"}))
    assert task.status == ReviewStatus.PENDING
    approved = review_service.approve(pid, 1, "pharmacist-1")
    assert approved.status == ReviewStatus.APPROVED


def test_stale_version_conflict(review_service):
    pid = uuid4()
    review_service.enqueue(EnqueueReviewRequest(prescription_id=pid))
    with pytest.raises(ValueError, match="VERSION_CONFLICT"):
        review_service.approve(pid, 99, "pharmacist-1")
