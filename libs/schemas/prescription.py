from datetime import date, datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PrescriptionStatus(str, Enum):
    RECEIVED = "RECEIVED"


class ReceivedVia(str, Enum):
    API = "api"
    FOLDER = "folder"


class Address(BaseModel):
    line1: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=2, max_length=2)
    zip: str = Field(min_length=5, max_length=10)


class Patient(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date
    sex: Literal["M", "F", "U"]
    age: int | None = Field(default=None, ge=0, le=120)

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def parse_dob(cls, value: object) -> object:
        if isinstance(value, str):
            return date.fromisoformat(value)
        return value


class Therapy(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    indication: str = Field(min_length=1, max_length=500)


class TitrationStep(BaseModel):
    dose: str = Field(min_length=1, max_length=200)
    duration_days: int = Field(ge=1)
    instructions: str = Field(min_length=1, max_length=500)


class Drug(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    ndc: str = Field(min_length=1, max_length=20)
    strength: str = Field(min_length=1, max_length=100)
    dosage_form: str = Field(min_length=1, max_length=100)
    quantity: float = Field(gt=0)
    days_supply: int = Field(ge=1, le=365)
    directions: str = Field(min_length=1, max_length=1000)
    is_titration: bool = False
    titration_schedule: list[TitrationStep] = Field(default_factory=list)


class Prescriber(BaseModel):
    npi: str = Field(min_length=10, max_length=10)
    dea: str = Field(min_length=1, max_length=20)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=10, max_length=20)
    address: Address


class PrescriptionInput(BaseModel):
    patient: Patient
    therapy: Therapy
    drug: Drug
    prescriber: Prescriber
    written_date: date
    external_reference_id: str | None = Field(default=None, max_length=100)

    @field_validator("written_date", mode="before")
    @classmethod
    def parse_written_date(cls, value: object) -> object:
        if isinstance(value, str):
            return date.fromisoformat(value)
        return value


class PrescriptionRecord(PrescriptionInput):
    prescription_id: UUID
    version: int = 1
    status: PrescriptionStatus = PrescriptionStatus.RECEIVED
    received_at: datetime
    received_via: ReceivedVia
    provider_api_key_id: str
    idempotency_key: str
    correlation_id: UUID


class PrescriptionResponse(BaseModel):
    prescription_id: UUID
    status: PrescriptionStatus
    received_at: datetime
    received_via: ReceivedVia
    correlation_id: UUID
    idempotency_key: str
    idempotent_replay: bool = False


class PrescriptionSummary(BaseModel):
    prescription_id: UUID
    status: PrescriptionStatus
    received_at: datetime
    received_via: ReceivedVia
    external_reference_id: str | None
    patient_last_name: str
    drug_name: str
