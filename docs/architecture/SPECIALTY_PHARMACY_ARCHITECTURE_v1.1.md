# Speciality Pharmacy Prescription Processing System
## Architecture & High-Level Design (Stage 1)

**Version:** 1.3 (Phase 9 MCP layer)  
**Date:** 2026-08-01  
**Status:** Approved — v1.2 baseline approved; v1.3 adds Phase 9 MCP agent layer  
**Prior version:** [v1.0](SPECIALTY_PHARMACY_ARCHITECTURE.md)  
**Review artifacts:** [Architecture Review](reviews/ARCHITECTURE_REVIEW.md) | [Security Review](reviews/SECURITY_REVIEW.md) | [Changelog](ARCHITECTURE_CHANGELOG.md)

---

## 1. Executive Summary

This document defines the architecture for a **speciality pharmacy prescription processing system** modeled after workflows used by organizations such as Accredo. The system accepts prescriptions from providers, validates authenticity, manages patient profiles, verifies insurance coverage via PBM services, evaluates prior authorization requirements, routes prescriptions through pharmacist human-in-the-loop (HITL) review, and hands off approved orders to a CRM module for shipping and tracking.

**v1.1 incorporates findings from independent architecture and security reviews.** Key additions: outbox pattern for crash recovery, idempotency keys on external calls, HITL concurrency control, improved PBM aggregation, Rules Engine as in-process library, hardened intake, HMAC-signed audit trail, and fail-closed security policy.

**v1.2 (stakeholder-approved change):** Observability elevated to a **critical non-functional requirement** — structured logging, distributed tracing, metrics, and operational dashboards are mandatory across all services (see §11).

### Success Criteria (Stage 1 scope boundary)
End-to-end flow: **prescription intake → validation → patient resolution → coverage/PA → pharmacist approval → CRM handoff**, at **~100 prescriptions/hour** (~1.6/min), with no traditional database — all persistent state stored as **JSON files on disk**.

### Confirmed Design Decisions

| Decision | Choice |
|----------|--------|
| Backend stack | Python + FastAPI |
| Intake | Dual-mode: watched folder + REST API |
| External systems (PBMs, CRM) | Realistic mock services with simulated latency |
| Pharmacist HITL | Web UI backed by REST APIs |
| Storage | JSON files only (no database) — **hard stakeholder constraint** |
| Observability | **Critical NFR** — structured logging, tracing, metrics, dashboards (§11) |
| Independent review | GPT subagent for architecture + security (completed) |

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
4. **Deterministic rules** — Prescription validation and prior authorization decisions are driven by externalized JSON rule definitions evaluated by a shared **in-process Rules Engine library**.
5. **Checkpointed orchestration with outbox** — Pipeline state and step intents are persisted before external calls; enables crash recovery and idempotent retries.
6. **Audit by default** — Every state transition produces an HMAC-signed, append-only audit record.
7. **Fail closed** — Validation failures, coverage denials, pharmacist rejections, and auth/audit/integrity failures halt the pipeline; no silent bypass.
8. **Idempotent external integrations** — All PBM, CRM, and shipping calls carry idempotency keys to prevent duplicate side effects.
9. **Observable by default** — Every service emits structured logs, trace spans, and metrics from day one; no service ships without instrumentation (§11).

---

## 4. Component Architecture

### 4.1 Component Overview

| # | Component | Port (dev) | Responsibility |
|---|-----------|------------|----------------|
| 1 | Prescription Intake Service | 8001 | Folder watcher + POST API; normalize, quarantine, persist incoming Rx |
| 2 | Rules Engine Service | 8002 | Rule set management API; evaluation via shared library |
| 3 | Prescription Validation Service | 8003 | Deterministic authenticity/completeness checks |
| 4 | Patient Service | 8004 | Patient lookup, match, and create |
| 5 | Eligibility & PBM Orchestrator | 8005 | Fan-out to PBM adapters; aggregate coverage |
| 6 | Prior Authorization Service | 8006 | PA case workflow and status tracking |
| 7 | Pharmacist Review Service (HITL) | 8007 | Versioned review queue, approve/reject with concurrency control |
| 8 | Shipping & CRM Handoff Service | 8008 | Idempotent label generation + CRM order submission |
| 9 | Pipeline Coordinator | 8009 | Orchestrates workflow with outbox pattern and reconciliation |
| 10 | Audit Service | 8010 | HMAC-signed append-only audit log |
| — | Pharmacist Web UI | 3000 | SPA consuming Review Service APIs |
| — | Mock PBM Services | 8101–8103 | Express Scripts, CVS, Optum simulators |
| — | Mock CRM Service | 8104 | Order intake simulator |
| 11 | Pharmacy MCP Server | 8011 | Agent-facing MCP facade over REST APIs (Phase 9) |

### 4.2 Shared Libraries (not standalone services)

| Library | Location | Purpose |
|---------|----------|---------|
| Rules Engine | `libs/rules_engine/` | In-process deterministic rule evaluation |
| JSON Repository | `libs/json_repository/` | Atomic file CRUD with locking and versioning |
| Schemas | `libs/schemas/` | Shared Pydantic models |
| Auth | `libs/auth/` | JWT validation, API key checks, correlation ID middleware |
| Outbox | `libs/outbox/` | Write-ahead intent pattern for external calls |
| Observability | `libs/observability/` | Structured logging, OpenTelemetry tracing, Prometheus metrics |

### 4.3 Component Diagram

