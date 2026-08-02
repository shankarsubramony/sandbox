"""Pipeline workflow schemas — Phase 7.

The coordinator tracks each prescription's journey through all pipeline steps.
Checkpoints are saved so work can pause (for pharmacist review) and resume.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    """High-level state of the end-to-end pipeline."""

    IN_PROGRESS = "IN_PROGRESS"
    WAITING = "WAITING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"


class WorkflowStep(str, Enum):
    """Named steps the coordinator executes in order."""

    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    VALIDATED = "VALIDATED"
    PATIENT_RESOLVED = "PATIENT_RESOLVED"
    ELIGIBILITY_CHECK = "ELIGIBILITY_CHECK"
    PA_EVALUATED = "PA_EVALUATED"
    PENDING_REVIEW = "PENDING_REVIEW"
    PHARMACIST_APPROVED = "PHARMACIST_APPROVED"
    SHIPPING = "SHIPPING"
    SHIPPED = "SHIPPED"


class OutboxEntry(BaseModel):
    """Record of a write-ahead intent for one pipeline step."""

    step: str
    status: str
    idempotency_key: str
    completed_at: datetime | None = None
    error: str | None = None


class WorkflowCheckpoint(BaseModel):
    """Saved workflow state at data/workflow/{prescription_id}.json."""

    prescription_id: UUID
    workflow_id: UUID
    current_step: WorkflowStep
    status: WorkflowStatus
    version: int = 1
    correlation_id: UUID | None = None
    steps_completed: list[str] = Field(default_factory=list)
    outbox: list[OutboxEntry] = Field(default_factory=list)
    retry_count: int = 0
    last_updated: datetime
    context: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None


class PipelineStartRequest(BaseModel):
    """Request to begin processing a prescription through the pipeline."""

    prescription_id: UUID
    correlation_id: UUID | None = None
