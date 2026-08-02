"""Pharmacy MCP Server — Phase 9 (port 8011).

Read-only MCP tools for chatbot and pharmacist copilot agents. Wraps REST
APIs to intake, validation, coordinator, and review services via HTTP.

Run modes:
  python app/main.py              # HTTP on :8011 (streamable MCP at /mcp)
  python app/main.py --stdio      # stdio transport (for Cursor / Claude Desktop)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer

_DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "config" / "services.json"
SERVICES_CONFIG = Path(os.environ.get("SERVICES_CONFIG", str(_DEFAULT_CONFIG)))
API_KEY = os.environ.get("PROVIDER_API_KEYS", "dev-provider-key").split(",")[0].strip()
SERVICE_KEY = os.environ.get("SERVICE_API_KEYS", "dev-service-key").split(",")[0].strip()


def _load_services() -> dict[str, str]:
    if SERVICES_CONFIG.exists():
        return json.loads(SERVICES_CONFIG.read_text(encoding="utf-8"))
    return {}


def _headers(api: str = "provider") -> dict[str, str]:
    key = SERVICE_KEY if api == "service" else API_KEY
    return {"X-API-Key": key}


def _get(url: str, *, api: str = "provider") -> dict | list | str:
    """Call a REST endpoint and return JSON or an error object."""
    try:
        resp = httpx.get(url, headers=_headers(api), timeout=15.0)
        if resp.status_code == 404:
            return {"error": "not_found"}
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        return {"error": str(exc)}


def _service_url(services: dict[str, str], key: str, default: str) -> str:
    return services.get(key, default).rstrip("/")


mcp = MCPServer(
    "pharmacy-mcp",
    instructions=(
        "Read-only copilot for the specialty pharmacy pipeline. "
        "Use list_prescriptions to find Rx IDs, trace_prescription for full stage status, "
        "and get_review_queue for pending pharmacist work. "
        "This server cannot approve, reject, or modify prescriptions."
    ),
)


@mcp.tool(description="List recent prescriptions from intake")
def list_prescriptions(limit: int = 20) -> str:
    """Return prescription summaries (newest first)."""
    services = _load_services()
    url = f"{_service_url(services, 'intake', 'http://localhost:8001')}/v1/prescriptions?limit={limit}"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get prescription record by id")
def get_prescription(prescription_id: str) -> str:
    """Return full prescription JSON for the given prescription id."""
    services = _load_services()
    url = f"{_service_url(services, 'intake', 'http://localhost:8001')}/v1/prescriptions/{prescription_id}"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get pipeline workflow status")
def get_pipeline_status(prescription_id: str) -> str:
    """Return coordinator pipeline status including steps_completed and context."""
    services = _load_services()
    url = f"{_service_url(services, 'coordinator', 'http://localhost:8009')}/v1/pipeline/{prescription_id}/status"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get validation result for a prescription")
def get_validation_result(prescription_id: str) -> str:
    """Return validation outcome, violations, and warnings."""
    services = _load_services()
    url = f"{_service_url(services, 'validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get eligibility result for a prescription")
def get_eligibility_result(prescription_id: str) -> str:
    """Return PBM eligibility status and responses."""
    services = _load_services()
    url = f"{_service_url(services, 'eligibility', 'http://localhost:8005')}/v1/eligibility/{prescription_id}/result"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get prior authorization case for a prescription")
def get_prior_auth_status(prescription_id: str) -> str:
    """Return prior auth case status (NOT_REQUIRED, PENDING, APPROVED, etc.)."""
    services = _load_services()
    url = f"{_service_url(services, 'prior_auth', 'http://localhost:8006')}/v1/prior-auth/{prescription_id}"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get shipping record for a prescription")
def get_shipping_status(prescription_id: str) -> str:
    """Return shipping handoff status and tracking info if available."""
    services = _load_services()
    url = f"{_service_url(services, 'shipping', 'http://localhost:8008')}/v1/shipping/{prescription_id}"
    data = _get(url)
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get signed audit trail for a prescription")
def get_audit_trail(prescription_id: str) -> str:
    """Return chronological audit events for a prescription."""
    services = _load_services()
    url = f"{_service_url(services, 'audit', 'http://localhost:8010')}/v1/audit/{prescription_id}"
    data = _get(url, api="service")
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get pharmacist review queue summary")
def get_review_queue() -> str:
    """Return pending review queue items."""
    services = _load_services()
    base = _service_url(services, "review", "http://localhost:8007")
    url = f"{base}/v1/review/queue"
    try:
        resp = httpx.get(url, headers={"Authorization": "Bearer dev"}, timeout=15.0)
        if resp.status_code == 401:
            login = httpx.post(
                f"{base}/v1/review/login",
                json={"username": "pharmacist", "password": "pharmacist"},
                timeout=15.0,
            )
            token = login.json().get("access_token", "")
            resp = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=15.0)
        resp.raise_for_status()
        return json.dumps(resp.json(), indent=2, default=str)
    except httpx.HTTPError as exc:
        return json.dumps({"error": str(exc)})


@mcp.tool(description="Summarize prescription for pharmacist (read-only text)")
def summarize_prescription(prescription_id: str) -> str:
    """Build a plain-English summary of prescription, validation, and pipeline state."""
    services = _load_services()
    rx = _get(f"{_service_url(services, 'intake', 'http://localhost:8001')}/v1/prescriptions/{prescription_id}")
    val = _get(f"{_service_url(services, 'validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result")
    status = _get(f"{_service_url(services, 'coordinator', 'http://localhost:8009')}/v1/pipeline/{prescription_id}/status")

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
        warnings = val.get("warnings") or []
        if warnings:
            lines.append(f"Warnings: {', '.join(str(w.get('rule_id', w)) for w in warnings)}")
    if isinstance(status, dict) and not status.get("error"):
        lines.append(f"Pipeline: {status.get('status', '?')} at step {status.get('current_step', '?')}")
        completed = status.get("steps_completed") or []
        if completed:
            lines.append(f"Steps done: {' → '.join(completed)}")
    return "\n".join(lines)


@mcp.tool(description="Full pipeline trace across all stages (read-only)")
def trace_prescription(prescription_id: str) -> str:
    """Return a structured snapshot of every pipeline stage for one prescription."""
    services = _load_services()
    stages: dict[str, object] = {
        "prescription_id": prescription_id,
        "intake": _get(f"{_service_url(services, 'intake', 'http://localhost:8001')}/v1/prescriptions/{prescription_id}"),
        "validation": _get(f"{_service_url(services, 'validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result"),
        "eligibility": _get(f"{_service_url(services, 'eligibility', 'http://localhost:8005')}/v1/eligibility/{prescription_id}/result"),
        "prior_auth": _get(f"{_service_url(services, 'prior_auth', 'http://localhost:8006')}/v1/prior-auth/{prescription_id}"),
        "review": _get(f"{_service_url(services, 'review', 'http://localhost:8007')}/v1/review/{prescription_id}"),
        "pipeline": _get(f"{_service_url(services, 'coordinator', 'http://localhost:8009')}/v1/pipeline/{prescription_id}/status"),
        "shipping": _get(f"{_service_url(services, 'shipping', 'http://localhost:8008')}/v1/shipping/{prescription_id}"),
        "audit": _get(f"{_service_url(services, 'audit', 'http://localhost:8010')}/v1/audit/{prescription_id}", api="service"),
    }
    pipeline = stages.get("pipeline")
    if isinstance(pipeline, dict) and not pipeline.get("error"):
        patient_id = (pipeline.get("context") or {}).get("patient_id")
        if patient_id:
            stages["patient"] = _get(
                f"{_service_url(services, 'patient', 'http://localhost:8004')}/v1/patients/{patient_id}"
            )
    return json.dumps(stages, indent=2, default=str)


def create_app():
    """Create Starlette app for streamable HTTP MCP transport."""
    return mcp.streamable_http_app()


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        mcp.run(transport="stdio")
    else:
        import uvicorn

        uvicorn.run(create_app(), host="0.0.0.0", port=8011)
