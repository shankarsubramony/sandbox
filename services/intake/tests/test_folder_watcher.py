import json
from pathlib import Path

import pytest

from app.repositories.prescription_repo import PrescriptionRepository
from app.services.folder_watcher import FolderWatcherService


def test_folder_drop_ingested(tmp_data_dir: Path):
    repo = PrescriptionRepository(tmp_data_dir / "prescriptions")
    watcher = FolderWatcherService(tmp_data_dir / "intake", repo, poll_interval=0.1)

    incoming = tmp_data_dir / "intake" / "incoming" / "rx-folder-001.json"
    incoming.write_text(
        json.dumps(
            {
                "patient": {
                    "first_name": "Jane",
                    "last_name": "Smith",
                    "date_of_birth": "1975-03-15",
                    "sex": "F",
                },
                "therapy": {"name": "RA", "indication": "Moderate RA"},
                "drug": {
                    "name": "Humira",
                    "ndc": "0074-3799-02",
                    "strength": "40mg",
                    "dosage_form": "Syringe",
                    "quantity": 2,
                    "days_supply": 30,
                    "directions": "Inject every other week",
                    "is_titration": False,
                },
                "prescriber": {
                    "npi": "1234567893",
                    "dea": "AB1234567",
                    "first_name": "Robert",
                    "last_name": "Johnson",
                    "phone": "5551234567",
                    "address": {
                        "line1": "100 Medical Center Dr",
                        "city": "Memphis",
                        "state": "TN",
                        "zip": "38103",
                    },
                },
                "written_date": "2026-07-15",
                "external_reference_id": "RX-FOLDER-001",
            }
        ),
        encoding="utf-8",
    )

    watcher._process_file(incoming)

    processed = tmp_data_dir / "intake" / "processed" / "rx-folder-001.json"
    assert processed.exists()
    records = repo.list_all()
    assert len(records) == 1
    assert records[0].received_via.value == "folder"


def test_folder_invalid_json_failed(tmp_data_dir: Path):
    repo = PrescriptionRepository(tmp_data_dir / "prescriptions")
    watcher = FolderWatcherService(tmp_data_dir / "intake", repo)

    incoming = tmp_data_dir / "intake" / "incoming" / "bad-rx.json"
    incoming.write_text("{not valid json", encoding="utf-8")

    watcher._process_file(incoming)

    failed = tmp_data_dir / "intake" / "failed" / "bad-rx.json"
    error_file = tmp_data_dir / "intake" / "failed" / "bad-rx.json.error.json"
    assert failed.exists()
    assert error_file.exists()
    assert repo.list_all() == []


def test_folder_invalid_filename_moved_to_failed(tmp_data_dir: Path):
    repo = PrescriptionRepository(tmp_data_dir / "prescriptions")
    watcher = FolderWatcherService(tmp_data_dir / "intake", repo)

    incoming = tmp_data_dir / "intake" / "incoming" / "bad rx.json"
    incoming.write_text("{}", encoding="utf-8")

    watcher._process_file(incoming)

    failed = tmp_data_dir / "intake" / "failed" / "bad rx.json"
    assert failed.exists()
    assert not incoming.exists()


def test_folder_watcher_retries_after_transient_failure(tmp_data_dir: Path, monkeypatch):
    repo = PrescriptionRepository(tmp_data_dir / "prescriptions")
    watcher = FolderWatcherService(tmp_data_dir / "intake", repo, poll_interval=0.01)

    incoming = tmp_data_dir / "intake" / "incoming" / "retry-rx.json"
    incoming.write_text(json.dumps({"invalid": "payload"}), encoding="utf-8")

    calls = {"count": 0}
    original = watcher._process_file

    def flaky_process(path: Path) -> None:
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("transient watcher error")
        original(path)

    monkeypatch.setattr(watcher, "_process_file", flaky_process)

    watcher.start()
    try:
        for _ in range(200):
            if calls["count"] >= 2:
                break
            import time

            time.sleep(0.01)
    finally:
        watcher.stop()

    assert calls["count"] >= 2
