"""Pharmacist review queue and approve/reject logic."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx

from libs.schemas.review import (
    EnqueueReviewRequest,
    ReviewDecision,
    ReviewQueueItem,
    ReviewStatus,
    ReviewTask,
)

from app.repositories.review_repo import ReviewRepository


class ReviewService:
    """Manages review queue with optimistic concurrency via version numbers."""

    def __init__(self, repository: ReviewRepository, coordinator_url: str) -> None:
        self.repository = repository
        self.coordinator_url = coordinator_url.rstrip("/")

    def enqueue(self, request: EnqueueReviewRequest) -> ReviewTask:
        """Add a prescription to the review queue (idempotent)."""
        existing = self.repository.get(str(request.prescription_id))
        if existing:
            return existing
        now = datetime.now(timezone.utc)
        task = ReviewTask(
            prescription_id=request.prescription_id,
            review_task_id=uuid4(),
            version=1,
            status=ReviewStatus.PENDING,
            evidence_snapshot=request.evidence_snapshot,
            created_at=now,
            updated_at=now,
        )
        return self.repository.save(task)

    def get_queue(self) -> list[ReviewQueueItem]:
        """Return pending review items with minimum necessary PHI."""
        items: list[ReviewQueueItem] = []
        for task in self.repository.list_all():
            if task.status != ReviewStatus.PENDING:
                continue
            snap = task.evidence_snapshot
            items.append(
                ReviewQueueItem(
                    prescription_id=task.prescription_id,
                    review_task_id=task.review_task_id,
                    version=task.version,
                    status=task.status,
                    patient_last_name=snap.get("patient_last_name"),
                    drug_name=snap.get("drug_name"),
                    warnings=snap.get("warnings", []),
                    created_at=task.created_at,
                )
            )
        return sorted(items, key=lambda i: i.created_at)

    def get_task(self, prescription_id: UUID) -> ReviewTask | None:
        return self.repository.get(str(prescription_id))

    def approve(self, prescription_id: UUID, version: int, pharmacist_id: str, notes: str | None = None) -> ReviewTask:
        """Approve a prescription; returns 409 if version is stale."""
        task = self._mutate(
            prescription_id,
            version,
            pharmacist_id,
            action="APPROVE",
            notes=notes,
            new_status=ReviewStatus.APPROVED,
        )
        self._notify_coordinator_resume(prescription_id)
        return task

    def reject(self, prescription_id: UUID, version: int, pharmacist_id: str, notes: str | None = None) -> ReviewTask:
        """Reject a prescription; returns 409 if version is stale."""
        return self._mutate(
            prescription_id,
            version,
            pharmacist_id,
            action="REJECT",
            notes=notes,
            new_status=ReviewStatus.REJECTED,
        )

    def _mutate(
        self,
        prescription_id: UUID,
        expected_version: int,
        pharmacist_id: str,
        *,
        action: str,
        notes: str | None,
        new_status: ReviewStatus,
    ) -> ReviewTask:
        task = self.repository.get(str(prescription_id))
        if task is None:
            raise KeyError(str(prescription_id))
        if task.version != expected_version:
            raise ValueError("VERSION_CONFLICT")
        if task.status != ReviewStatus.PENDING:
            raise ValueError("ALREADY_DECIDED")
        now = datetime.now(timezone.utc)
        task.status = new_status
        task.version += 1
        task.decision = ReviewDecision(
            action=action,
            pharmacist_id=pharmacist_id,
            notes=notes,
            decided_at=now,
            viewed_evidence_version=expected_version,
        )
        task.updated_at = now
        return self.repository.save(task)

    def _notify_coordinator_resume(self, prescription_id: UUID) -> None:
        """Tell the pipeline coordinator to continue after pharmacist approval."""
        try:
            httpx.post(
                f"{self.coordinator_url}/v1/pipeline/{prescription_id}/resume",
                headers={"X-API-Key": "dev-provider-key"},
                timeout=10.0,
            )
        except httpx.HTTPError:
            pass
