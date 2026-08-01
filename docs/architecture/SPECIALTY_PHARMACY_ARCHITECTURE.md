# Speciality Pharmacy Prescription Processing System
## Architecture & High-Level Design (Stage 1)

**Version:** 1.0 (Draft for Review)  
**Date:** 2026-08-01  
**Status:** Pending stakeholder approval — no implementation or rule authoring until approved

---

## 1. Executive Summary

This document defines the architecture for a **speciality pharmacy prescription processing system** modeled after workflows used by organizations such as Accredo. The system accepts prescriptions from providers, validates authenticity, manages patient profiles, verifies insurance coverage via PBM services, evaluates prior authorization requirements, routes prescriptions through pharmacist human-in-the-loop (HITL) review, and hands off approved orders to a CRM module for shipping and tracking.

### Success Criteria (Stage 1 scope boundary)
The architecture must support an end-to-end flow: **prescription intake → validation → patient resolution → coverage/PA → pharmacist approval → CRM handoff**, at a target volume of **~100 prescriptions per hour** (~1.6/min), with no traditional database — all persistent state stored as **JSON files on disk**.

### Confirmed Design Decisions

| Decision | Choice |
|----------|--------|
| Backend stack | Python + FastAPI |
| Intake | Dual-mode: watched folder + REST API |
| External systems (PBMs, CRM) | Realistic mock services with simulated latency |
| Pharmacist HITL | Web UI backed by REST APIs |
| Storage | JSON files only (no database) |
| Independent review | GPT subagent for architecture + security |

---

## 2. System Context

```mermaid
flowchart TB
    subgraph external [External Actors and Systems]
        Provider[Healthcare Provider]
        Pharmacist[Pharmacist]
        ESI[Express Scripts PBM]
        CVS[CVS Caremark PBM]
        Optum[Optum Rx PBM]
        CRMExt[CRM / Fulfillment System]
    end

    subgraph system [Speciality Pharmacy Platform]
        Platform[Prescription Processing Platform]
    end

    Provider -->|JSON file or API| Platform
    Pharmacist -->|Web UI| Platform
    Platform -->|Mock adapters| ESI
    Platform -->|Mock adapters| CVS
    Platform -->|Mock adapters| Optum
    Platform -->|Order handoff| CRMExt
```

---

## 3. Architectural Principles

1. **Composable microservices** — Each bounded context is an independently deployable FastAPI service with a clear API contract.
2. **JSON-as-datastore** — No relational or document database; each service owns a directory of JSON files. Repository pattern abstracts storage for future migration.
3. **API-first** — Every action (including pharmacist review) is exposed as a versioned REST endpoint; the Web UI is a thin client.
4. **Deterministic rules** — Prescription validation and prior authorization decisions are driven by externalized JSON rule definitions evaluated by a shared Rules Engine.
5. **Checkpointed orchestration** — Pipeline state is persisted after each step for crash recovery and idempotent retries.
6. **Audit by default** — Every state transition on a prescription produces an append-only audit record.
7. **Fail closed** — Validation failures, coverage denials, and pharmacist rejections halt the pipeline; no silent bypass.

---

## 4. Component Architecture

### 4.1 Component Overview

| # | Component | Port (dev) | Responsibility |
|---|-----------|------------|----------------|
| 1 | Prescription Intake Service | 8001 | Folder watcher + POST API; normalize and persist incoming Rx |
| 2 | Rules Engine | 8002 | Generic JSON rule evaluation (shared by validation & PA) |
| 3 | Prescription Validation Service | 8003 | Deterministic authenticity/completeness checks |
| 4 | Patient Service | 8004 | Patient lookup, match, and create |
| 5 | Eligibility & PBM Orchestrator | 8005 | Fan-out to PBM adapters; aggregate coverage |
| 6 | Prior Authorization Service | 8006 | PA requirement evaluation and status tracking |
| 7 | Pharmacist Review Service (HITL) | 8007 | Review queue, approve/reject APIs |
| 8 | Shipping & CRM Handoff Service | 8008 | Label generation + CRM order submission |
| 9 | Pipeline Coordinator | 8009 | Orchestrates end-to-end workflow |
| 10 | Audit Service | 8010 | Append-only audit log writer/reader |
| — | Pharmacist Web UI | 3000 | SPA consuming Review Service APIs |
| — | Mock PBM Services | 8101–8103 | Express Scripts, CVS, Optum simulators |
| — | Mock CRM Service | 8104 | Order intake simulator |

