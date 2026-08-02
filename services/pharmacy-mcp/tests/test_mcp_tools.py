"""Pharmacy MCP Server tests."""

import json

import pytest


@pytest.fixture
def mcp_module(monkeypatch):
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "app" / "main.py"
    spec = importlib.util.spec_from_file_location("pharmacy_mcp_main", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_summarize_not_found(mcp_module, monkeypatch):
    monkeypatch.setattr(mcp_module, "_get", lambda url: {"error": "not_found"})
    result = mcp_module.summarize_prescription("00000000-0000-0000-0000-000000000001")
    assert "not found" in result.lower()


def test_tools_registered(mcp_module):
    expected = {
        "list_prescriptions",
        "get_prescription",
        "get_pipeline_status",
        "get_validation_result",
        "get_eligibility_result",
        "get_prior_auth_status",
        "get_shipping_status",
        "get_audit_trail",
        "get_review_queue",
        "summarize_prescription",
        "trace_prescription",
    }
    for name in expected:
        assert hasattr(mcp_module, name), f"missing tool function {name}"
    assert mcp_module.mcp is not None


def test_trace_prescription(mcp_module, monkeypatch):
    def fake_get(url, *, api="provider"):
        if "prescriptions/" in url:
            return {"patient": {"first_name": "Jane", "last_name": "Smith"}, "drug": {"name": "Humira"}}
        return {"error": "not_found"}

    monkeypatch.setattr(mcp_module, "_get", fake_get)
    result = json.loads(mcp_module.trace_prescription("00000000-0000-0000-0000-000000000001"))
    assert result["intake"]["drug"]["name"] == "Humira"
