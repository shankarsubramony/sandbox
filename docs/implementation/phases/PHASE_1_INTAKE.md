# Phase 1 — Prescription Intake
## Implementation Specification

**Phase:** 1 of 8  
**Status:** Ready to implement  
**Estimated duration:** 3 days  
**Blocked by:** Nothing — this is the first phase  
**Blocks:** Phase 2 (Validation)

---

## 1. Purpose

Build the prescription intake capability: accept prescriptions from healthcare providers via REST API and filesystem folder drop, validate and normalize the payload, and persist as JSON. No downstream processing in this phase — intake only.

This phase proves the foundation: monorepo scaffold, shared libraries, Docker setup, and observability baseline.

---

## 2. Scope

### In scope

| Item | Detail |
|------|--------|
| Monorepo scaffold | `pyproject.toml`, `docker-compose.yml`, `Makefile`, `.gitignore` |
| Shared libs (minimal) | `schemas`, `json_repository`, `observability`, `auth` (API key only) |
| Intake Service | Port 8001 |
| REST API | `POST /v1/prescriptions`, `GET /v1/prescriptions/{id}`, `GET /v1/prescriptions` |
| Folder watcher | Monitor `data/intake/incoming/`, quarantine, process, move to processed/failed |
| Schema validation | Pydantic models enforce prescription structure before persist |
| Idempotency | Same `external_reference_id` + API key → return existing prescription |
| Persistence | `data/prescriptions/{prescription_id}.json` |
| Observability | Structured JSON logs, correlation ID, basic Prometheus metrics |
| Tests | Unit + integration tests for API and folder intake |

### Out of scope (deferred to later phases)

- Prescription validation rules (Phase 2)
- Patient matching/creation (Phase 3)
- Audit logging (Phase 4)
- Pipeline coordinator / workflow (Phase 7)
- Mock PBMs, CRM (Phase 5)
- Pharmacist UI (Phase 8)
- Full observability stack (OTel Collector, Grafana — Phase 4; basic metrics in Phase 1)

---

## 3. Architecture (Phase 1 only)

```mermaid
flowchart LR
    Provider[Provider] -->|POST JSON| API[POST /v1/prescriptions]
    Provider -->|drop file| Folder[data/intake/incoming/]
    Folder --> Watcher[Folder Watcher]
    Watcher --> Quarantine[Quarantine]
    Quarantine --> Normalize[Normalize]
    API --> Normalize
    Normalize --> Persist[data/prescriptions/id.json]
    Persist --> Response[Return prescription_id]
```

---

## 4. API Specification

### POST /v1/prescriptions

**Auth:** `X-API-Key` header (provider API key)

**Request body:** Prescription input schema (see §5)

**Response (201 Created):**
```json
{
  "prescription_id": "uuid",
  "status": "RECEIVED",
  "received_at": "2026-08-01T18:00:00Z",
  "received_via": "api",
  "correlation_id": "uuid",
  "idempotency_key": "hash"
}
```

**Response (200 OK):** Same shape when idempotent re-submission detected.

**Errors:**
| Code | Condition |
|------|-----------|
| 400 | Invalid JSON schema |
| 401 | Missing/invalid API key |
| 413 | Body > 1MB |
| 429 | Rate limit exceeded (60 req/min per key) |

### GET /v1/prescriptions/{prescription_id}

**Auth:** Service JWT or API key

**Response (200):** Full normalized prescription record.

### GET /v1/prescriptions

**Auth:** Service JWT or API key

**Query params:** `status` (optional filter), `limit` (default 50), `offset`

**Response (200):** Array of prescription summaries.

### GET /health / GET /ready / GET /metrics

Standard endpoints per architecture §11.

---

## 5. Data Models

### Input schema (provider submits)

Matches architecture v1.2 §5.1:

```json
{
  "patient": {
    "first_name": "string",
    "last_name": "string",
    "date_of_birth": "YYYY-MM-DD",
    "sex": "M|F|U",
    "age": "integer (optional — computed if omitted)"
  },
  "therapy": {
    "name": "string",
    "indication": "string"
  },
  "drug": {
    "name": "string",
    "ndc": "string",
    "strength": "string",
    "dosage_form": "string",
    "quantity": "number",
    "days_supply": "integer",
    "directions": "string",
    "is_titration": "boolean",
    "titration_schedule": [{ "dose": "string", "duration_days": "integer", "instructions": "string" }]
  },
  "prescriber": {
    "npi": "string",
    "dea": "string",
    "first_name": "string",
    "last_name": "string",
    "phone": "string",
    "address": { "line1": "string", "city": "string", "state": "string", "zip": "string" }
  },
  "written_date": "YYYY-MM-DD",
  "external_reference_id": "string (optional)"
}
```

### Stored record (system adds)

```json
{
  "prescription_id": "uuid",
  "version": 1,
  "status": "RECEIVED",
  "received_at": "ISO-8601",
  "received_via": "api|folder",
  "provider_api_key_id": "hash of API key",
  "idempotency_key": "hash(provider_key_id + external_reference_id)",
  "correlation_id": "uuid",
  "patient": { "...": "..." },
  "therapy": { "...": "..." },
  "drug": { "...": "..." },
  "prescriber": { "...": "..." },
  "written_date": "YYYY-MM-DD",
  "external_reference_id": "string|null"
}
```

---

## 6. Folder Intake Flow