### 4.2 Component Diagram

```mermaid
flowchart LR
    Provider[Provider] -->|drop file| IntakeFolder[Watched Folder]
    Provider -->|POST| IntakeAPI[Intake API]
    IntakeFolder --> Intake[Intake Service]
    IntakeAPI --> Intake
    Intake --> Coordinator[Pipeline Coordinator]
    Coordinator --> Validation[Validation Service]
    Validation --> Rules[Rules Engine]
    Coordinator --> Patient[Patient Service]
    Coordinator --> Eligibility[Eligibility Orchestrator]
    Eligibility --> ESI["Mock Express Scripts"]
    Eligibility --> CVS["Mock CVS Caremark"]
    Eligibility --> Optum["Mock Optum Rx"]
    Coordinator --> PA[Prior Auth Service]
    PA --> Rules
    Coordinator --> Review[Pharmacist Review Service]
    Review --> ReviewUI[Pharmacist Web UI]
    Coordinator --> Shipping[Shipping and CRM Handoff]
    Shipping --> CRM["Mock CRM"]
    Coordinator --> Audit[Audit Service]
```

---

## 5. Component Specifications

### 5.1 Prescription Intake Service

**Purpose:** Accept prescriptions from providers via two channels and normalize them into the internal schema.

**Intake channels:**
1. **Filesystem watcher** — Monitors `data/intake/incoming/` using `watchdog`. On new `.json` file: validate, move to `data/intake/processed/` or `data/intake/failed/`.
2. **REST API** — `POST /v1/prescriptions` accepts the same JSON payload directly.

Both channels invoke the same normalization pipeline and call the Pipeline Coordinator to begin processing.

**Minimum prescription attributes (input schema):**

```json
{
  "patient": {
    "first_name": "string",
    "last_name": "string",
    "date_of_birth": "YYYY-MM-DD",
    "sex": "M|F|U",
    "age": "integer (computed or supplied)"
  },
  "therapy": {
    "name": "string",
    "indication": "string"
  },
  "drug": {
    "name": "string",
    "ndc": "string (11-digit)",
    "strength": "string",
    "dosage_form": "string",
    "quantity": "number",
    "days_supply": "integer",
    "directions": "string",
    "is_titration": "boolean",
    "titration_schedule": [
      { "dose": "string", "duration_days": "integer", "instructions": "string" }
    ]
  },
  "prescriber": {
    "npi": "string (10-digit)",
    "dea": "string",
    "first_name": "string",
    "last_name": "string",
    "phone": "string",
    "address": { "line1": "string", "city": "string", "state": "string", "zip": "string" }
  },
  "written_date": "YYYY-MM-DD",
  "external_reference_id": "string (optional, provider-side ID)"
}
```

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/prescriptions` | Submit a new prescription |
| GET | `/v1/prescriptions/{id}` | Retrieve prescription by ID |
| GET | `/v1/prescriptions` | List prescriptions (filter by status) |
| GET | `/health` | Health check |

**Storage:** `data/prescriptions/{prescription_id}.json`

**Output:** Normalized prescription with system-generated `prescription_id`, `status: RECEIVED`, `received_at` timestamp. Triggers Pipeline Coordinator via `POST /v1/pipeline/start`.

---

### 5.2 Rules Engine

**Purpose:** Shared, generic evaluator for JSON-defined rules. Used by Validation Service and Prior Authorization Service.

**Rule definition format (conceptual — actual rules to be authored in a later phase with stakeholder approval):**

```json
{
  "rule_set_id": "prescription_validation_v1",
  "rules": [
    {
      "rule_id": "REQ_PATIENT_DOB",
      "description": "Patient date of birth is required",
      "condition": { "field": "patient.date_of_birth", "operator": "exists" },
      "severity": "ERROR",
      "action": "REJECT"
    }
  ]
}
```

**Supported operators (initial set):** `exists`, `equals`, `not_equals`, `matches_regex`, `in_list`, `greater_than`, `less_than`, `and`, `or`, `not`.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/rules/evaluate` | Evaluate a rule set against a context payload |
| GET | `/v1/rules/{rule_set_id}` | Retrieve a rule set definition |
| GET | `/health` | Health check |

