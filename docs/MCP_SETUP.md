# Pharmacy MCP — Setup Guide

The **Pharmacy MCP Server** (Phase 9) is a read-only copilot layer over the REST pipeline. Agents can query prescriptions, pipeline status, validation, eligibility, review queue, and audit trails — but **cannot** approve, reject, or modify data.

## Prerequisites

Backend services must be running (MCP calls them over HTTP):

```bash
make up-local    # or make up with Docker
```

## Connect in Cursor

This repo includes `.cursor/mcp.json` preconfigured for stdio transport.

## UI chatbot

Open http://127.0.0.1:3000/chat after login for a natural-language copilot in the browser (same read-only data as MCP).

1. Ensure `make install` has been run (`.venv` exists)
2. Start the backend: `make up-local`
3. In Cursor: **Settings → MCP** — the `pharmacy` server should appear
4. If not loaded, restart Cursor or run **MCP: Reload Servers** from the command palette
5. Enable the `pharmacy` server in chat (tool picker)

Cursor launches `./scripts/run-pharmacy-mcp-stdio.sh` automatically — you do not need to start MCP separately for Cursor.

## HTTP mode (optional)

For HTTP clients or debugging:

```bash
make run-mcp
# Streamable MCP endpoint: http://127.0.0.1:8011/mcp
```

## Available tools

| Tool | Description |
|------|-------------|
| `list_prescriptions` | List recent Rx from intake |
| `get_prescription` | Full prescription JSON |
| `get_pipeline_status` | Coordinator checkpoint + context |
| `get_validation_result` | Validation outcome and warnings |
| `get_eligibility_result` | PBM coverage result |
| `get_prior_auth_status` | PA case status |
| `get_shipping_status` | Shipping handoff |
| `get_audit_trail` | Signed audit events |
| `get_review_queue` | Pending pharmacist review items |
| `summarize_prescription` | Plain-English summary |
| `trace_prescription` | All stages in one JSON snapshot |

## Example prompts in Cursor chat

With the `pharmacy` MCP enabled, try:

- *"List recent prescriptions"*
- *"Trace prescription 5368c672-1e34-4a7f-a64b-4174168923c9 through the pipeline"*
- *"What's in the pharmacist review queue?"*
- *"Summarize the Humira prescription for Jane Smith"*
- *"Why is this Rx waiting? Check validation warnings and pipeline status"*

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Tools return connection errors | Run `make up-local` — intake/coordinator/review must be up |
| MCP server not in Cursor | Check `.cursor/mcp.json` exists; reload MCP servers |
| `get_review_queue` empty | Pipeline must reach WAITING; start with coordinator `/start` |
| Prescription not found | Submit a new Rx or use `list_prescriptions` for valid IDs |

## Architecture note

MCP is a **facade only** — all business rules run in the deterministic pipeline services. The MCP layer adds no write paths; pharmacist approval remains authoritative via the Review API / UI.