```
1. Provider drops {filename}.json into data/intake/incoming/
2. Watcher detects new file (watchdog, polling fallback)
3. Validate filename: .json only, no path traversal, no symlinks, max 1MB
4. Atomic move to data/intake/quarantine/{filename}
5. Parse JSON; validate against Pydantic schema
6. On schema pass:
   a. Normalize (assign prescription_id, correlation_id, timestamps)
   b. Check idempotency (external_reference_id if present)
   c. Persist to data/prescriptions/{prescription_id}.json
   d. Move source file to data/intake/processed/{filename}
7. On schema fail:
   a. Write error reason to data/intake/failed/{filename}.error.json
   b. Move source file to data/intake/failed/{filename}
```

---

## 7. File Structure (Phase 1 deliverables)

```
specialty-pharmacy/
├── pyproject.toml
├── docker-compose.yml              # intake service only
├── Makefile                        # make up, make test, make intake-logs
├── README.md
├── config/
│   └── services.json               # intake URL only
├── libs/
│   ├── schemas/
│   │   ├── prescription.py
│   │   └── common.py
│   ├── json_repository/
│   │   └── repository.py
│   ├── observability/
│   │   ├── logging.py
│   │   ├── metrics.py
│   │   └── middleware.py
│   └── auth/
│       └── api_key.py
├── services/
│   └── intake/
│       ├── Dockerfile
│       ├── app/
│       │   ├── main.py
│       │   ├── routes/v1.py
│       │   ├── services/
│       │   │   ├── normalization.py
│       │   │   └── folder_watcher.py
│       │   └── repositories/
│       │       └── prescription_repo.py
│       └── tests/
│           ├── test_api.py
│           ├── test_folder_watcher.py
│           └── test_normalization.py
├── data/                           # gitignored, created at runtime
│   ├── intake/
│   │   ├── incoming/
│   │   ├── quarantine/
│   │   ├── processed/
│   │   └── failed/
│   └── prescriptions/
└── tests/
    └── integration/
        └── test_intake_e2e.py
```

---

## 8. Observability (Phase 1 baseline)

| Signal | Implementation |
|--------|----------------|
| Logs | structlog JSON to stdout; fields: timestamp, level, service, correlation_id, prescription_id, event |
| Metrics | Prometheus: `http_requests_total`, `http_request_duration_seconds`, `intake_files_total{channel,result}` |
| Tracing | Correlation ID middleware only; full OTel tracing deferred to Phase 4 |
| PHI safety | Log prescription_id only; never patient name, DOB, drug details |

### Standard log events

```
prescription.received          — API or folder intake accepted
prescription.idempotent_hit    — duplicate external_reference_id returned existing
prescription.folder.quarantined
prescription.folder.processed
prescription.folder.failed
```

---

## 9. Security (Phase 1)

| Control | Implementation |
|---------|----------------|
| Provider auth | `X-API-Key` header; keys in env `PROVIDER_API_KEYS` |
| Input validation | Pydantic models; reject >1MB; JSON depth limit |
| Folder hardening | No symlinks; filename allowlist; intake dir owned exclusively by intake service |
| Rate limiting | 60 req/min per API key |
| Error responses | No stack traces; no PHI in error bodies |

---

## 10. Tests

### Unit tests

| Test | Validates |
|------|-----------|
| `test_normalize_assigns_ids` | prescription_id, correlation_id, timestamps generated |
| `test_idempotency_same_external_ref` | Second submit returns same prescription_id |
| `test_schema_rejects_missing_patient` | 400 on incomplete payload |
| `test_filename_validation` | Rejects path traversal, non-.json |
| `test_api_key_required` | 401 without key |
| `test_api_key_invalid` | 401 with wrong key |

### Integration tests

| Test | Validates |
|------|-----------|
| `test_post_prescription_persists` | POST → file exists in data/prescriptions/ |
| `test_get_prescription_by_id` | GET returns persisted record |
| `test_folder_drop_ingested` | Drop file → processed within 5s |
| `test_folder_invalid_json_failed` | Bad JSON → moved to failed/ with error file |
| `test_metrics_endpoint` | GET /metrics returns Prometheus format |

### Test data

Use samples from `config/rules/sample_prescriptions.json` (valid Humira prescription).

---

## 11. Success Criteria (approval checklist)

| # | Criterion | Verified by |
|---|-----------|-------------|
| 1 | POST valid prescription → 201 + prescription_id | integration test |
| 2 | GET prescription by ID returns full record | integration test |
| 3 | Folder drop ingested within 5 seconds | integration test |
| 4 | Invalid JSON moved to failed/ with error reason | integration test |
| 5 | Idempotent re-submission returns existing record | unit test |
| 6 | Logs contain correlation_id, no PHI | log inspection |
| 7 | /health, /ready, /metrics respond | manual / test |
| 8 | All tests pass (`make test`) | CI / local |
| 9 | Docker compose starts intake service | `make up` |
| 10 | Phase completion report published | docs |

---

## 12. Demo Script (for approval review)

```bash
# Start intake service
make up

# Submit via API
curl -X POST http://localhost:8001/v1/prescriptions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-provider-key" \
  -d @config/rules/sample_prescriptions.json  # extract first sample

# Verify persisted
curl http://localhost:8001/v1/prescriptions/{prescription_id} \
  -H "X-API-Key: dev-provider-key"

# Submit via folder
cp test_fixtures/humira_rx.json data/intake/incoming/rx-001.json
# Wait 5s, verify in data/intake/processed/ and data/prescriptions/

# Check metrics
curl http://localhost:8001/metrics
```

---

## 13. Phase Completion Deliverables

When implementation is done, publish:

- `phases/PHASE_1_COMPLETION.md` — test results, demo output, known issues
- Updated `README.md` with Phase 1 run instructions
- All code per §7 file structure

---

## 14. Approval

Reply with:
- **"Phase 1 approved"** → begin Phase 2 (Validation)
- **"Phase 1 changes:"** → list adjustments

---

*Phase 1 specification — ready for implementation*
