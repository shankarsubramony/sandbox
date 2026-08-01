from __future__ import annotations

from pathlib import Path
from uuid import UUID

from libs.json_repository.repository import JsonRepository
from libs.schemas.prescription import PrescriptionRecord


class PrescriptionRepository:
    def __init__(self, prescriptions_dir: Path) -> None:
        self._repo = JsonRepository(prescriptions_dir, PrescriptionRecord)

    def save(self, record: PrescriptionRecord) -> PrescriptionRecord:
        return self._repo.save(record, str(record.prescription_id))

    def get(self, prescription_id: UUID) -> PrescriptionRecord | None:
        return self._repo.get(str(prescription_id))

    def find_by_idempotency_key(self, idempotency_key: str) -> PrescriptionRecord | None:
        if not idempotency_key:
            return None
        matches = self._repo.find_by_field("idempotency_key", idempotency_key)
        return matches[0] if matches else None

    def list_all(self) -> list[PrescriptionRecord]:
        return self._repo.find_all()
