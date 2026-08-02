"""Write-ahead outbox — Phase 5/6.

Before calling an external system (CRM, PBM), we write an intent JSON file.
If the call fails, the outbox record shows what was attempted so we can retry
safely without duplicating work.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from filelock import FileLock
from pydantic import BaseModel, Field


class OutboxIntent(BaseModel):
    """One pending or completed external action."""

    intent_id: str = Field(default_factory=lambda: str(uuid4()))
    step: str
    idempotency_key: str
    payload: dict[str, Any] = Field(default_factory=dict)
    status: str = "PENDING"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


class OutboxWriter:
    """Writes and updates outbox intent files under a directory."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, record_id: str) -> Path:
        safe = record_id.replace("/", "_")
        return self.directory / f"{safe}.json"

    def _lock_path(self, record_id: str) -> Path:
        return self.directory / f"{record_id}.lock"

    def read(self, record_id: str) -> OutboxIntent | None:
        """Load an outbox intent by its record identifier."""
        path = self._path(record_id)
        if not path.exists():
            return None
        with FileLock(str(self._lock_path(record_id)), timeout=30):
            data = json.loads(path.read_text(encoding="utf-8"))
        return OutboxIntent.model_validate(data)

    def write(self, record_id: str, intent: OutboxIntent) -> OutboxIntent:
        """Save an outbox intent atomically with file locking."""
        path = self._path(record_id)
        lock = FileLock(str(self._lock_path(record_id)), timeout=30)
        with lock:
            payload = intent.model_dump(mode="json")
            fd, tmp = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, indent=2, default=str)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp, path)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        return intent

    def mark_completed(self, record_id: str, result: dict[str, Any] | None = None) -> OutboxIntent:
        """Mark an existing intent as successfully completed."""
        intent = self.read(record_id)
        if intent is None:
            raise KeyError(record_id)
        intent.status = "COMPLETED"
        intent.completed_at = datetime.now(timezone.utc)
        intent.result = result
        return self.write(record_id, intent)

    def mark_failed(self, record_id: str, error: str) -> OutboxIntent:
        """Mark an existing intent as failed with an error message."""
        intent = self.read(record_id)
        if intent is None:
            raise KeyError(record_id)
        intent.status = "FAILED"
        intent.error = error
        return self.write(record_id, intent)
