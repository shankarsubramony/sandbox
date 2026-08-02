"""Workflow checkpoint persistence."""

from pathlib import Path

from libs.json_repository import JsonRepository
from libs.schemas.workflow import WorkflowCheckpoint


class WorkflowRepository:
    """Stores workflow checkpoints keyed by prescription id."""

    def __init__(self, directory: Path) -> None:
        self._repo = JsonRepository(directory, WorkflowCheckpoint)

    def get(self, prescription_id: str) -> WorkflowCheckpoint | None:
        return self._repo.get(prescription_id)

    def save(self, checkpoint: WorkflowCheckpoint) -> WorkflowCheckpoint:
        return self._repo.save(checkpoint, str(checkpoint.prescription_id))

    def list_all(self) -> list[WorkflowCheckpoint]:
        return self._repo.find_all()
