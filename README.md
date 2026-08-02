# Speciality Pharmacy Prescription Processing System

End-to-end speciality pharmacy platform: prescription intake → validation → patient resolution → PBM eligibility → prior authorization → pharmacist review → CRM/shipping handoff.

## Phase 1 — Intake (complete)

Prescription Intake Service accepts prescriptions via **REST API** and **folder drop**, persists them as JSON.

## Phase 2 — Validation (complete)

Prescription Validation Service evaluates persisted prescriptions against `prescription_validation_v1` rules.

### Quick start

```bash
# Setup
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run locally
make run-local      # Intake on :8001
make run-validation # Validation on :8003

# Run tests
make test

# Run with Docker
make up
```

### Submit a prescription

```bash
curl -X POST http://localhost:8001/v1/prescriptions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-provider-key" \
  -d @test_fixtures/humira_rx.json
```

### Folder intake

```bash
mkdir -p data/intake/incoming
cp test_fixtures/humira_rx.json data/intake/incoming/rx-001.json
```

## Documentation

| Stage | Document | Status |
|-------|----------|--------|
| 1 — Architecture | [PR #1](https://github.com/shankarsubramony/sandbox/pull/1) (`docs/architecture/`) | Approved (v1.2) |
| 2 — Rules | [PR #1](https://github.com/shankarsubramony/sandbox/pull/1) (`config/rules/`) | Approved (v1.0.0) |
| 3 — Implementation Plan | [PR #1](https://github.com/shankarsubramony/sandbox/pull/1) (`docs/implementation/`) | Approved (gated) |
| Phase 1 — Intake | [PHASE_1_COMPLETION.md](docs/implementation/phases/PHASE_1_COMPLETION.md) | **Complete** |
| Phase 2 — Validation | [PHASE_2_COMPLETION.md](docs/implementation/phases/PHASE_2_COMPLETION.md) | **Complete** |

## Tech Stack

Python 3.12+ · FastAPI · JSON file storage · Docker Compose · structlog · Prometheus metrics
