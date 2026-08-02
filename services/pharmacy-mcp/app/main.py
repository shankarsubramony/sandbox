"""Pharmacy MCP Server — Phase 9 (port 8011).

Read-only MCP tools for chatbot and pharmacist copilot agents. Wraps REST
APIs to intake, validation, coordinator, and review services via HTTP.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer

SERVICES_CONFIG = Path(__file__).resolve().parents[3] / "config" / "services.json"
API_KEY = "dev-provider-key"


def _load_services() -> dict[str, str]:
    if SERVICES_CONFIG.exists():
        return json.loads(SERVICES_CONFIG.read_text(encoding="utf-8"))
    return {}


def _headers() -> dict[str, str]:
    return {"X-API-Key": API_KEY}


def _get(url: str) -> dict | list | str:
    """Call a REST endpoint and return JSON or text."""
    try:
        resp = httpx.get(url, headers=_headers(), timeout=15.0)
        if resp.status_code == 404:
            return {"error": "not_found"}
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        return {"error": str(exc)}


mcp = MCPServer("pharmacy-mcp", instructions="Read-only tools for specialty pharmacy pipeline.")


@mcp.tool(description="Get prescription record by id")
def get_prescription(prescription_id: str) -> str:
    """Return prescription JSON for the given prescription id."""
    services = _load_services()
    url = f"{services.get('intake', 'http://localhost:8001')}/v1/prescriptions/{prescription_id}"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get pipeline workflow status")
def get_pipeline_status(prescription_id: str) -> str:
    """Return coordinator pipeline status for a prescription."""
    services = _load_services()
    url = f"{services.get('coordinator', 'http://localhost:8009')}/v1/pipeline/{prescription_id}/status"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get validation result for a prescription")
def get_validation_result(prescription_id: str) -> str:
    """Return validation outcome and rule hits."""
    services = _load_services()
    url = f"{services.get('validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get pharmacist review queue summary")
def get_review_queue() -> str:
    """Return pending review queue items."""
    services = _load_services()
    url = f"{services.get('review', 'http://localhost:8007')}/v1/review/queue"
    try:
        resp = httpx.get(url, headers={"Authorization": "Bearer dev"}, timeout=15.0)
        if resp.status_code == 401:
            login = httpx.post(
                f"{services.get('review', 'http://localhost:8007')}/v1/review/login",
                json={"username": "pharmacist", "password": "pharmacist"},
                timeout=15.0,
            )
            token = login.json().get("access_token", "")
            resp = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=15.0)
        return json.dumps(resp.json(), indent=2, default=str)
    except httpx.HTTPError as exc:
        return json.dumps({"error": str(exc)})


@mcp.tool(description="Summarize prescription for pharmacist (read-only text)")
def summarize_prescription(prescription_id: str) -> str:
    """Build a plain-English summary of prescription, validation, and pipeline state."""
    services = _load_services()
    rx = _get(f"{services.get('intake', 'http://localhost:8001')}/v1/prescriptions/{prescription_id}")
    val = _get(f"{services.get('validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result")
    status = _get(f"{services.get('coordinator', 'http://localhost:8009')}/v1/pipeline/{prescription_id}/status")

    if isinstance(rx, dict) and rx.get("error"):
        return f"Prescription {prescription_id} not found."

    patient = rx.get("patient", {}) if isinstance(rx, dict) else {}
    drug = rx.get("drug", {}) if isinstance(rx, dict) else {}
    lines = [
        f"Prescription {prescription_id}",
        f"Patient: {patient.get('first_name', '?')} {patient.get('last_name', '?')}",
        f"Drug: {drug.get('name', '?')} ({drug.get('strength', '')})",
    ]
    if isinstance(val, dict) and not val.get("error"):
        lines.append(f"Validation: {val.get('outcome', 'unknown')}")
        if val.get("violations"):
            lines.append(f"Violations: {len(val['violations'])}")
    if isinstance(status, dict) and not status.get("error"):
        lines.append(f"Pipeline: {status.get('status', '?')} at step {status.get('current_step', '?')}")
    return "\n".join(lines)


def create_app():
    """Create Starlette app for streamable HTTP MCP transport."""
    return mcp.streamable_http_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(), host="0.0.0.0", port=8011)