```mermaid
flowchart LR
    Provider[Provider] -->|drop file| IntakeFolder[Watched Folder]
    Provider -->|POST| IntakeAPI[Intake API]
    IntakeFolder --> Intake[Intake Service]
    IntakeAPI --> Intake
    Intake -->|quarantine| Intake
    Intake --> Coordinator[Pipeline Coordinator]
    Coordinator --> Validation[Validation Service]
    Validation --> RulesLib[Rules Engine Library]
    Coordinator --> Patient[Patient Service]
    Coordinator --> Eligibility[Eligibility Orchestrator]
    Eligibility --> ESI["Mock Express Scripts"]
    Eligibility --> CVS["Mock CVS Caremark"]
    Eligibility --> Optum["Mock Optum Rx"]
    Coordinator --> PA[Prior Auth Service]
    PA --> RulesLib
    Coordinator --> Review[Pharmacist Review Service]
    Review --> ReviewUI[Pharmacist Web UI]
    Coordinator --> Shipping[Shipping and CRM Handoff]
    Shipping --> CRM["Mock CRM"]
    Coordinator --> Audit[Audit Service]
    RulesService[Rules Engine Service] -->|manage rules| RulesLib
```

---

## 5. Component Specifications

### 5.1 Prescription Intake Service

**Purpose:** Accept prescriptions from providers via two channels, quarantine untrusted input, normalize into internal schema.

**Intake channels:**
1. **Filesystem watcher** — Intake Service **exclusively owns** `data/intake/`. Monitors `incoming/` using `watchdog`. On new file:
   - Validate filename (no path traversal, `.json` only, max 1MB)
   - **Do not follow symlinks**
   - Move atomically to `quarantine/{filename}` for schema validation
   - On pass: normalize, assign `prescription_id`, move source to `processed/`
   - On fail: move to `failed/` with error reason file
2. **REST API** — `POST /v1/prescriptions` with `X-API-Key` authentication.

Both channels invoke the same normalization pipeline. Duplicate detection via `external_reference_id` + provider API key (idempotent re-submission returns existing prescription).

**Minimum prescription attributes:** *(unchanged from v1.0 — see v1.0 §5.1)*

Additional v1.1 fields in normalized output:
```json
{
  "prescription_id": "uuid",
  "version": 1,
  "status": "RECEIVED",
  "received_at": "ISO-8601",
  "received_via": "api|folder",
  "idempotency_key": "hash of provider_id + external_reference_id",
  "correlation_id": "uuid"
}
```

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/prescriptions` | Submit prescription (idempotent) |
| GET | `/v1/prescriptions/{id}` | Retrieve by ID |
| GET | `/v1/prescriptions` | List (filter by status) |
| GET | `/health` | Health check |
| GET | `/ready` | Readiness (folder writable, coordinator reachable) |

**Storage:** `data/prescriptions/{prescription_id}.json`

---

### 5.2 Rules Engine

**Purpose:** Deterministic evaluation of JSON-defined rules. **v1.1 change:** evaluation is an **in-process library** (`libs/rules_engine/`); the Rules Engine Service (8002) manages rule set CRUD and deployment only.

**Why library, not remote service for evaluation:**
- Eliminates network latency/availability dependency for synchronous validation and PA steps
- Ensures deterministic, versioned evaluation (rule set version stamped on every result)
- Service retains rule authoring, approval, and hot-reload capabilities

**Rule definition format:** *(conceptual — actual rules require stakeholder approval in later phase)*

**Supported operators:** `exists`, `equals`, `not_equals`, `matches_regex`, `in_list`, `greater_than`, `less_than`, `and`, `or`, `not`.

**Key APIs (Rules Engine Service — management only):**

| Method | Path | Description |
|--------|------|-------------|
| GET | `/v1/rules/{rule_set_id}` | Retrieve rule set |
| PUT | `/v1/rules/{rule_set_id}` | Update rule set (admin only) |
| GET | `/v1/rules/{rule_set_id}/versions` | List rule set versions |
| GET | `/health` | Health check |

**Library API (in-process):**
```python
from libs.rules_engine import evaluate

result = evaluate(
    rule_set_id="prescription_validation_v1",
    rule_set_version="1.2.0",
    context=prescription_dict
)
# Returns: { "passed": bool, "violations": [...], "rules_evaluated": int, "rule_set_version": str }
```

**Storage:** `data/rules/{rule_set_id}/v{version}.json`

---

### 5.3 Prescription Validation Service

**Purpose:** Validate prescription authenticity and completeness using the in-process Rules Engine library.

**Validation categories:** Completeness, format (NPI Luhn, DEA, NDC), clinical sanity, temporal, duplicate detection.

**v1.1 addition — duplicate handling:** Duplicates are **flagged** (not auto-rejected) with a `DUPLICATE_SUSPECTED` warning attached to the validation result. Pipeline proceeds but pharmacist review queue shows the flag prominently.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/validation/validate` | Validate prescription (idempotent per prescription_id + version) |
| GET | `/v1/validation/{prescription_id}/result` | Get validation result |
| GET | `/health` | Health check |

**Outcomes:** `VALID`, `VALID_WITH_WARNINGS`, `REJECTED`

---

### 5.4 Patient Service

**Purpose:** Find or create patient profiles.

**Matching logic:**
- Primary: normalized `last_name` + `date_of_birth` + `sex`
- Tiebreaker: `first_name` fuzzy match (Levenshtein ≤ 2)
- Multiple matches with no clear winner → create with `MATCH_CONFLICT` flag for pharmacist review

