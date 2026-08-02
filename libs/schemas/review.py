"""Pharmacist review schemas — Phase 6.

Before shipping, a pharmacist must approve or reject each prescription.
Review tasks track queue status and support safe concurrent updates.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewStatus(str, Enum):
    """Whether the pharmacist has decided on this prescription."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ReviewDecision(BaseModel):
    """Record of a pharmacist's approve or reject action."""

    action: str
    pharmacist_id: str
    notes: str | None = None
    decided_at: datetime
    viewed_evidence_version: int


class ReviewTask(BaseModel):
    """Review queue item at data/review/{prescription_id}.json."""

    prescription_id: UUID
    review_task_id: UUID
    version: int = 1
    status: ReviewStatus = ReviewStatus.PENDING
    evidence_snapshot: dict[str, Any] = Field(default_factory=dict)
    decision: ReviewDecision | None = None
    created_at: datetime
    updated_at: datetime


class ReviewQueueItem(BaseModel):
    """Summary row shown in the pharmacist queue (minimum necessary PHI)."""

    prescription_id: UUID
    review_task_id: UUID
    version: int
    status: ReviewStatus
    patient_last_name: str | None = None
    drug_name: str | None = None
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime


class EnqueueReviewRequest(BaseModel):
    """Internal request to add a prescription to the review queue."""

    prescription_id: UUID
    evidence_snapshot: dict[str, Any] = Field(default_factory=dict)


class ReviewActionRequest(BaseModel):
    """Pharmacist notes when approving or rejecting."""

    notes: str | None = None
