from __future__ import annotations

from pathlib import Path
from uuid import UUID

from libs.json_repository.repository import JsonRepository
from libs.schemas.validation import ValidationResult


class ValidationRepository:
    def __init__(self, validation_dir: Path) -> None:
        self._repo = JsonRepository(validation_dir, ValidationResult)

    def save(self, result: ValidationResult) -> ValidationResult:
        return self._repo.save(result, str(result.prescription_id))

    def get(self, prescription_id: UUID) -> ValidationResult | None:
        return self._repo.get(str(prescription_id))