**Entity write authority:** Patient Service is the **sole writer** of `data/patients/`.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/patients/find-or-create` | Match or create (idempotent) |
| GET | `/v1/patients/{patient_id}` | Retrieve profile |
| GET | `/v1/patients` | Search |
| GET | `/health` | Health check |

**Patient record includes:** `patient_id`, demographics, `insurance` (from prescription JSON for MVP), `shipping_address`, `version`, timestamps.

---

### 5.5 Eligibility & PBM Orchestrator

**Purpose:** Verify patient insurance coverage via PBM adapters.

**v1.1 — improved aggregation (replaces "first COVERED wins"):**

1. Determine target PBMs from `insurance.payer_id` mapping; query all if unknown.
2. Fan out async calls with 5s timeout per PBM; retain **all** responses.
3. Apply **deterministic payer-selection rules:**
   - If patient's `payer_id` maps to a PBM and that PBM returns `COVERED` → select it
   - Else if exactly one PBM returns `COVERED` → select it
   - Else if multiple PBMs return `COVERED` → status `COVERAGE_CONFLICT`, route to pharmacist review with all responses attached
   - Else if all `NOT_COVERED` or timeout → `NOT_COVERED`
   - Else if any `PENDING` → `PENDING`, schedule reconciliation

**Idempotency:** Each eligibility check carries `idempotency_key = hash(prescription_id + patient_id + drug.ndc)`.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/eligibility/verify` | Verify coverage (idempotent) |
| GET | `/v1/eligibility/{prescription_id}/result` | Get result with all PBM responses |
| POST | `/v1/eligibility/{prescription_id}/reconcile` | Re-query PBMs for PENDING/UNKNOWN |
| GET | `/health` | Health check |

---

### 5.6 Prior Authorization Service

**Purpose:** Evaluate and track prior authorization as a **persistent case workflow** (v1.1 expansion).

**PA Case states:**
```
NOT_REQUIRED → (done)
REQUIRED → PENDING → APPROVED | DENIED
REQUIRED → PENDING → EXPIRED (configurable timeout)
```

**Decision logic:**
1. Evaluate drug-keyed PA rules via in-process Rules Engine
2. Cross-reference PBM `prior_auth_required` flag
3. If either indicates PA required → create PA case with status `PENDING`
4. Mock: auto-approve after configurable delay (default 30s) for demo flow
5. Store PA case with payer reference, drug, documentation requirements, and decision audit trail

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/prior-auth/evaluate` | Evaluate and create PA case if needed |
| GET | `/v1/prior-auth/{prescription_id}` | Get PA case status |
| POST | `/v1/prior-auth/{prescription_id}/approve` | Manual approval (admin) |
| POST | `/v1/prior-auth/{prescription_id}/deny` | Manual denial (admin) |
| GET | `/health` | Health check |

---

### 5.7 Pharmacist Review Service (HITL)

**Purpose:** Final pharmacist gate before shipping, with **concurrency-safe approve/reject** (v1.1).

**Review task schema:**
```json
{
  "prescription_id": "uuid",
  "review_task_id": "uuid",
  "version": 3,
  "status": "PENDING|APPROVED|REJECTED",
  "assigned_to": "pharmacist_id (optional)",
  "evidence_snapshot": {
    "prescription_version": 1,
    "validation_result": "...",
    "eligibility_result": "...",
    "pa_status": "...",
    "warnings": ["DUPLICATE_SUSPECTED", "COVERAGE_CONFLICT"]
  },
  "decision": {
    "action": "APPROVE|REJECT",
    "pharmacist_id": "uuid",
    "notes": "string",
    "decided_at": "ISO-8601",
    "viewed_evidence_version": 3
  }
}
```

**Concurrency control:**
- Approve/reject requires `If-Match: {version}` header (compare-and-swap)
- Returns `409 Conflict` if version mismatch (stale UI)
- Server validates prescription is still in `PENDING_REVIEW` workflow state
- Decision logged to Audit Service with evidence snapshot version

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| GET | `/v1/review/queue` | Queue summary (minimum necessary PHI) |
| GET | `/v1/review/{prescription_id}` | Full review context |
| POST | `/v1/review/{prescription_id}/approve` | Approve (requires If-Match, pharmacist JWT) |
| POST | `/v1/review/{prescription_id}/reject` | Reject with reason |
| GET | `/health` | Health check |

**Authentication:** Pharmacist JWT with `role: pharmacist`, short TTL (15 min), refresh token support. CSRF token required for POST from Web UI.

---

### 5.8 Shipping & CRM Handoff Service

**Purpose:** Generate shipping label and submit to CRM with **exactly-once semantics** (v1.1).

**Shipping command ledger** (`data/shipping/commands/{prescription_id}.json`):
```json
{
  "command_id": "uuid",
  "prescription_id": "uuid",
  "idempotency_key": "hash(prescription_id + 'ship')",
  "status": "PENDING|SENT|CONFIRMED|UNKNOWN",
  "external_correlation_id": "uuid sent to CRM",
  "label": { "tracking_number": "...", "carrier": "..." },
  "crm_response": { "order_id": "...", "status": "..." },
  "attempts": 0,
  "last_attempt_at": "ISO-8601"
}
```

**Flow:**
1. Write command with status `PENDING` (outbox)
2. Generate label
3. POST to CRM with `Idempotency-Key` header
4. On success → `CONFIRMED`; on timeout → `UNKNOWN` (do NOT retry blindly)
5. Reconciliation: `POST /v1/shipping/{id}/reconcile` queries CRM by correlation ID before retry

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/shipping/handoff` | Full handoff (idempotent) |
| GET | `/v1/shipping/{prescription_id}` | Get shipping status |
| POST | `/v1/shipping/{prescription_id}/reconcile` | Reconcile UNKNOWN status |
| GET | `/health` | Health check |

---

### 5.9 Pipeline Coordinator

**Purpose:** Orchestrate end-to-end workflow with outbox pattern, idempotency, and reconciliation.

**Orchestration model:** Synchronous HTTP-chained with checkpointed state and outbox intents. Each step:
1. Read workflow checkpoint
2. Verify step not already completed (idempotent)
3. Write outbox intent JSON
4. Execute step via service API
5. Update checkpoint + mark outbox completed
6. Log to Audit Service

**Pipeline steps:**
```
RECEIVED → VALIDATING → VALIDATED → PATIENT_RESOLVED →
ELIGIBILITY_CHECK → PA_EVALUATED → PENDING_REVIEW → [WAITING] →
PHARMACIST_APPROVED → SHIPPING → SHIPPED
```

**Terminal/failure states:**
```
REJECTED | NOT_COVERED | PA_DENIED | PHARMACIST_REJECTED |
FAILED | UNKNOWN_OUTCOME
```

