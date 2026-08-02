"""Shipping and CRM handoff schemas — Phase 6.

After pharmacist approval, this service creates a shipping label and sends
order details to the CRM system using a write-ahead outbox for reliability.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ShippingStatus(str, Enum):
    """State of the shipping handoff command."""

    PENDING = "PENDING"
    SENT = "SENT"
    CONFIRMED = "CONFIRMED"
    UNKNOWN = "UNKNOWN"


class ShippingLabel(BaseModel):
    """Generated shipping label details."""

    tracking_number: str
    carrier: str = "UPS"


class ShippingHandoffRequest(BaseModel):
    """Input to start shipping and CRM submission."""

    prescription_id: UUID
    patient_id: UUID | None = None
    idempotency_key: str | None = None
    shipping_address: dict[str, Any] | None = None


class ShippingRecord(BaseModel):
    """Stored command at data/shipping/{prescription_id}.json."""

    command_id: UUID
    prescription_id: UUID
    idempotency_key: str
    status: ShippingStatus
    external_correlation_id: UUID | None = None
    label: ShippingLabel | None = None
    crm_response: dict[str, Any] = Field(default_factory=dict)
    attempts: int = 0
    last_attempt_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
