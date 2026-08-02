"""Pharmacy MCP Server tests."""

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
    assert mcp_module.mcp is not None
