"""Prior auth case persistence."""

from pathlib import Path

from libs.json_repository import JsonRepository
from libs.schemas.prior_auth import PaCase


class PriorAuthRepository:
    """Stores PA cases as JSON files keyed by prescription id."""

    def __init__(self, directory: Path) -> None:
        self._repo = JsonRepository(directory, PaCase)

    def get(self, prescription_id: str) -> PaCase | None:
        return self._repo.get(prescription_id)

    def save(self, case: PaCase) -> PaCase:
        return self._repo.save(case, str(case.prescription_id))
