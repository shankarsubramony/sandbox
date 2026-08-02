"""Prior authorization schemas — Phase 5.

Prior authorization (PA) is extra insurer approval needed for expensive or
specialty drugs. The PA service tracks each case from evaluation through
approval or denial.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class PaStatus(str, Enum):
    """Lifecycle state of a prior authorization case."""

    NOT_REQUIRED = "NOT_REQUIRED"
    REQUIRED = "REQUIRED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    DENIED = "DENIED"
    EXPIRED = "EXPIRED"


class PaEvaluateRequest(BaseModel):
    """Input for evaluating whether PA is needed and creating a case."""

    prescription_id: UUID
    patient_id: UUID | None = None
    prescription_context: dict[str, Any] = Field(default_factory=dict)
    pbm_prior_auth_required: bool = False


class PaCase(BaseModel):
    """Stored PA case at data/prior_auth/{prescription_id}.json."""

    prescription_id: UUID
    case_id: UUID
    status: PaStatus
    required: bool
    payer_reference: str | None = None
    rule_hits: list[dict[str, Any]] = Field(default_factory=list)
    decision_notes: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
