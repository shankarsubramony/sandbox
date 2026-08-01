from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from libs.observability.logging import get_logger
from libs.observability.metrics import INTAKE_FILES_TOTAL
from libs.schemas.prescription import ReceivedVia

from app.repositories.prescription_repo import PrescriptionRepository
from app.services.normalization import (
    normalize_prescription,
    parse_prescription_json,
    validate_file_size,
    validate_filename,
)

logger = get_logger(__name__)

FOLDER_PROVIDER_KEY_ID = "folder-intake"


class FolderWatcherService:
    def __init__(
        self,
        intake_root: Path,
        repository: PrescriptionRepository,
        poll_interval: float = 1.0,
    ) -> None:
        self.incoming = intake_root / "incoming"
        self.quarantine = intake_root / "quarantine"
        self.processed = intake_root / "processed"
        self.failed = intake_root / "failed"
        self.repository = repository
        self.poll_interval = poll_interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

        for directory in (self.incoming, self.quarantine, self.processed, self.failed):
            directory.mkdir(parents=True, exist_ok=True)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="folder-watcher", daemon=True)
        self._thread.start()
        logger.info("folder_watcher.started", incoming=str(self.incoming))

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        seen: set[str] = set()
        while not self._stop.is_set():
            for path in sorted(self.incoming.glob("*.json")):
                key = f"{path.name}:{path.stat().st_mtime_ns}"
                if key in seen:
                    continue
                try:
                    self._process_file(path)
                    seen.add(key)
                except Exception as exc:
                    logger.error(
                        "prescription.folder.failed",
                        filename=path.name,
                        error=str(exc),
                    )
                    INTAKE_FILES_TOTAL.labels(channel="folder", result="error").inc()
            if len(seen) > 1000:
                seen.clear()
            time.sleep(self.poll_interval)

    def _move_to_failed(self, source: Path, filename: str, exc: Exception) -> None:
        error_path = self.failed / f"{filename}.error.json"
        error_path.write_text(
            json.dumps({"filename": filename, "error": str(exc)}, indent=2),
            encoding="utf-8",
        )
        failed_path = self.failed / filename
        os.replace(source, failed_path)
        logger.warning(
            "prescription.folder.failed",
            filename=filename,
            error=str(exc),
        )
        INTAKE_FILES_TOTAL.labels(channel="folder", result="failed").inc()

    def _process_file(self, path: Path) -> None:
        filename = path.name
        try:
            validate_filename(filename)
            if path.is_symlink():
                raise ValueError("Symlinks are not allowed")
            validate_file_size(path)
        except Exception as exc:
            self._move_to_failed(path, filename, exc)
            return

        quarantine_path = self.quarantine / filename
        os.replace(path, quarantine_path)
        logger.info("prescription.folder.quarantined", filename=filename)

        try:
            raw = quarantine_path.read_text(encoding="utf-8")
            payload = parse_prescription_json(raw)
            record = normalize_prescription(
                payload,
                provider_api_key_id=FOLDER_PROVIDER_KEY_ID,
                received_via=ReceivedVia.FOLDER,
            )

            if record.idempotency_key:
                existing = self.repository.find_by_idempotency_key(record.idempotency_key)
                if existing:
                    logger.info(
                        "prescription.idempotent_hit",
                        prescription_id=str(existing.prescription_id),
                        filename=filename,
                    )
                    processed_path = self.processed / filename
                    os.replace(quarantine_path, processed_path)
                    INTAKE_FILES_TOTAL.labels(channel="folder", result="idempotent").inc()
                    return

            self.repository.save(record)
            processed_path = self.processed / filename
            os.replace(quarantine_path, processed_path)
            logger.info(
                "prescription.received",
                prescription_id=str(record.prescription_id),
                correlation_id=str(record.correlation_id),
                received_via="folder",
                filename=filename,
            )
            INTAKE_FILES_TOTAL.labels(channel="folder", result="processed").inc()
        except Exception as exc:
            self._move_to_failed(quarantine_path, filename, exc)

    def process_file_sync(self, path: Path) -> None:
        """Process a single file synchronously (used in tests)."""
        incoming_copy = self.incoming / path.name
        incoming_copy.write_bytes(path.read_bytes())
        self._process_file(incoming_copy)
