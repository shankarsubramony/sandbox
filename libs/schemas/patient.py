"""Patient profile schemas — Phase 3.

A patient record is the pharmacy's long-lived profile for a person receiving
specialty medications. It stores demographics, insurance, and shipping address
used by later pipeline steps (eligibility, shipping).
"""

from datetime import date, datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from libs.schemas.prescription import Address, Patient


class MatchStatus(str, Enum):
    """How the patient was matched during find-or-create."""

    CREATED = "CREATED"
    MATCHED = "MATCHED"
    MATCH_CONFLICT = "MATCH_CONFLICT"


class InsuranceInfo(BaseModel):
    """Insurance details carried on the prescription for MVP."""

    payer_id: str = Field(min_length=1, max_length=50)
    member_id: str = Field(min_length=1, max_length=50)
    group_id: str | None = None
    plan_name: str | None = None


class PatientRecord(BaseModel):
    """Full patient profile stored at data/patients/{patient_id}.json."""

    patient_id: UUID
    version: int = 1
    first_name: str
    last_name: str
    date_of_birth: date
    sex: Literal["M", "F", "U"]
    insurance: InsuranceInfo | None = None
    shipping_address: Address | None = None
    match_status: MatchStatus = MatchStatus.CREATED
    created_at: datetime
    updated_at: datetime


class FindOrCreateRequest(BaseModel):
    """Input for matching or creating a patient from prescription demographics."""

    patient: Patient
    insurance: InsuranceInfo | None = None
    shipping_address: Address | None = None
    prescription_id: UUID | None = None


class FindOrCreateResponse(BaseModel):
    """Result of find-or-create including whether we matched or created."""

    patient: PatientRecord
    match_status: MatchStatus
    idempotent_replay: bool = False