**Storage:** `data/rules/{rule_set_id}.json`

---

### 5.3 Prescription Validation Service

**Purpose:** Validate prescription authenticity and completeness using deterministic rules via the Rules Engine.

**Validation categories:**
- **Completeness** — All required fields present (patient, drug, prescriber, therapy).
- **Format** — NPI (10 digits, Luhn check), DEA format, NDC format, date formats.
- **Clinical sanity** — Quantity > 0, days_supply > 0, titration schedule present when `is_titration=true`.
- **Temporal** — Written date not in the future, not expired (configurable max age, e.g., 365 days).
- **Duplicate detection** — Same patient + drug + prescriber + written_date within a configurable window.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/validation/validate` | Validate a prescription payload |
| GET | `/v1/validation/{prescription_id}/result` | Get validation result |
| GET | `/health` | Health check |

**Storage:** `data/validation/{prescription_id}.json`

**Outcomes:** `VALID` (proceed) or `REJECTED` (halt pipeline with reasons array).

---

### 5.4 Patient Service

**Purpose:** Determine whether the patient exists; create a new profile if not.

**Matching logic:**
- Primary match: normalized `last_name` + `date_of_birth` + `sex`.
- Secondary tiebreaker (if multiple matches): `first_name` fuzzy match.
- No match → create new patient record with generated `patient_id`.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/patients/find-or-create` | Match existing or create new patient |
| GET | `/v1/patients/{patient_id}` | Retrieve patient profile |
| GET | `/v1/patients` | Search patients (query params) |
| GET | `/health` | Health check |

**Storage:** `data/patients/{patient_id}.json`

**Patient record schema (minimal):**

```json
{
  "patient_id": "uuid",
  "first_name": "string",
  "last_name": "string",
  "date_of_birth": "YYYY-MM-DD",
  "sex": "M|F|U",
  "created_at": "ISO-8601",
  "updated_at": "ISO-8601",
  "insurance": {
    "member_id": "string",
    "payer_id": "string",
    "group_number": "string"
  }
}
```

---

### 5.5 Eligibility & PBM Orchestrator

**Purpose:** Verify patient insurance coverage by calling PBM services and aggregating results.

**Adapter pattern:**

```python
class PayerAdapter(Protocol):
    async def verify_eligibility(
        self, patient: Patient, drug: Drug
    ) -> EligibilityResult: ...
```

**Registered adapters (mock):**
- `express_scripts` — port 8101
- `cvs_caremark` — port 8102
- `optum_rx` — port 8103

**Orchestration strategy:**
1. Determine which PBMs to query based on patient's `insurance.payer_id` (or query all if unknown).
2. Fan out async calls via `httpx` with configurable timeout (default 5s per PBM).
3. Aggregate: first `COVERED` response wins; if all return `NOT_COVERED` or timeout → `NOT_COVERED`.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/eligibility/verify` | Verify coverage for patient + drug |
| GET | `/v1/eligibility/{prescription_id}/result` | Get eligibility result |
| GET | `/health` | Health check |

**Storage:** `data/eligibility/{prescription_id}.json`

**Mock PBM response schema:**

```json
{
  "payer": "express_scripts",
  "status": "COVERED|NOT_COVERED|PENDING",
  "plan_name": "string",
  "copay": "number",
  "deductible_met": "boolean",
  "prior_auth_required": "boolean",
  "response_time_ms": "integer"
}
```

---

### 5.6 Prior Authorization Service

**Purpose:** Determine if prior authorization is required for the prescribed drug and track PA status.

**Decision logic:**
1. Consult drug-keyed PA rules via Rules Engine (`rule_set_id: prior_auth_v1`).
2. Cross-reference PBM response `prior_auth_required` flag.
3. If PA required → create PA record with status `PENDING`; mock auto-approval after configurable delay (simulating payer response).
4. If PA not required → status `NOT_REQUIRED`, proceed.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/prior-auth/evaluate` | Evaluate PA requirement |
| GET | `/v1/prior-auth/{prescription_id}` | Get PA status |
| POST | `/v1/prior-auth/{prescription_id}/approve` | Manual PA approval (admin override) |
| GET | `/health` | Health check |

