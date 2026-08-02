"""Audit trail persistence — one JSON file per prescription."""

from __future__ import annotations

import json
from pathlib import Path

from filelock import FileLock

from libs.schemas.audit import AuditEntry


class AuditRepository:
    """Stores audit entries as JSON arrays keyed by prescription id."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, prescription_id: str) -> Path:
        safe = prescription_id.replace("/", "_")
        return self.directory / f"{safe}.json"

    def _lock_path(self, prescription_id: str) -> Path:
        return self.directory / f"{prescription_id}.lock"

    def load_trail(self, prescription_id: str) -> list[AuditEntry]:
        """Return all audit entries for a prescription in sequence order."""
        path = self._path(prescription_id)
        if not path.exists():
            return []
        with FileLock(str(self._lock_path(prescription_id)), timeout=30):
            raw = json.loads(path.read_text(encoding="utf-8"))
        return [AuditEntry.model_validate(item) for item in raw]

    def save_trail(self, prescription_id: str, entries: list[AuditEntry]) -> None:
        """Overwrite the full trail (used after appending one entry)."""
        path = self._path(prescription_id)
        lock = FileLock(str(self._lock_path(prescription_id)), timeout=30)
        with lock:
            payload = [entry.model_dump(mode="json") for entry in entries]
            path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
