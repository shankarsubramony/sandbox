from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID

from filelock import FileLock

from libs.json_repository.repository import JsonRepository
from libs.schemas.prescription import PrescriptionRecord


class PrescriptionRepository:
    def __init__(self, prescriptions_dir: Path) -> None:
        self._repo = JsonRepository(prescriptions_dir, PrescriptionRecord)

    def save(self, record: PrescriptionRecord) -> PrescriptionRecord:
        return self._repo.save(record, str(record.prescription_id))

    def save_with_idempotency(
        self, record: PrescriptionRecord, idempotency_key: str | None
    ) -> tuple[PrescriptionRecord, bool]:
        """Persist record; return (record, created). Duplicate keys return the existing record."""
        if not idempotency_key:
            self.save(record)
            return record, True

        lock_id = hashlib.sha256(idempotency_key.encode()).hexdigest()[:32]
        lock_path = self._repo.directory / f".idempotency_{lock_id}.lock"
        with FileLock(str(lock_path), timeout=30):
            existing = self.find_by_idempotency_key(idempotency_key)
            if existing:
                return existing, False
            self.save(record)
            return record, True

    def get(self, prescription_id: UUID) -> PrescriptionRecord | None:
        return self._repo.get(str(prescription_id))

    def find_by_idempotency_key(self, idempotency_key: str) -> PrescriptionRecord | None:
        if not idempotency_key:
            return None
        matches = self._repo.find_by_field("idempotency_key", idempotency_key)
        return matches[0] if matches else None

    def list_all(self) -> list[PrescriptionRecord]:
        return self._repo.find_all()
