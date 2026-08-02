#!/usr/bin/env bash
# Launch pharmacy MCP server on stdio for Cursor / Claude Desktop.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

export PYTHONPATH="$ROOT:$ROOT/libs:$ROOT/services/pharmacy-mcp"
export SERVICES_CONFIG="${SERVICES_CONFIG:-$ROOT/config/services.json}"
export PROVIDER_API_KEYS="${PROVIDER_API_KEYS:-dev-provider-key}"
export SERVICE_API_KEYS="${SERVICE_API_KEYS:-dev-service-key}"

exec "$ROOT/.venv/bin/python" "$ROOT/services/pharmacy-mcp/app/main.py" --stdio
