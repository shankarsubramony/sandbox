"""Eligibility result persistence."""

from pathlib import Path

from libs.json_repository import JsonRepository
from libs.schemas.eligibility import EligibilityResult


class EligibilityRepository:
    """Stores eligibility results as JSON files."""

    def __init__(self, directory: Path) -> None:
        self._repo = JsonRepository(directory, EligibilityResult)

    def get(self, prescription_id: str) -> EligibilityResult | None:
        return self._repo.get(prescription_id)

    def save(self, result: EligibilityResult) -> EligibilityResult:
        return self._repo.save(result, str(result.prescription_id))