**Error taxonomy (v1.1):**

| Category | Retry? | Example |
|----------|--------|---------|
| `RETRYABLE` | Yes (max 3, exponential backoff) | HTTP 503, timeout |
| `NON_RETRYABLE` | No | Validation reject, not covered |
| `UNKNOWN_OUTCOME` | Reconcile first | CRM timeout after POST |
| `BUSINESS_REJECTION` | No | PA denied |
| `MANUAL_INTERVENTION` | No | Coverage conflict → pharmacist |

**Workflow checkpoint schema (v1.1):**
```json
{
  "prescription_id": "uuid",
  "workflow_id": "uuid",
  "current_step": "ELIGIBILITY_CHECK",
  "status": "IN_PROGRESS|WAITING|COMPLETED|FAILED|REJECTED|UNKNOWN_OUTCOME",
  "version": 5,
  "correlation_id": "uuid",
  "steps_completed": ["RECEIVED", "VALIDATING", "VALIDATED", "PATIENT_RESOLVED"],
  "outbox": [
    { "step": "ELIGIBILITY_CHECK", "status": "COMPLETED", "idempotency_key": "...", "completed_at": "..." }
  ],
  "retry_count": 0,
  "last_updated": "ISO-8601",
  "context": {
    "patient_id": "uuid",
    "validation_result": "VALID",
    "warnings": []
  }
}
```

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/pipeline/start` | Start pipeline (idempotent) |
| GET | `/v1/pipeline/{prescription_id}/status` | Current status |
| POST | `/v1/pipeline/{prescription_id}/resume` | Resume after HITL approval |
| POST | `/v1/pipeline/{prescription_id}/retry` | Retry failed step |
| POST | `/v1/pipeline/{prescription_id}/reconcile` | Reconcile UNKNOWN_OUTCOME |
| GET | `/v1/pipeline/stuck` | List workflows stuck > threshold (ops) |
| GET | `/health` | Health check |

**Multi-instance safety:** Workflow file lease via `fcntl.flock` on `{prescription_id}.lock` with 60s TTL; fencing token (monotonic version) prevents stale worker writes.

---

### 5.10 Audit Service

**Purpose:** Immutable, HMAC-signed audit trail (v1.1 upgrade).

**Audit entry schema:**
```json
{
  "sequence": 42,
  "timestamp": "ISO-8601",
  "prescription_id": "uuid",
  "correlation_id": "uuid",
  "event": "VALIDATION_COMPLETED",
  "actor": "system|pharmacist:{id}|provider:{id}",
  "details": { "result": "VALID", "rule_set_version": "1.2.0" },
  "previous_status": "VALIDATING",
  "new_status": "VALIDATED",
  "previous_hash": "sha256 of entry N-1",
  "entry_hash": "sha256 of this entry contents",
  "hmac": "HMAC-SHA256(entry_hash, audit_signing_key)"
}
```

**HMAC signing key** stored outside Audit Service (environment variable / secrets manager reference). Verification endpoint for integrity checks.

**Key APIs:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/audit/log` | Append entry (internal services only) |
| GET | `/v1/audit/{prescription_id}` | Retrieve trail |
| GET | `/v1/audit/{prescription_id}/verify` | Verify hash chain + HMAC integrity |
| GET | `/health` | Health check |

**No update or delete endpoints exist.**

---

## 6. End-to-End Sequence

*(Same flow as v1.0 with additions: quarantine on intake, idempotency keys on external calls, If-Match on pharmacist approve, outbox writes before shipping, HMAC audit on every transition.)*

```mermaid
sequenceDiagram
    participant Prov as Provider
    participant Intake as Intake Service
    participant Coord as Pipeline Coordinator
    participant Val as Validation
    participant Pat as Patient Service
    participant Elig as Eligibility Orchestrator
    participant PA as Prior Auth
    participant Rev as Pharmacist Review
    participant UI as Pharmacist Web UI
    participant Ship as Shipping/CRM
    participant Audit as Audit Service

    Prov->>Intake: POST /v1/prescriptions
    Intake->>Intake: Quarantine + validate schema
    Intake->>Coord: POST /v1/pipeline/start
    Coord->>Audit: Log RECEIVED (HMAC signed)

    Coord->>Val: POST /v1/validation/validate
    Val-->>Coord: VALID
    Coord->>Audit: Log VALIDATION_COMPLETED

    Coord->>Pat: POST /v1/patients/find-or-create
    Pat-->>Coord: patient_id

    Coord->>Elig: POST /v1/eligibility/verify (idempotency key)
    Elig-->>Coord: COVERED

    Coord->>PA: POST /v1/prior-auth/evaluate
    PA-->>Coord: NOT_REQUIRED

    Coord->>Rev: Enqueue PENDING_REVIEW (version=1)
    UI->>Rev: GET /v1/review/queue
    UI->>Rev: POST approve (If-Match: 1)
    Rev->>Coord: POST /v1/pipeline/resume

    Coord->>Ship: POST /v1/shipping/handoff (outbox + idempotency key)
    Ship-->>Coord: CONFIRMED + tracking#
    Coord->>Audit: Log SHIPPED
```

---

## 7. Prescription State Machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> VALIDATED: pass
    VALIDATING --> REJECTED: fail
    VALIDATED --> PATIENT_RESOLVED
    PATIENT_RESOLVED --> ELIGIBILITY_CHECK
    ELIGIBILITY_CHECK --> NOT_COVERED: no coverage
    ELIGIBILITY_CHECK --> COVERAGE_CONFLICT: multiple covered
    ELIGIBILITY_CHECK --> PA_EVALUATED: covered
    COVERAGE_CONFLICT --> PENDING_REVIEW: pharmacist resolves
    PA_EVALUATED --> PA_DENIED: denied
    PA_EVALUATED --> PENDING_REVIEW: approved or not required
    PENDING_REVIEW --> WAITING: queued for pharmacist
    WAITING --> PHARMACIST_REJECTED: rejected
    WAITING --> PHARMACIST_APPROVED: approved
    PHARMACIST_APPROVED --> SHIPPING
    SHIPPING --> SHIPPED: confirmed
    SHIPPING --> UNKNOWN_OUTCOME: timeout
    UNKNOWN_OUTCOME --> SHIPPED: reconciled
    SHIPPED --> [*]
