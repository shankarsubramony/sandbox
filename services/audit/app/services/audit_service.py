"""Audit trail business logic — HMAC hash chain."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from uuid import UUID

from libs.schemas.audit import AuditEntry, AuditLogRequest, AuditVerifyResult

from app.repositories.audit_repo import AuditRepository

GENESIS_HASH = "0" * 64


class AuditService:
    """Appends signed audit entries and verifies hash chain integrity."""

    def __init__(self, repository: AuditRepository, signing_key: str) -> None:
        self.repository = repository
        self.signing_key = signing_key

    def append(self, request: AuditLogRequest) -> AuditEntry:
        """Add a new HMAC-signed entry to the prescription's audit trail."""
        pid = str(request.prescription_id)
        trail = self.repository.load_trail(pid)
        previous_hash = trail[-1].entry_hash if trail else GENESIS_HASH
        sequence = len(trail) + 1
        timestamp = datetime.now(timezone.utc)

        body = {
            "sequence": sequence,
            "timestamp": timestamp.isoformat(),
            "prescription_id": str(request.prescription_id),
            "correlation_id": str(request.correlation_id) if request.correlation_id else None,
            "event": request.event,
            "actor": request.actor,
            "details": request.details,
            "previous_status": request.previous_status,
            "new_status": request.new_status,
            "previous_hash": previous_hash,
        }
        entry_hash = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        signature = hmac.new(
            self.signing_key.encode(),
            entry_hash.encode(),
            hashlib.sha256,
        ).hexdigest()

        entry = AuditEntry(
            sequence=sequence,
            timestamp=timestamp,
            prescription_id=request.prescription_id,
            correlation_id=request.correlation_id,
            event=request.event,
            actor=request.actor,
            details=request.details,
            previous_status=request.previous_status,
            new_status=request.new_status,
            previous_hash=previous_hash,
            entry_hash=entry_hash,
            hmac=signature,
        )
        trail.append(entry)
        self.repository.save_trail(pid, trail)
        return entry

    def get_trail(self, prescription_id: UUID) -> list[AuditEntry]:
        """Return the full audit trail for a prescription."""
        return self.repository.load_trail(str(prescription_id))

    def verify(self, prescription_id: UUID) -> AuditVerifyResult:
        """Check hash chain links and HMAC signatures for tampering."""
        trail = self.get_trail(prescription_id)
        errors: list[str] = []
        expected_prev = GENESIS_HASH
        for entry in trail:
            if entry.previous_hash != expected_prev:
                errors.append(f"Sequence {entry.sequence}: previous_hash mismatch")
            body = {
                "sequence": entry.sequence,
                "timestamp": entry.timestamp.isoformat(),
                "prescription_id": str(entry.prescription_id),
                "correlation_id": str(entry.correlation_id) if entry.correlation_id else None,
                "event": entry.event,
                "actor": entry.actor,
                "details": entry.details,
                "previous_status": entry.previous_status,
                "new_status": entry.new_status,
                "previous_hash": entry.previous_hash,
            }
            computed = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            if computed != entry.entry_hash:
                errors.append(f"Sequence {entry.sequence}: entry_hash mismatch")
            expected_sig = hmac.new(
                self.signing_key.encode(),
                entry.entry_hash.encode(),
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(expected_sig, entry.hmac):
                errors.append(f"Sequence {entry.sequence}: HMAC invalid")
            expected_prev = entry.entry_hash
        return AuditVerifyResult(
            prescription_id=prescription_id,
            valid=len(errors) == 0,
            entry_count=len(trail),
            errors=errors,
        )
