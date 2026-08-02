#!/usr/bin/env bash
# Start the full prescription pipeline locally without Docker.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PID_DIR="$ROOT/.local-stack"
LOG_DIR="$PID_DIR/logs"
UVICORN="$ROOT/.venv/bin/uvicorn"

if [[ ! -x "$UVICORN" ]]; then
  echo "Virtualenv missing. Run: make install && pip install -e \".[dev]\""
  exit 1
fi

mkdir -p "$PID_DIR" "$LOG_DIR"
mkdir -p "$ROOT/data/intake/incoming" "$ROOT/data/intake/quarantine" "$ROOT/data/intake/processed" "$ROOT/data/intake/failed" \
  "$ROOT/data/prescriptions" "$ROOT/data/validation" "$ROOT/data/patients" "$ROOT/data/audit" "$ROOT/data/rules" \
  "$ROOT/data/eligibility" "$ROOT/data/prior_auth" "$ROOT/data/review" "$ROOT/data/shipping" \
  "$ROOT/data/workflow" "$ROOT/data/outbox/shipping"

start_service() {
  local name="$1"
  shift
  if [[ -f "$PID_DIR/$name.pid" ]]; then
    local old_pid
    old_pid="$(cat "$PID_DIR/$name.pid")"
    if kill -0 "$old_pid" 2>/dev/null; then
      echo "  $name already running (pid $old_pid)"
      return 0
    fi
  fi
  (cd "$ROOT" && "$@") >"$LOG_DIR/$name.log" 2>&1 &
  echo $! >"$PID_DIR/$name.pid"
  echo "  started $name (pid $(cat "$PID_DIR/$name.pid"), log: .local-stack/logs/$name.log)"
}

echo "Starting local stack (no Docker)..."

start_service mock-pbm \
  env PYTHONPATH="$ROOT:$ROOT/libs" \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8101 --app-dir "$ROOT/mocks/pbm"

start_service mock-crm \
  env PYTHONPATH="$ROOT:$ROOT/libs" \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8104 --app-dir "$ROOT/mocks/crm"

start_service audit \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/audit" DATA_DIR="$ROOT/data" \
  SERVICE_API_KEYS=dev-service-key AUDIT_SIGNING_KEY=dev-audit-signing-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8010 --app-dir "$ROOT/services/audit"

start_service rules \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/rules" DATA_DIR="$ROOT/data" \
  CONFIG_RULES_DIR="$ROOT/config/rules" PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8002 --app-dir "$ROOT/services/rules"

start_service patient \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/patient" DATA_DIR="$ROOT/data" \
  PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8004 --app-dir "$ROOT/services/patient"

start_service validation \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/validation" DATA_DIR="$ROOT/data" \
  RULES_DIR="$ROOT/config/rules" PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8003 --app-dir "$ROOT/services/validation"

start_service eligibility \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/eligibility" DATA_DIR="$ROOT/data" \
  PBM_BASE_URL=http://127.0.0.1:8101 PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8005 --app-dir "$ROOT/services/eligibility"

start_service prior-auth \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/prior_auth" DATA_DIR="$ROOT/data" \
  RULES_DIR="$ROOT/config/rules" PA_AUTO_APPROVE_SECONDS=30 PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8006 --app-dir "$ROOT/services/prior_auth"

start_service review \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/review" DATA_DIR="$ROOT/data" \
  JWT_SECRET=dev-jwt-secret COORDINATOR_URL=http://127.0.0.1:8009 PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8007 --app-dir "$ROOT/services/review"

start_service shipping \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/shipping" DATA_DIR="$ROOT/data" \
  CRM_BASE_URL=http://127.0.0.1:8104 PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8008 --app-dir "$ROOT/services/shipping"

start_service coordinator \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/coordinator" DATA_DIR="$ROOT/data" \
  SERVICES_CONFIG="$ROOT/config/services.json" SERVICE_API_KEYS=dev-service-key PROVIDER_API_KEYS=dev-provider-key \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8009 --app-dir "$ROOT/services/coordinator"

start_service intake \
  env PYTHONPATH="$ROOT:$ROOT/libs:services/intake" DATA_DIR="$ROOT/data" \
  PROVIDER_API_KEYS=dev-provider-key COORDINATOR_URL=http://127.0.0.1:8009 \
  "$UVICORN" app.main:app --host 127.0.0.1 --port 8001 --app-dir "$ROOT/services/intake"

start_service pharmacy-mcp \
  env PYTHONPATH="$ROOT:$ROOT/libs:$ROOT/services/pharmacy-mcp" \
  SERVICES_CONFIG="$ROOT/config/services.json" PROVIDER_API_KEYS=dev-provider-key SERVICE_API_KEYS=dev-service-key \
  "$ROOT/.venv/bin/python" "$ROOT/services/pharmacy-mcp/app/main.py"

if command -v npm >/dev/null 2>&1; then
  if [[ -f "$PID_DIR/ui.pid" ]] && kill -0 "$(cat "$PID_DIR/ui.pid")" 2>/dev/null; then
    echo "  ui already running (pid $(cat "$PID_DIR/ui.pid"))"
  else
    (cd "$ROOT/ui/pharmacist" && npm install --silent && npm run dev -- --host 127.0.0.1) >"$LOG_DIR/ui.log" 2>&1 &
    echo $! >"$PID_DIR/ui.pid"
    echo "  started ui (pid $(cat "$PID_DIR/ui.pid"), log: .local-stack/logs/ui.log)"
  fi
else
  echo "  skipped ui (npm not found — install Node.js for the pharmacist UI)"
fi

sleep 1
echo ""
echo "Local stack running. Stop with: make down-local"
echo "  Intake:       http://127.0.0.1:8001"
echo "  Coordinator:  http://127.0.0.1:8009"
echo "  Review API:   http://127.0.0.1:8007"
echo "  Pharmacist UI: http://127.0.0.1:3000  (login: pharmacist / pharmacist)"
echo "  Pharmacy MCP:  http://127.0.0.1:8011/mcp  (see docs/MCP_SETUP.md for Cursor)"
echo ""
echo "Submit Humira Rx:"
echo "  curl -X POST http://127.0.0.1:8001/v1/prescriptions \\"
echo "    -H 'Content-Type: application/json' -H 'X-API-Key: dev-provider-key' \\"
echo "    -d @test_fixtures/humira_rx.json"
