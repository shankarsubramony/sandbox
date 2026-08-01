from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Generic, TypeVar

from filelock import FileLock
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class JsonRepository(Generic[T]):
    """Atomic JSON file repository with per-record file locking."""

    def __init__(self, directory: Path, model: type[T]) -> None:
        self.directory = directory
        self.model = model
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, record_id: str) -> Path:
        safe_id = record_id.replace("/", "_").replace("\\", "_")
        return self.directory / f"{safe_id}.json"

    def _lock_path(self, record_id: str) -> Path:
        return self.directory / f"{record_id}.lock"

    def get(self, record_id: str) -> T | None:
        path = self._path(record_id)
        if not path.exists():
            return None
        with FileLock(str(self._lock_path(record_id)), timeout=30):
            data = json.loads(path.read_text(encoding="utf-8"))
        return self.model.model_validate(data)

    def save(self, entity: T, record_id: str) -> T:
        path = self._path(record_id)
        lock = FileLock(str(self._lock_path(record_id)), timeout=30)
        with lock:
            payload = entity.model_dump(mode="json")
            fd, tmp_path = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, indent=2, default=str)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp_path, path)
            finally:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return entity

    def find_all(self) -> list[T]:
        records: list[T] = []
        for path in sorted(self.directory.glob("*.json")):
            if path.name.endswith(".tmp"):
                continue
            record_id = path.stem
            entity = self.get(record_id)
            if entity is not None:
                records.append(entity)
        return records

    def find_by_field(self, field: str, value: object) -> list[T]:
        matches: list[T] = []
        for record in self.find_all():
            data = record.model_dump()
            if data.get(field) == value:
                matches.append(record)
        return matches
