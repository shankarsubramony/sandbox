from __future__ import annotations

from pathlib import Path
from uuid import UUID

from libs.json_repository.repository import JsonRepository
from libs.schemas.prescription import PrescriptionRecord


class PrescriptionReader:
    def __init__(self, prescriptions_dir: Path) -> None:
        self._repo = JsonRepository(prescriptions_dir, PrescriptionRecord)

    def get(self, prescription_id: UUID) -> PrescriptionRecord | None:
        return self._repo.get(str(prescription_id))

    def list_all(self) -> list[PrescriptionRecord]:
        return self._repo.find_all()
