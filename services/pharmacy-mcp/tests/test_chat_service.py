"""Tests for pharmacy chatbot intent routing."""

import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def chat_module(monkeypatch):
    path = Path(__file__).resolve().parents[1] / "app" / "chat_service.py"
    spec = importlib.util.spec_from_file_location("chat_service", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class FakeClient:
        def list_prescriptions(self, limit=50):
            return [
                {"external_reference_id": "RX-2026-001", "prescription_id": "aaa", "patient_last_name": "Smith", "drug_name": "Humira"},
                {"external_reference_id": "RX-2026-002", "prescription_id": "bbb", "patient_last_name": "Smith", "drug_name": "Humira"},
            ]

        def get_review_queue(self):
            return []

        def resolve_by_external_reference(self, ref):
            return "aaa" if ref == "RX-2026-001" else "bbb"

        def summarize_prescription(self, pid):
            return f"summary for {pid}"

        def get_pipeline_status(self, pid):
            return {"status": "COMPLETED", "current_step": "SHIPPED", "context": {}}

        def get_shipping_status(self, pid):
            return {"error": "not_found"}

        def get_audit_trail(self, pid):
            return [{"sequence": 1, "event": "PIPELINE_STARTED", "timestamp": "2026-01-01T00:00:00Z", "details": {}}]

        def get_prescription(self, pid):
            return {"external_reference_id": "RX-2026-001"}

        def trace_prescription_json(self, pid):
            return '{"pipeline":{"status":"WAITING","current_step":"PENDING_REVIEW"}}'

    service = module.ChatService(FakeClient())
    return module, service


def test_count_prescriptions(chat_module):
    _, service = chat_module
    reply = service.handle("How many prescriptions do we have?")
    assert "2" in reply


def test_review_queue_empty(chat_module):
    _, service = chat_module
    reply = service.handle("What's in the pharmacist review queue?")
    assert "empty" in reply.lower()


def test_status_by_external_ref(chat_module):
    _, service = chat_module
    reply = service.handle("What is the status of RX-2026-001?")
    assert "summary for aaa" in reply


def test_audit_trail(chat_module):
    _, service = chat_module
    reply = service.handle("Get audit trail of RX-2026-001")
    assert "PIPELINE_STARTED" in reply
