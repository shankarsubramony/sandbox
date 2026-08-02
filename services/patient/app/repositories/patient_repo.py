"""Patient repository — reads and writes patient JSON files."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from libs.json_repository.repository import JsonRepository
from libs.schemas.patient import PatientRecord


class PatientRepository:
    """Stores one patient profile per file under data/patients/."""

    def __init__(self, patients_dir: Path) -> None:
        self._repo = JsonRepository(patients_dir, PatientRecord)

    def save(self, record: PatientRecord) -> PatientRecord:
        return self._repo.save(record, str(record.patient_id))

    def get(self, patient_id: UUID) -> PatientRecord | None:
        return self._repo.get(str(patient_id))

    def list_all(self) -> list[PatientRecord]:
        return self._repo.find_all()