**Storage:** `data/prior_auth/{prescription_id}.json`

**PA statuses:** `NOT_REQUIRED`, `PENDING`, `APPROVED`, `DENIED`

---

### 5.7 Pharmacist Review Service (HITL)

**Purpose:** Present validated, coverage-verified prescriptions to a pharmacist for final approval before shipping.

**Workflow:**
1. Pipeline Coordinator enqueues prescription with status `PENDING_REVIEW`.
2. Pharmacist views queue via Web UI (backed by `GET /v1/review/queue`).
3. Pharmacist reviews prescription details, validation results, coverage, and PA status.
4. Pharmacist approves (`POST /v1/review/{id}/approve`) or rejects (`POST /v1/review/{id}/reject`) with optional notes.
5. On approval → Pipeline Coordinator resumes to Shipping/CRM step.
6. On rejection → status `PHARMACIST_REJECTED`, pipeline halted.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| GET | `/v1/review/queue` | List prescriptions awaiting review |
| GET | `/v1/review/{prescription_id}` | Full review context (Rx + validation + coverage + PA) |
| POST | `/v1/review/{prescription_id}/approve` | Approve for shipping |
| POST | `/v1/review/{prescription_id}/reject` | Reject with reason |
| GET | `/health` | Health check |

**Storage:** `data/reviews/{prescription_id}.json`

**Authentication:** Pharmacist JWT required (see Security section).

---

### 5.8 Shipping & CRM Handoff Service

**Purpose:** Generate shipping label and submit order to CRM for fulfillment.

**On pharmacist approval:**
1. Generate mock shipping label (tracking number, carrier, estimated delivery).
2. POST order payload to Mock CRM (`POST /v1/crm/orders`).
3. Update prescription status to `SHIPPED`.
4. Return tracking details to Pipeline Coordinator.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/shipping/create-label` | Generate shipping label |
| POST | `/v1/shipping/handoff` | Full handoff: label + CRM submission |
| GET | `/v1/shipping/{prescription_id}` | Get shipping/tracking info |
| GET | `/health` | Health check |

**Storage:** `data/shipping/{prescription_id}.json`

**CRM order payload:**

```json
{
  "prescription_id": "uuid",
  "patient_id": "uuid",
  "drug": { "ndc": "string", "quantity": "number" },
  "shipping_address": { "line1": "string", "city": "string", "state": "string", "zip": "string" },
  "tracking_number": "string",
  "carrier": "string",
  "priority": "standard|expedited"
}
```

---

### 5.9 Pipeline Coordinator

**Purpose:** Orchestrate the end-to-end prescription processing workflow.

**Orchestration model:** Synchronous HTTP-chained pipeline with checkpointed state. Each step completes before the next begins. State is persisted to `data/workflow/{prescription_id}.json` after every transition.

**Pipeline steps:**

```
RECEIVED → VALIDATING → VALIDATED → PATIENT_RESOLVED →
ELIGIBILITY_CHECK → PA_EVALUATED → PENDING_REVIEW →
PHARMACIST_APPROVED → SHIPPING → SHIPPED
```

**Failure/rejection paths:**

```
VALIDATING → REJECTED (validation failed)
ELIGIBILITY_CHECK → NOT_COVERED (no coverage)
PA_EVALUATED → PA_DENIED
PENDING_REVIEW → PHARMACIST_REJECTED
Any step → FAILED (transient error, retryable)
```

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/pipeline/start` | Start pipeline for a prescription |
| GET | `/v1/pipeline/{prescription_id}/status` | Current pipeline status |
| POST | `/v1/pipeline/{prescription_id}/resume` | Resume from last checkpoint (after HITL approval or retry) |
| POST | `/v1/pipeline/{prescription_id}/retry` | Retry a failed step |
| GET | `/health` | Health check |

**Workflow checkpoint schema:**

```json
{
  "prescription_id": "uuid",
  "current_step": "ELIGIBILITY_CHECK",
  "status": "IN_PROGRESS|COMPLETED|FAILED|REJECTED",
  "steps_completed": ["RECEIVED", "VALIDATING", "VALIDATED", "PATIENT_RESOLVED"],
  "steps_failed": [],
  "retry_count": 0,
  "last_updated": "ISO-8601",
  "context": {
    "patient_id": "uuid",
    "validation_result": "VALID",
    "eligibility_status": null
  }
}
```

