# Speciality Pharmacy Prescription Processing System

End-to-end speciality pharmacy platform: prescription intake → validation → patient resolution → PBM eligibility → prior authorization → pharmacist review → CRM/shipping handoff.

## Status

| Phase | Service | Port | Status |
|-------|---------|------|--------|
| 1 | Intake | 8001 | Complete |
| 2 | Validation | 8003 | Complete |
| 3 | Patient | 8004 | Complete |
| 4 | Audit + Rules | 8010, 8002 | Complete |
| 5 | Eligibility + Prior Auth | 8005, 8006 | Complete |
| 6 | Review + Shipping | 8007, 8008 | Complete |
| 7 | Pipeline Coordinator | 8009 | Complete |
| 8 | Pharmacist UI | 3000 | Complete |
| 9 | Pharmacy MCP (copilot) | 8011 | Complete |

Mocks: PBM (8101), CRM (8104). Observability: Prometheus + Grafana.

## Quick start

```bash
# Setup
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Full stack (Docker)
make up

# Run all tests (47 tests including full pipeline E2E)
make test
```

### Submit a prescription

```bash
curl -X POST http://localhost:8001/v1/prescriptions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-provider-key" \
  -d @test_fixtures/humira_rx.json
```

The intake service auto-starts the pipeline when `COORDINATOR_URL` is set (Docker default). Humira flows through validation → patient → eligibility → prior auth → pharmacist review (WAITING). Approve in the UI at http://localhost:3000 (login: `pharmacist` / `pharmacist`) or via the review API, then shipping completes to SHIPPED.

### Folder intake

```bash
mkdir -p data/intake/incoming
cp test_fixtures/humira_rx.json data/intake/incoming/rx-001.json
```

### Local service targets

```bash
make run-local          # Intake :8001
make run-validation     # Validation :8003
make run-patient        # Patient :8004
make run-coordinator    # Coordinator :8009
make run-review         # Review :8007
make run-ui             # Pharmacist UI :3000
```

See `Makefile` for all run targets.

## Dev credentials

| Purpose | Value |
|---------|-------|
| Provider API key | `dev-provider-key` |
| Service API key | `dev-service-key` |
| Pharmacist login | `pharmacist` / `pharmacist` |

## Documentation

| Document | Location |
|----------|----------|
| Architecture v1.3 (incl. MCP) | `docs/architecture/SPECIALTY_PHARMACY_ARCHITECTURE_v1.1.md` |
| Implementation plan v2.2 | `docs/implementation/IMPLEMENTATION_PLAN.md` |
| Phase completion reports | `docs/implementation/phases/PHASE_*_COMPLETION.md` |

## Tech Stack

Python 3.12+ · FastAPI · React (pharmacist UI) · JSON file storage · Docker Compose · structlog · Prometheus · MCP (Phase 9)
