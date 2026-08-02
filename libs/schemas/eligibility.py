"""Eligibility check schemas — Phase 5.

When the pipeline checks whether a patient's insurance covers a drug, results
are stored here. Multiple PBM (Pharmacy Benefit Manager) responses may be
aggregated into one final coverage decision.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CoverageStatus(str, Enum):
    """Overall coverage outcome after aggregating PBM responses."""

    COVERED = "COVERED"
    NOT_COVERED = "NOT_COVERED"
    PENDING = "PENDING"
    COVERAGE_CONFLICT = "COVERAGE_CONFLICT"
    UNKNOWN = "UNKNOWN"


class PbmResponse(BaseModel):
    """Raw response from one PBM adapter."""

    pbm_id: str
    payer_id: str | None = None
    status: CoverageStatus
    copay: float | None = None
    prior_auth_required: bool = False
    message: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class EligibilityVerifyRequest(BaseModel):
    """Input for checking insurance coverage for a prescription."""

    prescription_id: UUID
    patient_id: UUID
    payer_id: str | None = None
    member_id: str | None = None
    drug_ndc: str
    idempotency_key: str | None = None


class EligibilityResult(BaseModel):
    """Stored eligibility outcome at data/eligibility/{prescription_id}.json."""

    prescription_id: UUID
    patient_id: UUID
    status: CoverageStatus
    selected_pbm: str | None = None
    pbm_responses: list[PbmResponse] = Field(default_factory=list)
    idempotency_key: str
    verified_at: datetime