**Retry policy:** Exponential backoff, max 3 retries per step for transient failures (HTTP 5xx, timeout). Non-retryable failures (validation reject, coverage deny) halt immediately.

**HITL pause:** Pipeline enters `WAITING` state at `PENDING_REVIEW`. Resumes only on pharmacist approval via `POST /v1/pipeline/{id}/resume`.

---

### 5.10 Audit Service

**Purpose:** Immutable, append-only audit trail for every prescription state transition.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/audit/log` | Append an audit entry |
| GET | `/v1/audit/{prescription_id}` | Retrieve full audit trail |
| GET | `/health` | Health check |

**Storage:** `data/audit/{prescription_id}.log.json` (append-only array)

**Audit entry schema:**

```json
{
  "timestamp": "ISO-8601",
  "prescription_id": "uuid",
  "event": "VALIDATION_COMPLETED",
  "actor": "system|pharmacist:{id}|provider",
  "details": { "result": "VALID", "rules_evaluated": 12 },
  "previous_status": "VALIDATING",
  "new_status": "VALIDATED"
}
```

---

## 6. End-to-End Sequence

```mermaid
sequenceDiagram
    participant Prov as Provider
    participant Intake as Intake Service
    participant Coord as Pipeline Coordinator
    participant Val as Validation Service
    participant Rules as Rules Engine
    participant Pat as Patient Service
    participant Elig as Eligibility Orchestrator
    participant PBM as Mock PBMs
    participant PA as Prior Auth Service
    participant Rev as Pharmacist Review
    participant UI as Pharmacist Web UI
    participant Ship as Shipping/CRM
    participant Audit as Audit Service

    Prov->>Intake: POST /v1/prescriptions (or file drop)
    Intake->>Intake: Normalize and persist Rx
    Intake->>Coord: POST /v1/pipeline/start
    Coord->>Audit: Log RECEIVED

    Coord->>Val: POST /v1/validation/validate
    Val->>Rules: POST /v1/rules/evaluate
    Rules-->>Val: Rule results
    Val-->>Coord: VALID / REJECTED
    Coord->>Audit: Log VALIDATION_COMPLETED

    alt Validation REJECTED
        Coord->>Coord: Halt pipeline
    end

    Coord->>Pat: POST /v1/patients/find-or-create
    Pat-->>Coord: patient_id
    Coord->>Audit: Log PATIENT_RESOLVED

    Coord->>Elig: POST /v1/eligibility/verify
    Elig->>PBM: Fan-out eligibility checks
    PBM-->>Elig: Coverage responses
    Elig-->>Coord: Coverage result
    Coord->>Audit: Log ELIGIBILITY_CHECKED

    Coord->>PA: POST /v1/prior-auth/evaluate
    PA->>Rules: POST /v1/rules/evaluate
    Rules-->>PA: PA rule results
    PA-->>Coord: PA status
    Coord->>Audit: Log PA_EVALUATED

    Coord->>Rev: Enqueue PENDING_REVIEW
    Rev-->>UI: Prescription in queue
    UI->>Rev: GET /v1/review/queue
    Rev-->>UI: Queue items

    UI->>Rev: POST /v1/review/{id}/approve
    Rev->>Coord: POST /v1/pipeline/{id}/resume
    Coord->>Audit: Log PHARMACIST_APPROVED

    Coord->>Ship: POST /v1/shipping/handoff
    Ship->>Ship: Generate label + POST to CRM
    Ship-->>Coord: tracking_number
    Coord->>Audit: Log SHIPPED
```

---

## 7. Prescription State Machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> VALIDATED: rules pass
    VALIDATING --> REJECTED: rules fail
    VALIDATED --> PATIENT_RESOLVED
    PATIENT_RESOLVED --> ELIGIBILITY_CHECK
    ELIGIBILITY_CHECK --> NOT_COVERED: no coverage
    ELIGIBILITY_CHECK --> PA_EVALUATED: covered
    PA_EVALUATED --> PA_DENIED: PA denied
    PA_EVALUATED --> PENDING_REVIEW: PA approved or not required
    PENDING_REVIEW --> PHARMACIST_REJECTED: pharmacist rejects
    PENDING_REVIEW --> PHARMACIST_APPROVED: pharmacist approves
    PHARMACIST_APPROVED --> SHIPPING
    SHIPPING --> SHIPPED
    SHIPPED --> [*]
    REJECTED --> [*]
    NOT_COVERED --> [*]
    PA_DENIED --> [*]
    PHARMACIST_REJECTED --> [*]
```

