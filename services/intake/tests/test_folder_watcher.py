import json
from pathlib import Path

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
