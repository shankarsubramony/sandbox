# Phase 2 — Prescription Validation

**Date:** 2026-08-01  
**Status:** Complete — awaiting stakeholder approval  
**Depends on:** Phase 1 (Intake)  
**Architecture:** v1.3 | **Rules:** prescription_validation_v1 v1.0.0

---

## 1. Objective

Evaluate persisted prescriptions against the approved `prescription_validation_v1` rule set using an in-process Rules Engine library. Store deterministic validation results for downstream pipeline steps.

---

## 2. Scope

### In scope

| Item | Location |
|------|----------|
| Rules Engine library | `libs/rules_engine/` |
| Validation schemas | `libs/schemas/validation.py` |
| Validation Service (port 8003) | `services/validation/` |
| Context enrichment | NPI Luhn, DEA/NDC format, age, written-date, titration, duplicate flag |
| Result persistence | `data/validation/{prescription_id}.json` |
| Docker service | `docker-compose.yml` |

### Out of scope (later phases)

- Pipeline coordinator trigger
- Patient service
- Audit service logging
- PA evaluation (Phase 5)
- MCP agent layer (Phase 9)

---

## 3. APIs

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/validation/validate` | Validate persisted prescription by ID (idempotent) |
| POST | `/v1/validation/evaluate` | Evaluate raw prescription JSON (no persist) |
| GET | `/v1/validation/{prescription_id}/result` | Retrieve stored validation result |
| GET | `/health`, `/ready`, `/metrics` | Standard ops endpoints |

All endpoints require `X-API-Key`.

---

## 4. Rule evaluation semantics

- **REJECT rules:** condition describes the *valid* state; violation fires when condition is **false**
- **FLAG rules:** violation fires when condition is **true** (e.g. `DUP_SUSPECTED`)
- **Outcomes:** `VALID`, `VALID_WITH_WARNINGS`, `REJECTED`

---

## 5. Success criteria

| # | Criterion |
|---|-----------|
| 1 | All 5 samples in `config/rules/sample_prescriptions.json` produce expected outcomes |
| 2 | REJECTED results include violations array with rule_id + message |
| 3 | Duplicate prescriptions flagged as WARNING (`VALID_WITH_WARNINGS`), not rejected |
| 4 | Validation results persisted to `data/validation/` |
| 5 | Idempotent re-validation returns cached result |
| 6 | `/health`, `/ready`, `/metrics` respond |
| 7 | All tests pass |

---

## 6. How to run

```bash
# Local
make run-validation

# Validate a persisted prescription
curl -X POST http://localhost:8003/v1/validation/validate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-provider-key" \
  -d '{"prescription_id": "<uuid-from-intake>"}'

# Evaluate raw JSON (no persist)
curl -X POST http://localhost:8003/v1/validation/evaluate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-provider-key" \
  -d @test_fixtures/humira_rx.json
```

---

## 7. Approval

Reply **"Phase 2 approved"** to begin Phase 3 (Patient).
