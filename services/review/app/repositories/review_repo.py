"""Review task persistence."""

from pathlib import Path

from libs.json_repository import JsonRepository
from libs.schemas.review import ReviewTask


class ReviewRepository:
    """Stores review tasks as JSON files keyed by prescription id."""

    def __init__(self, directory: Path) -> None:
        self._repo = JsonRepository(directory, ReviewTask)

    def get(self, prescription_id: str) -> ReviewTask | None:
        return self._repo.get(prescription_id)

    def save(self, task: ReviewTask) -> ReviewTask:
        return self._repo.save(task, str(task.prescription_id))

    def list_all(self) -> list[ReviewTask]:
        return self._repo.find_all()