---

## 8. Data Architecture

### 8.1 Directory Layout

```
data/
├── intake/
│   ├── incoming/          # Provider drops JSON files here
│   ├── processed/         # Successfully ingested files
│   └── failed/            # Failed ingestion files
├── prescriptions/         # Intake Service
├── validation/            # Validation Service
├── patients/              # Patient Service
├── eligibility/           # Eligibility Orchestrator
├── prior_auth/            # Prior Auth Service
├── reviews/               # Pharmacist Review Service
├── shipping/              # Shipping & CRM Handoff
├── workflow/              # Pipeline Coordinator checkpoints
├── audit/                 # Audit Service logs
└── rules/                 # Rules Engine rule sets
```

### 8.2 Data Ownership Rules

- Each service **owns** its directory — no other service reads/writes it directly.
- Cross-service data access is **only via REST APIs**.
- The Pipeline Coordinator reads workflow checkpoints it owns and calls other services for their data.

### 8.3 Concurrency & Consistency

At ~100 Rx/hour (~1.6/min), file-based storage with these safeguards is sufficient:

1. **Atomic writes** — Write to temp file, then `os.rename()` to target path.
2. **Per-record file locks** — `fcntl.flock` or `filelock` library on `{record_id}.lock` files.
3. **Optimistic concurrency** — Each JSON record includes `version` field; updates rejected if version mismatch.
4. **Idempotent operations** — Pipeline steps check current state before acting (e.g., don't re-validate if already `VALIDATED`).

### 8.4 Repository Pattern

```python
class JsonRepository(Protocol[T]):
    async def get(self, id: str) -> T | None: ...
    async def save(self, entity: T) -> T: ...
    async def find(self, query: dict) -> list[T]: ...
    async def delete(self, id: str) -> bool: ...
```

All services use this interface. Swapping to PostgreSQL/MongoDB later requires only a new repository implementation.

---

## 9. Integration Patterns

### 9.1 Inter-Service Communication

| Pattern | Usage |
|---------|-------|
| Sync REST (HTTP) | All inter-service calls via `httpx` async client |
| Request/Response | Pipeline Coordinator drives sequential steps |
| Fan-out/Fan-in | Eligibility Orchestrator queries multiple PBMs in parallel |
| Callback/Resume | Pharmacist approval triggers pipeline resume |

### 9.2 External System Integration

| System | Pattern | Notes |
|--------|---------|-------|
| Express Scripts | Adapter + Mock | `PayerAdapter` interface; mock returns config-driven responses |
| CVS Caremark | Adapter + Mock | Same interface; different mock config |
| Optum Rx | Adapter + Mock | Same interface; different mock config |
| CRM | REST client + Mock | `POST /v1/crm/orders`; mock acknowledges and returns order ID |

Mock services simulate realistic latency (200–800ms random) and deterministic outcomes based on patient/drug input fields (e.g., specific `member_id` values trigger `NOT_COVERED`).

### 9.3 Service Discovery (Development)

Services register URLs in environment variables or a shared `config/services.json`:

```json
{
  "intake": "http://localhost:8001",
  "rules_engine": "http://localhost:8002",
  "validation": "http://localhost:8003",
  "patient": "http://localhost:8004",
  "eligibility": "http://localhost:8005",
  "prior_auth": "http://localhost:8006",
  "review": "http://localhost:8007",
  "shipping": "http://localhost:8008",
  "coordinator": "http://localhost:8009",
  "audit": "http://localhost:8010"
}
```

Production would use a service mesh or DNS-based discovery.

---

## 10. Scalability & Performance

### 10.1 Volume Target

- **100 prescriptions/hour** = ~1.67/min = ~1 every 36 seconds.
- Peak estimate (2x): 200/hour = ~3.3/min.

### 10.2 Scaling Strategy

| Layer | Approach |
|-------|----------|
| Intake | Multiple watcher instances with file-level locking; API horizontally scalable (stateless) |
| Pipeline Coordinator | Multiple instances with prescription-level locking on workflow files |
| Domain services | Stateless FastAPI workers behind load balancer |
| Rules Engine | Stateless; rule sets loaded into memory at startup, reloadable via API |
| JSON storage | Shared filesystem (NFS/EFS) or local with sticky sessions per prescription |
| Mock PBMs | Independent processes; latency simulation doesn't block other prescriptions |

### 10.3 Performance Budgets (per prescription)

| Step | Target latency |
|------|---------------|
| Intake + normalize | < 200ms |
| Validation (rules) | < 500ms |
| Patient find/create | < 200ms |
| Eligibility (3 PBMs parallel) | < 2s (bounded by slowest PBM + timeout) |
| PA evaluation | < 500ms |
| Pharmacist review | Human-dependent (SLA TBD) |
| Shipping + CRM handoff | < 1s |
| **Total (excluding HITL)** | **< 5s** |

### 10.4 Bottleneck Analysis

At 100/hr, no component is under significant load. The architecture is designed for composability and clean boundaries rather than extreme throughput. If volume grows beyond ~1,000/hr, revisit:
- Event-driven orchestration (replace sync HTTP chain)
- Dedicated datastore (replace JSON files)
- Message broker for decoupling

---

## 11. Repository Layout (Proposed)

```
specialty-pharmacy/
├── docker-compose.yml
├── pyproject.toml
├── README.md
├── config/
│   └── services.json
├── libs/
│   ├── schemas/           # Shared Pydantic models
│   ├── rules_engine/      # Rule evaluation library
│   ├── json_repository/   # File-based repository
│   └── auth/              # JWT/API key utilities
├── services/
│   ├── intake/
│   ├── rules_engine/
│   ├── validation/
│   ├── patient/
│   ├── eligibility/
│   ├── prior_auth/
│   ├── review/
│   ├── shipping/
│   ├── coordinator/
│   └── audit/
├── mocks/
│   ├── express_scripts/
│   ├── cvs_caremark/
│   ├── optum_rx/
│   └── crm/
├── ui/
│   └── pharmacist/        # React SPA or FastAPI+Jinja
├── data/                  # Runtime data (gitignored)
└── tests/
    ├── unit/
    ├── integration/
    ├── performance/
    └── security/
```

Each service follows the same internal structure:

```
services/intake/
├── app/
│   ├── main.py
│   ├── routes/
│   ├── services/
│   └── repositories/
├── Dockerfile
└── tests/
```

---

## 12. Security Architecture (Initial Design)

> Full security review to be performed by independent GPT subagent. Items below are the initial design intent.

### 12.1 Authentication & Authorization

| Actor | Mechanism | Scope |
|-------|-----------|-------|
| Provider (intake API) | API key in `X-API-Key` header | POST prescriptions only |
| Inter-service | Service JWT (shared secret or mTLS) | All internal APIs |
| Pharmacist (review UI) | JWT login (username/password → token) | Review queue, approve/reject |
| Admin | JWT with admin role | PA override, pipeline retry |

### 12.2 PHI Protection

- JSON data files stored with restricted filesystem permissions (owner read/write only).
- No PHI in logs — structured logging with prescription_id references only.
- Audit log entries reference IDs, not raw PHI.
- API responses for review queue include PHI (required for pharmacist review) — transmitted over HTTPS only.

### 12.3 Input Validation

- All API inputs validated via Pydantic models before processing.
- Intake folder: reject files > 1MB, non-`.json` extensions, path traversal in filenames.
- JSON schema validation on file drop before moving to processing.

### 12.4 Audit Integrity

- Audit log is append-only (no update/delete APIs).
- Each entry includes hash of previous entry (hash chain) for tamper detection.
- Audit Service has no delete endpoint.

### 12.5 Network Security

- All services communicate over HTTP internally (development) / HTTPS (production).
- Mock external services on separate ports, not exposed publicly.
- Pharmacist UI served over HTTPS with CORS restricted to UI origin.

---

## 13. Pharmacist Web UI (High-Level)

**Technology:** Lightweight React SPA (or FastAPI + Jinja2 templates — decision deferred to implementation phase).

**Pages:**
1. **Login** — Authenticate pharmacist.
2. **Review Queue** — Table of prescriptions with status `PENDING_REVIEW`, sorted by received date.
3. **Review Detail** — Full context: patient info, drug details, validation results, coverage status, PA status. Approve/Reject buttons with notes field.
4. **History** — Previously reviewed prescriptions with outcomes.

**All actions via Review Service APIs** — the UI contains no business logic.

---

## 14. Deployment Architecture (Development)

```mermaid
flowchart TB
    subgraph docker [Docker Compose]
        Intake[Intake :8001]
        Rules[Rules Engine :8002]
        Validation[Validation :8003]
        Patient[Patient :8004]
        Eligibility[Eligibility :8005]
        PA[Prior Auth :8006]
        Review[Review :8007]
        Shipping[Shipping :8008]
        Coordinator[Coordinator :8009]
        Audit[Audit :8010]
        MockESI[Mock ESI :8101]
        MockCVS[Mock CVS :8102]
        MockOptum[Mock Optum :8103]
        MockCRM[Mock CRM :8104]
        UI[Pharmacist UI :3000]
    end

    SharedVol[Shared Volume: /data] --> Intake
    SharedVol --> Validation
    SharedVol --> Patient
    SharedVol --> Eligibility
    SharedVol --> PA
    SharedVol --> Review
    SharedVol --> Shipping
    SharedVol --> Coordinator
    SharedVol --> Audit
    SharedVol --> Rules
```

All services mount a shared `data/` volume. Each service only accesses its own subdirectory.

---

## 15. Open Questions for Stakeholder Approval

| # | Question | Options | Recommendation |
|---|----------|---------|----------------|
| 1 | Pipeline orchestration model | (A) Sync HTTP-chained with checkpoints (B) Event-driven with lightweight pub/sub | **(A)** for simplicity at current volume; revisit at >1,000/hr |
| 2 | Monorepo layout | Single repo with `services/` + `libs/` | **Yes** — simplifies shared schemas and local dev |
| 3 | Pharmacist UI technology | (A) React SPA (B) FastAPI + Jinja2 server-rendered | Defer to implementation phase unless preference stated |
| 4 | PA auto-approval in mocks | Should mock PA always auto-approve after delay, or require manual trigger? | Recommend auto-approve with configurable delay for demo flow |
| 5 | Duplicate prescription handling | Reject duplicate or flag for pharmacist review? | Recommend flag for pharmacist review (safer) |
| 6 | Patient insurance data source | Provided in prescription JSON or separate insurance lookup? | Recommend included in prescription JSON for MVP |
| 7 | Shipping address source | From prescription, patient profile, or separate lookup? | Recommend patient profile with override from prescription |

---

## 16. Out of Scope (Future Phases)

The following are explicitly **not** part of this architecture approval:

- JSON rule definitions (prescription validation rules, PA rules) — requires separate stakeholder confirmation
- Implementation plan and sprint breakdown
- Testing strategy (unit, integration, performance, security)
- CI/CD pipeline configuration
- Production deployment (Kubernetes, cloud infra)
- Real PBM/CRM integration credentials and contracts
- HIPAA compliance certification

---

## 17. Appendix: API Summary

| Service | Base Path | Key Endpoints |
|---------|-----------|---------------|
| Intake | `/v1/prescriptions` | POST, GET/{id}, GET |
| Rules Engine | `/v1/rules` | POST /evaluate, GET /{rule_set_id} |
| Validation | `/v1/validation` | POST /validate, GET /{id}/result |
| Patient | `/v1/patients` | POST /find-or-create, GET /{id}, GET |
| Eligibility | `/v1/eligibility` | POST /verify, GET /{id}/result |
| Prior Auth | `/v1/prior-auth` | POST /evaluate, GET /{id}, POST /{id}/approve |
| Review | `/v1/review` | GET /queue, GET /{id}, POST /{id}/approve, POST /{id}/reject |
| Shipping | `/v1/shipping` | POST /create-label, POST /handoff, GET /{id} |
| Coordinator | `/v1/pipeline` | POST /start, GET /{id}/status, POST /{id}/resume, POST /{id}/retry |
| Audit | `/v1/audit` | POST /log, GET /{id} |

All services expose `GET /health` and `GET /ready` (readiness includes dependency checks).

---

*End of Architecture Document v1.0 (Draft)*