```

---

## 8. Data Architecture

### 8.1 Directory Layout

```
data/
├── intake/                  # Intake Service ONLY
│   ├── incoming/
│   ├── quarantine/
│   ├── processed/
│   └── failed/
├── prescriptions/           # Intake Service
├── validation/              # Validation Service
├── patients/                # Patient Service
├── eligibility/             # Eligibility Orchestrator
├── prior_auth/              # Prior Auth Service
├── reviews/                 # Pharmacist Review Service
├── shipping/
│   └── commands/            # Shipping command ledger
├── workflow/                # Pipeline Coordinator
├── audit/                   # Audit Service
└── rules/                   # Rules Engine Service
    └── {rule_set_id}/
        └── v{version}.json
```

### 8.2 Data Ownership Rules

- Each service **exclusively owns** its directory — enforced by Docker user/volume isolation.
- Cross-service data access is **only via REST APIs**.
- No service reads another service's JSON files directly.

### 8.3 Concurrency & Consistency

1. **Atomic writes** — temp file + `os.rename()`
2. **Per-record file locks** — `filelock` library, 30s timeout
3. **Optimistic concurrency** — `version` field on every record; updates require matching version
4. **Idempotent operations** — pipeline steps check current state before acting
5. **Workflow leases** — prevent concurrent coordinator instances from processing same prescription

### 8.4 Repository Pattern

*(Unchanged from v1.0 — see v1.0 §8.4)*

### 8.5 Outbox Pattern

For any step with external side effects (PBM call, CRM POST, shipping label):

```
1. Write outbox intent: { step, idempotency_key, status: PENDING }
2. Execute external call
3. On success: outbox status → COMPLETED
4. On timeout: outbox status → UNKNOWN (do not retry)
5. On retryable error: outbox status → FAILED, increment retry_count
6. Reconciliation job queries external system by correlation ID
```

Implemented in `libs/outbox/` and used by Coordinator, Eligibility, and Shipping services.

### 8.6 Entity Write Authority

| Entity | Sole Writer | Readers (via API) |
|--------|-------------|-------------------|
| Prescription (intake artifact) | Intake Service | All downstream via API |
| Validation result | Validation Service | Coordinator, Review |
| Patient profile | Patient Service | Coordinator, Eligibility, Review, Shipping |
| Eligibility result | Eligibility Orchestrator | Coordinator, Review, PA |
| PA case | Prior Auth Service | Coordinator, Review |
| Review task | Review Service | Coordinator, UI |
| Shipping command | Shipping Service | Coordinator |
| Workflow checkpoint | Coordinator | Coordinator only |
| Audit entry | Audit Service | All (read-only) |
| Rule set | Rules Engine Service | Validation, PA (via library) |

### 8.7 PHI Storage & Encryption

**MVP/demo:** JSON files with restricted filesystem permissions (0600), per-service Docker user.

**Production PHI (future — architecture slot reserved):**
- Field-level encryption for `patient.*`, `prescriber.*` using envelope encryption
- KMS key reference in config, not in code
- Encrypted backups with separate key
- See [Security Review](reviews/SECURITY_REVIEW.md) for full requirements

---

## 9. Integration Patterns

### 9.1 Inter-Service Communication

| Pattern | Usage |
|---------|-------|
| Sync REST (HTTP) | Pipeline steps, service queries |
| Fan-out/Fan-in | PBM eligibility checks |
| Callback/Resume | Pharmacist approval → pipeline resume |
| Outbox | External calls with side effects |
| Correlation ID | `X-Correlation-ID` header propagated on every call |

### 9.2 External System Integration

*(Unchanged from v1.0 with idempotency key addition on all adapter calls)*

### 9.3 Service Discovery

*(Unchanged from v1.0)*

### 9.4 Error Handling Standard

All services return errors in a consistent format:
```json
{
  "error_code": "VALIDATION_FAILED",
  "error_category": "NON_RETRYABLE",
  "message": "Human-readable description",
  "correlation_id": "uuid",
  "details": {}
}
```

---

## 10. Scalability & Performance

### 10.1 Volume Targets

| Metric | Target |
|--------|--------|
| Sustained throughput | 100 Rx/hour (~1.67/min) |
| Peak burst (2x) | 200 Rx/hour (~3.3/min) |
| In-flight concurrent pipelines | ~10 |
| End-to-end latency (excl. HITL) | < 5s (p95) |
| PBM call timeout | 5s per adapter |
| Pharmacist review SLA | TBD (stakeholder input) |

### 10.2 Scaling Strategy

*(Unchanged from v1.0 — adequate at target volume)*

### 10.3 Migration Triggers

| Trigger | Action |
|---------|--------|
| > 1,000 Rx/hour sustained | Introduce message broker; event-driven orchestration |
| Production PHI deployment | Field-level encryption, mTLS, MFA, KMS |
| > 10,000 patient records | Index service or migrate Patient Service to database |
| Multi-region deployment | Replace JSON files with replicated datastore |

---

## 11. Observability (Critical NFR)

Observability is a **mandatory, critical non-functional requirement** for this system. Every microservice, mock external, and the Pipeline Coordinator must be fully instrumented before it is considered complete. Observability supports operational readiness at 100 Rx/hour, pharmacist queue management, pipeline debugging, and performance/security testing.

### 11.1 Observability Pillars

| Pillar | Technology (MVP) | Purpose |
|--------|------------------|---------|
| **Structured Logging** | Python `structlog` → JSON stdout | Searchable, machine-parseable event records |
| **Distributed Tracing** | OpenTelemetry SDK → OTLP exporter | End-to-end request flow across all services |
| **Metrics** | Prometheus client → `/metrics` endpoint | Throughput, latency, error rates, queue depth |
| **Health & Readiness** | `/health`, `/ready` endpoints | Liveness and dependency checks (already specified) |
| **Dashboards** | Grafana (docker-compose) | Operational visibility for ops and pharmacists |
| **Alerting** | Prometheus Alertmanager rules | Proactive notification on SLO breaches |

### 11.2 Shared Observability Library

All services import `libs/observability/` which provides:

```python
from libs.observability import (
    configure_logging,      # structlog JSON config, PHI-safe field filter
    configure_tracing,      # OpenTelemetry tracer provider + OTLP
    configure_metrics,      # Prometheus registry + standard counters/histograms
    CorrelationIdMiddleware, # FastAPI middleware: extract/propagate X-Correlation-ID
    TracingMiddleware,       # Auto-span per HTTP request
    log_pipeline_event,      # Standard log helper for workflow transitions
)
```

**No service may implement ad-hoc logging or metrics** — all instrumentation goes through the shared library to ensure consistency.

### 11.3 Structured Logging Standard

**Format:** JSON lines to stdout (container-friendly; collected by Docker logging driver or Promtail/Loki in dev).

**Required fields on every log entry:**

| Field | Source | Example |
|-------|--------|---------|
| `timestamp` | Auto | `2026-08-01T18:30:00.123Z` |
| `level` | Auto | `INFO`, `WARN`, `ERROR` |
| `service` | Config | `validation-service` |
| `correlation_id` | Middleware | `uuid` |
| `prescription_id` | Context (when applicable) | `uuid` |
| `event` | Caller | `validation.completed` |
| `duration_ms` | Span/timer (when applicable) | `142` |

**PHI-safe logging rules (mandatory):**
- Log `prescription_id`, `patient_id`, `correlation_id` — never patient name, DOB, drug details, or prescriber info
- Error logs include `error_code` and `error_category`, not raw exception payloads that may contain PHI
- Intake quarantine failures log filename hash, not file contents

**Standard pipeline events (must be logged):**

```
prescription.received
prescription.validation.started | .completed | .rejected
prescription.patient.resolved
prescription.eligibility.started | .completed | .not_covered | .conflict
prescription.prior_auth.evaluated
prescription.review.enqueued | .approved | .rejected
prescription.shipping.started | .completed | .unknown_outcome
prescription.pipeline.completed | .failed | .stuck
```

### 11.4 Distributed Tracing

**Standard:** OpenTelemetry (OTel) with W3C Trace Context propagation.

**Trace propagation:**
- `X-Correlation-ID` header on every inter-service HTTP call (business correlation)
- `traceparent` / `tracestate` headers for OTel span propagation (technical tracing)
- Pipeline Coordinator creates root span per prescription; each downstream service creates child spans

**Required spans:**

| Span Name | Service | Attributes |
|-----------|---------|------------|
| `pipeline.process` | Coordinator | `prescription_id`, `workflow_id` |
| `pipeline.step.{step_name}` | Coordinator | `step`, `status`, `retry_count` |
| `validation.evaluate` | Validation | `rule_set_version`, `result` |
| `eligibility.verify` | Eligibility | `payer_count`, `result` |
| `eligibility.pbm.{payer}` | Eligibility | `payer`, `status`, `latency_ms` |
| `prior_auth.evaluate` | Prior Auth | `pa_required`, `status` |
| `review.approve` / `review.reject` | Review | `pharmacist_id`, `version` |
| `shipping.handoff` | Shipping | `idempotency_key`, `crm_status` |

**Dev deployment:** OTel Collector + Jaeger UI in docker-compose for trace visualization.

### 11.5 Metrics

**Export:** Prometheus-format metrics at `GET /metrics` on every service.

**Standard metrics (all services):**

| Metric | Type | Labels |
|--------|------|--------|
| `http_requests_total` | Counter | `service`, `method`, `path`, `status_code` |
| `http_request_duration_seconds` | Histogram | `service`, `method`, `path` |
| `http_requests_in_flight` | Gauge | `service` |

**Pipeline-specific metrics (Coordinator):**

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `pipeline_prescriptions_total` | Counter | `status` (completed, rejected, failed) | Throughput |
| `pipeline_step_duration_seconds` | Histogram | `step` | Per-step latency |
| `pipeline_step_errors_total` | Counter | `step`, `error_category` | Failure tracking |
| `pipeline_in_flight` | Gauge | — | Concurrent pipelines |
| `pipeline_stuck_total` | Gauge | — | Workflows stuck > threshold |
| `pipeline_hitl_wait_seconds` | Histogram | — | Time waiting for pharmacist |

**Domain-specific metrics:**

| Metric | Service | Labels |
|--------|---------|--------|
| `validation_results_total` | Validation | `result` (valid, rejected, warnings) |
| `eligibility_checks_total` | Eligibility | `payer`, `status` |
| `prior_auth_cases_total` | Prior Auth | `status` |
| `review_queue_depth` | Review | — |
| `review_decisions_total` | Review | `action` (approve, reject) |
| `shipping_handoffs_total` | Shipping | `status` (confirmed, unknown) |
| `audit_entries_total` | Audit | `event` |
| `intake_files_total` | Intake | `channel` (api, folder), `result` |

### 11.6 Dashboards

**Grafana dashboards (included in docker-compose for dev):**

1. **Pipeline Overview** — prescriptions/hour, in-flight count, completion rate, rejection breakdown, end-to-end latency percentiles
2. **Step Performance** — per-step latency heatmap, error rates, retry counts, stuck workflow count
3. **Pharmacist Queue** — queue depth over time, average wait time, approve/reject ratio, SLA breach count
4. **External Integrations** — PBM response times, timeout rate, CRM handoff success rate, unknown outcome count
5. **Service Health** — per-service request rate, error rate, p95 latency, readiness status

### 11.7 Alerting Rules

| Alert | Condition | Severity |
|-------|-----------|----------|
| PipelineStuck | `pipeline_stuck_total > 0` for 10 min | Warning |
| HighErrorRate | step error rate > 5% over 5 min | Critical |
| PharmacistQueueSLA | `review_queue_depth > 10` or wait p95 > SLA | Warning |
| ServiceDown | `/ready` failing for any service > 1 min | Critical |
| PBMTimeoutSpike | PBM timeout rate > 20% over 5 min | Warning |
| AuditIntegrityFailure | audit verification job fails | Critical |

SLA thresholds for pharmacist queue alerts are TBD (stakeholder input, §16).

### 11.8 Observability in Testing

Observability instrumentation is verified as part of the composable test strategy (Stage 4):

- **Unit tests:** log output contains required fields; no PHI in log messages
- **Integration tests:** trace context propagated across service boundaries; correlation ID present in all downstream logs
- **Performance tests:** metrics endpoints respond; pipeline throughput measurable via `pipeline_prescriptions_total`
- **Security tests:** log redaction verified; metrics endpoints not exposed publicly without auth

### 11.9 Dev Deployment (docker-compose additions)

```
observability/
├── otel-collector/config.yaml    # Receives OTLP, exports to Jaeger + Prometheus
├── prometheus/prometheus.yml     # Scrape all service /metrics endpoints
├── grafana/
│   ├── provisioning/             # Auto-configure datasources + dashboards
│   └── dashboards/               # JSON dashboard definitions (§11.6)
└── jaeger/                       # Trace UI (dev only)
```

All application services expose ports for `/metrics`. Traces exported via OTLP to collector on startup.

---

## 12. Repository Layout

```
specialty-pharmacy/
├── docker-compose.yml
├── pyproject.toml
├── README.md
├── config/
│   └── services.json
├── libs/
│   ├── schemas/
│   ├── rules_engine/
│   ├── json_repository/
│   ├── auth/
│   ├── outbox/
│   └── observability/       # Critical NFR — shared logging, tracing, metrics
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
│   └── pharmacist/
├── observability/           # Critical NFR — infra config
│   ├── otel-collector/
│   ├── prometheus/
│   └── grafana/
├── data/                    # Runtime data (gitignored)
└── tests/
    ├── unit/
    ├── integration/
    ├── performance/
    └── security/
