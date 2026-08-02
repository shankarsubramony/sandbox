"""Audit trail schemas — Phase 4.

Each audit entry is an immutable record of something that happened to a
prescription (received, validated, approved, shipped, etc.). Entries are linked
in a hash chain and signed with HMAC so tampering can be detected later.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AuditEntry(BaseModel):
    """One signed event in the append-only audit log for a prescription."""

    sequence: int = Field(description="Order number within this prescription's trail (starts at 1)")
    timestamp: datetime
    prescription_id: UUID
    correlation_id: UUID | None = None
    event: str = Field(description="What happened, e.g. VALIDATION_COMPLETED")
    actor: str = Field(description="Who caused it: system, pharmacist:id, provider:id")
    details: dict[str, Any] = Field(default_factory=dict)
    previous_status: str | None = None
    new_status: str | None = None
    previous_hash: str = Field(description="SHA-256 hash of the previous entry (genesis uses all zeros)")
    entry_hash: str = Field(description="SHA-256 hash of this entry's canonical content")
    hmac: str = Field(description="HMAC-SHA256 signature of entry_hash using the audit signing key")


class AuditLogRequest(BaseModel):
    """Request body for appending a new audit entry."""

    prescription_id: UUID
    correlation_id: UUID | None = None
    event: str
    actor: str = "system"
    details: dict[str, Any] = Field(default_factory=dict)
    previous_status: str | None = None
    new_status: str | None = None


class AuditVerifyResult(BaseModel):
    """Result of verifying the hash chain and HMAC signatures."""

    prescription_id: UUID
    valid: bool
    entry_count: int
    errors: list[str] = Field(default_factory=list)
