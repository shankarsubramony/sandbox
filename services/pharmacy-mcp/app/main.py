"""Pharmacy MCP Server — Phase 9 (port 8011).

Read-only MCP tools and UI chatbot over the prescription pipeline REST APIs.

Run modes:
  python app/main.py              # HTTP on :8011 (/mcp + /v1/chat)
  python app/main.py --stdio      # stdio transport (for Cursor)
"""

from __future__ import annotations

import json
import sys

from mcp.server.mcpserver import MCPServer

from app.pipeline_client import PipelineClient

_client = PipelineClient()

mcp = MCPServer(
    "pharmacy-mcp",
    instructions=(
        "Read-only copilot for the specialty pharmacy pipeline. "
        "Use list_prescriptions to find Rx IDs, trace_prescription for full stage status, "
        "and get_review_queue for pending pharmacist work."
    ),
)


@mcp.tool(description="List recent prescriptions from intake")
def list_prescriptions(limit: int = 20) -> str:
    return json.dumps(_client.list_prescriptions(limit), indent=2, default=str)


@mcp.tool(description="Get prescription record by id")
def get_prescription(prescription_id: str) -> str:
    return json.dumps(_client.get_prescription(prescription_id), indent=2, default=str)


@mcp.tool(description="Get pipeline workflow status")
def get_pipeline_status(prescription_id: str) -> str:
    return json.dumps(_client.get_pipeline_status(prescription_id), indent=2, default=str)


@mcp.tool(description="Get validation result for a prescription")
def get_validation_result(prescription_id: str) -> str:
    data = _client._get(
        f"{_client._url('validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result"
    )
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get eligibility result for a prescription")
def get_eligibility_result(prescription_id: str) -> str:
    data = _client._get(
        f"{_client._url('eligibility', 'http://localhost:8005')}/v1/eligibility/{prescription_id}/result"
    )
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get prior authorization case for a prescription")
def get_prior_auth_status(prescription_id: str) -> str:
    data = _client._get(
        f"{_client._url('prior_auth', 'http://localhost:8006')}/v1/prior-auth/{prescription_id}"
    )
    return json.dumps(data, indent=2, default=str)


@mcp.tool(description="Get shipping record for a prescription")
def get_shipping_status(prescription_id: str) -> str:
    return json.dumps(_client.get_shipping_status(prescription_id), indent=2, default=str)


@mcp.tool(description="Get signed audit trail for a prescription")
def get_audit_trail(prescription_id: str) -> str:
    return json.dumps(_client.get_audit_trail(prescription_id), indent=2, default=str)


@mcp.tool(description="Get pharmacist review queue summary")
def get_review_queue() -> str:
    return json.dumps(_client.get_review_queue(), indent=2, default=str)


@mcp.tool(description="Summarize prescription for pharmacist (read-only text)")
def summarize_prescription(prescription_id: str) -> str:
    return _client.summarize_prescription(prescription_id)


@mcp.tool(description="Full pipeline trace across all stages (read-only)")
def trace_prescription(prescription_id: str) -> str:
    return _client.trace_prescription_json(prescription_id)


def create_app():
    """FastAPI app: MCP at /mcp and chatbot REST at /v1/chat."""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware

    from app.routes import router

    api = FastAPI(title="Pharmacy MCP + Chat", version="1.0.0")
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    api.include_router(router)
    api.mount("/mcp", mcp.streamable_http_app())
    return api


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        mcp.run(transport="stdio")
    else:
        import uvicorn

        uvicorn.run(create_app(), host="0.0.0.0", port=8011)