```

---

## 13. Security Architecture (v1.1 — Revised)

### 13.1 Authentication & Authorization

| Actor | Mechanism | Scope | TTL |
|-------|-----------|-------|-----|
| Provider | API key (`X-API-Key`) | POST prescriptions | Long-lived, rotatable |
| Inter-service | Service JWT | All internal APIs | 5 min |
| Pharmacist | JWT (login → token) | Review queue, approve/reject | 15 min access, 8 hr refresh |
| Admin | JWT with `role: admin` | PA override, pipeline retry, rule management | 15 min |

**JWT claims required:** `iss`, `aud`, `sub`, `role`, `scope`, `exp`, `iat`

**Authorization:** RBAC enforced at API gateway/middleware. Pharmacist can only act on assigned/unassigned queue items. Admin actions logged and alerted.

### 13.2 PHI Protection

- JSON files: mode 0600, per-service OS user in Docker
- No PHI in application logs — structured logging with `prescription_id`, `correlation_id` only
- Audit entries contain IDs and status transitions, not raw PHI
- Review queue API returns minimum necessary fields; full PHI on detail view only
- Cache-Control: no-store on all PHI-bearing responses
- Field-level encryption architecture slot reserved (§8.7)

### 13.3 Input Validation & Intake Hardening

- Pydantic models on all API inputs with field-level allowlists
- Intake folder: Intake Service exclusive owner; no symlinks; 1MB max; JSON depth ≤ 10; string length limits
- Quarantine → validate → process workflow
- Idempotency via `external_reference_id`
- Rate limiting: 60 req/min per API key (intake), 120 req/min per pharmacist session

### 13.4 Audit Integrity

- HMAC-SHA256 signed entries with key external to Audit Service
- Hash chain links each entry to previous
- Verification endpoint: `GET /v1/audit/{id}/verify`
- Periodic integrity check job (every 15 min)
- No delete/update APIs

### 13.5 Network Security

- Development: HTTP acceptable (synthetic data only)
- Production: TLS 1.2+ at ingress, mTLS between services, HSTS
- Mock externals on internal Docker network only
- CORS restricted to pharmacist UI origin
- Fail startup if production config detects HTTP-only

### 13.6 API Security

- Rate limiting on all public endpoints
- Request body size limits (1MB default)
- Authentication failure throttling (lockout after 5 failures / 15 min)
- CSRF tokens for pharmacist UI POST requests
- Safe error responses (no stack traces, no PHI in error bodies)

### 13.7 Fail-Closed Policy

Pipeline **halts immediately** if:
- Authentication or authorization check fails
- Audit log write fails (step not marked complete)
- Audit integrity verification fails
- Workflow version conflict detected

---

## 14. Pharmacist Web UI

**Technology:** React SPA (recommended) — decision deferred to implementation unless stakeholder specifies otherwise.

**Pages:** Login, Review Queue (summary), Review Detail (full context + approve/reject), History

**Security:** JWT in HttpOnly cookie, CSRF token, auto-logout after 15 min idle, no PHI in browser localStorage

---

## 15. Deployment Architecture

**v1.1 Docker isolation changes:**
- Each service runs as non-root user (`appuser`)
- Each service mounts only its own `data/{service}/` subdirectory (not entire `/data`)
- Coordinator mounts `data/workflow/` only
- Intake Service mounts `data/intake/` + `data/prescriptions/`
- Read-only root filesystem where possible
- Internal Docker network; Intake API (8001), UI (3000), Grafana (3030), and Jaeger (16686) exposed externally in dev
- Observability stack (OTel Collector, Prometheus, Grafana, Jaeger) on internal network; Grafana/Jaeger exposed in dev only

---

## 16. Open Questions for Stakeholder Approval

| # | Question | Options | v1.1 Recommendation |
|---|----------|---------|---------------------|
| 1 | Pipeline orchestration | (A) Sync HTTP + outbox (B) Event-driven pub/sub | **(A)** for MVP; migrate at >1,000/hr |
| 2 | Monorepo layout | Single repo with services/ + libs/ | **Yes** |
| 3 | Pharmacist UI technology | (A) React SPA (B) FastAPI + Jinja2 | **(A) React SPA** unless preference stated |
| 4 | PA auto-approval in mocks | Auto-approve after delay vs manual trigger | **Auto-approve** (30s delay, configurable) |
| 5 | Duplicate prescription handling | Reject vs flag for review | **Flag for review** (safer) |
| 6 | Patient insurance data source | In prescription JSON vs separate lookup | **In prescription JSON** for MVP |
| 7 | Shipping address source | Prescription vs patient profile vs lookup | **Patient profile with prescription override** |
| 8 | "No database" permanence | Hard constraint vs learning exercise | **Needs stakeholder confirmation** |
| 9 | Production PHI target | Demo-only vs real PHI eventually | **Needs stakeholder confirmation** |
| 10 | Peak burst volume | 2x? 5x? 10x sustained? | **Needs stakeholder confirmation** |
| 11 | Pharmacist review SLA | Target time in queue before escalation | **Needs stakeholder confirmation** |
| 12 | PBM conflict resolution | Pharmacist decides vs automated priority rules | **Pharmacist review** (safer) |
| 13 | Regulatory scope | e-prescribing, DUR, controlled substances | **Needs stakeholder confirmation** |

---

## 17. Out of Scope (Future Phases)

- JSON rule definitions (prescription validation, PA rules) — **requires separate stakeholder confirmation**
- Implementation plan and sprint breakdown
- Testing strategy (unit, integration, performance, security)
- CI/CD pipeline configuration
- Production deployment (Kubernetes, cloud infra)
- Real PBM/CRM integration credentials
- HIPAA compliance certification
- Field-level encryption implementation (architecture reserved)

---

## 18. Appendix: API Summary

| Service | Base Path | Key Endpoints |
|---------|-----------|---------------|
| Intake | `/v1/prescriptions` | POST, GET/{id}, GET |
| Rules Engine | `/v1/rules` | GET/PUT /{rule_set_id}, GET /versions |
| Validation | `/v1/validation` | POST /validate, GET /{id}/result |
| Patient | `/v1/patients` | POST /find-or-create, GET /{id}, GET |
| Eligibility | `/v1/eligibility` | POST /verify, GET /{id}/result, POST /{id}/reconcile |
| Prior Auth | `/v1/prior-auth` | POST /evaluate, GET /{id}, POST /{id}/approve |
| Review | `/v1/review` | GET /queue, GET /{id}, POST /{id}/approve, POST /{id}/reject |
| Shipping | `/v1/shipping` | POST /handoff, GET /{id}, POST /{id}/reconcile |
| Coordinator | `/v1/pipeline` | POST /start, GET /{id}/status, POST /resume, POST /retry, POST /reconcile, GET /stuck |
| Audit | `/v1/audit` | POST /log, GET /{id}, GET /{id}/verify |
| MCP (Phase 9) | MCP stdio/SSE | Tools: get_prescription, get_pipeline_status, summarize_for_pharmacist; Resources: prescription://, rules:// |

All services expose `GET /health`, `GET /ready`, and `GET /metrics`.

---

## 19. MCP Agent Layer (Phase 9)

**Purpose:** Provide a **thin MCP facade** over the REST pipeline for conversational agents — a customer chatbot and a pharmacist copilot — without replacing deterministic processing.

### Design principles

1. **Pipeline first** — Phases 1–8 deliver the authoritative REST microservices; MCP is additive (Phase 9).
2. **Read-heavy, write-gated** — Agents read prescription context freely; side-effecting tools require role-scoped auth and audit logging.
3. **No LLM in rules** — Validation and PA decisions remain in-process JSON rules (`libs/rules_engine/`).
4. **HITL authority preserved** — Pharmacist approve/reject stays on Review Service REST/UI; copilot assists but cannot auto-approve.

### MCP server (port 8011)

| Category | Examples | Notes |
|----------|----------|-------|
| Read tools | `get_prescription`, `get_validation_result`, `get_pipeline_status`, `get_review_queue`, `search_audit` | No side effects |
| Copilot tools | `summarize_prescription`, `explain_rule_failures`, `draft_review_note` | Read-only assistance |
| Gated write tools | `escalate_to_pharmacist`, `request_reprocess` | Audit-logged, role-scoped |
| Resources | `prescription://{id}`, `rules://{rule_set_id}`, `pipeline://status/{id}` | Structured context for agents |

### Agent consumers

```mermaid
flowchart LR
    Chatbot[Customer Chatbot Agent] --> MCP[Pharmacy MCP Server]
    Copilot[Pharmacist Copilot Agent] --> MCP
    MCP -->|HTTP| Coordinator[Pipeline Coordinator]
    MCP --> Review[Review Service]
    MCP --> Audit[Audit Service]
    UI[Pharmacist Web UI] -->|approve/reject| Review
```

### PHI boundaries

- MCP tools return minimum necessary fields for the agent task.
- Conversation logs are out of scope for MVP; agents must not persist PHI outside the platform audit trail.
- Production deployment requires MCP auth (service token + agent role) aligned with §12 security policy.

---

*End of Architecture Document v1.3*
