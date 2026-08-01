import json
from pathlib import Path

import pytest

from libs.schemas.prescription import PrescriptionInput, ReceivedVia

from app.services.normalization import (
    compute_idempotency_key,
    normalize_prescription,
    validate_filename,
)

HUMIRA_RX = json.loads(
    Path(__file__).resolve().parents[3].joinpath("test_fixtures/humira_rx.json").read_text(encoding="utf-8")
)


def test_normalize_assigns_ids():
    payload = PrescriptionInput.model_validate(HUMIRA_RX)
    record = normalize_prescription(
        payload,
        provider_api_key_id="key-hash",
        received_via=ReceivedVia.API,
    )
    assert record.prescription_id is not None
    assert record.correlation_id is not None
    assert record.received_at is not None
    assert record.status.value == "RECEIVED"


def test_idempotency_same_external_ref():
    key = compute_idempotency_key("provider-1", "RX-2026-001")
    assert key is not None
    assert compute_idempotency_key("provider-1", "RX-2026-001") == key
    assert compute_idempotency_key("provider-2", "RX-2026-001") != key


def test_filename_validation_rejects_traversal():
    with pytest.raises(ValueError, match="path traversal"):
        validate_filename("../evil.json")
    with pytest.raises(ValueError, match="must match"):
        validate_filename("bad.txt")


def test_filename_validation_accepts_safe_names():
    validate_filename("rx-001.json")
