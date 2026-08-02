# Implementation Plan — Stage 3 (Revised)
## Speciality Pharmacy Prescription Processing System

**Date:** 2026-08-01  
**Version:** 2.2 — Gated phase delivery + Phase 9 MCP + code readability standard  
**Status:** All phases (1–9) complete  
**Prerequisites:** Architecture v1.2 approved | Rules v1.0.0 approved

---

## 1. Objective

Build the prescription processing pipeline **one phase at a time**. Each phase is implemented, documented, tested, and **presented for your approval** before the next phase begins.

**Success statement (final phase):** Provider submits prescription → validation → coverage/PA → pharmacist approval → CRM handoff.

---

## 2. Gated Delivery Model

```mermaid
flowchart LR
    P1[Phase 1 Intake] -->|approve| P2[Phase 2 Validation]
    P2 -->|approve| P3[Phase 3 Patient]
    P3 -->|approve| P4[Phase 4 Audit and Rules]
    P4 -->|approve| P5[Phase 5 Eligibility and PA]
    P5 -->|approve| P6[Phase 6 Review and Shipping]
    P6 -->|approve| P7[Phase 7 Pipeline Coordinator]
    P7 -->|approve| P8[Phase 8 Pharmacist UI]
    P8 -->|approve| P9[Phase 9 MCP Agent Layer]
```

### Rules of engagement

1. **One phase at a time** — only the current phase is implemented; no skipping ahead.
2. **Document first, code second** — each phase begins with a phase document defining scope, APIs, tests, and success criteria.
3. **Minimal shared libs** — each phase introduces only the libraries it needs; no upfront build of all libs.
4. **Approval gate** — phase completes with a demo + phase completion report; you approve before the next phase starts.
5. **Observability from Phase 1** — every service ships with structured logging, tracing, and metrics (critical NFR).
6. **Maximum code explanation (Phase 3+)** — heavily commented code readable by non-developers (see §12); Phases 1–2 grandfathered

### Approval workflow (every phase)

```
1. Publish phase document (docs/implementation/phases/PHASE_N_*.md)
2. Implement phase scope
3. Run phase tests (unit + integration for that phase)
4. Publish phase completion report (docs/implementation/phases/PHASE_N_COMPLETION.md)
5. Demo / walkthrough
6. You reply: "Phase N approved" → next phase begins
           or: "Phase N changes:" → revise and re-submit
```

---

## 3. Phase Overview

| Phase | Name | Delivers | Depends On | Est. |
|-------|------|----------|------------|------|
| **1** | **Intake** | Accept prescriptions via API + folder; persist JSON | — | 3 days |
| 2 | Validation | Deterministic rule-based prescription validation | Phase 1 | 3 days |
| 3 | Patient | Find-or-create patient profiles | Phase 1 | 2 days |
| 4 | Audit & Rules | Audit trail + rule set management | Phases 1–3 | 2 days |
| 5 | Eligibility & PA | PBM mocks, coverage check, prior authorization | Phases 1–4 | 4 days |
| 6 | Review & Shipping | Pharmacist review APIs, shipping/CRM handoff | Phases 1–5 | 4 days |
| 7 | Pipeline Coordinator | End-to-end orchestration, HITL pause/resume | Phases 1–6 | 5 days |
| 8 | Pharmacist UI | React SPA for review queue and approve/reject | Phase 6–7 | 4 days |
| **9** | **MCP Agent Layer** | MCP server for chatbot + pharmacist copilot | Phases 1–8 | 3 days |

**Total estimated: ~30 working days** — delivered incrementally with approval gates between each phase.

---

## 4. Phase 1 — Intake (CURRENT)

> **This is the first and only phase authorized for implementation until you approve it.**

### Scope

| In scope | Out of scope (later phases) |
|----------|----------------------------|
| Minimal monorepo scaffold | Validation, patient, eligibility, PA |
| Intake-only shared libs | Pipeline coordinator |
| Prescription Intake Service (port 8001) | Pharmacist UI |
| Dual intake: POST API + folder watcher | Mock PBMs, CRM |
| Quarantine → validate schema → persist | Full observability stack (minimal logging/metrics only) |
| Idempotent submission | Audit service |

### Phase document

[phases/PHASE_1_INTAKE.md](phases/PHASE_1_INTAKE.md)

### Libraries introduced (Phase 1 only)

| Library | Scope in Phase 1 |
|---------|------------------|
| `libs/schemas/` | Prescription, Patient, Drug, Prescriber, Therapy models only |
| `libs/json_repository/` | Atomic JSON read/write with file locking |
| `libs/observability/` | Structured logging, correlation ID middleware, basic `/metrics` |
| `libs/auth/` | Provider API key validation only (no JWT yet) |

### Success criteria

- [ ] `POST /v1/prescriptions` accepts valid JSON, returns `prescription_id` + status `RECEIVED`
- [ ] Dropping a `.json` file in `data/intake/incoming/` is ingested within 5 seconds
- [ ] Invalid files quarantined then moved to `failed/` with error reason
- [ ] Duplicate `external_reference_id` returns existing prescription (idempotent)
- [ ] Prescriptions persisted to `data/prescriptions/{id}.json`
- [ ] Structured logs include `correlation_id`, `prescription_id`; no PHI in logs
- [ ] `GET /health`, `GET /ready`, `GET /metrics` respond
- [ ] Phase unit + integration tests pass
- [ ] Phase completion report published

### Approval

Reply **"Phase 1 approved"** to begin Phase 2 (Validation).

---

## 5. Phase 2 — Validation (CURRENT)

> **Implemented — awaiting stakeholder approval.**

### Scope

- `libs/rules_engine/` — rule evaluator + context enrichment (NPI Luhn, DEA, NDC, age, duplicate flag)
- Validation Service (port 8003)
- Evaluate `prescription_validation_v1` rules against persisted prescriptions
- Store validation results in `data/validation/`

### Success criteria

- All 5 sample prescriptions produce expected outcomes (see `config/rules/sample_prescriptions.json`)
- REJECTED prescriptions include reason array
- DUPLICATE_SUSPECTED flagged as WARNING, not rejected

### Phase document

[phases/PHASE_2_VALIDATION.md](phases/PHASE_2_VALIDATION.md)

---

## 6. Phase 3 — Patient (blocked until Phase 2 approved)

### Scope

- Patient Service (port 8004)
- Find-or-create by last_name + DOB + sex
- Persist to `data/patients/`

### Success criteria

- New patient created when no match
- Existing patient returned on match
- MATCH_CONFLICT flagged when ambiguous
- **All Phase 3 code meets maximum-explanation comment standard (§12)**

---

## 7. Phase 4 — Audit & Rules (blocked until Phase 3 approved)

### Scope

- Audit Service (port 8010) — HMAC-signed append-only log
- Rules Engine Service (port 8002) — rule set CRUD/management
- Full observability stack (OTel Collector, Prometheus, Grafana, Jaeger)

### Success criteria

- Audit hash chain verifies
- Rule sets loadable via API
- Grafana dashboard shows intake + validation metrics

---

## 8. Phase 5 — Eligibility & PA (blocked until Phase 4 approved)

### Scope

- Mock PBMs (8101–8103) + Mock CRM (8104)
- Eligibility Orchestrator (8005)
- Prior Auth Service (8006)

### Success criteria

- PBM fan-out returns aggregated coverage in <2s
- PA required for Humira; not required for Lisinopril
- Mock PA auto-approves after 30s

---

## 9. Phase 6 — Review & Shipping (blocked until Phase 5 approved)

### Scope

- Pharmacist Review Service (8007) — queue, approve/reject with If-Match
- Shipping & CRM Handoff (8008) — outbox, idempotent handoff
- `libs/auth/` expanded — pharmacist JWT, service JWT
- `libs/outbox/` — write-ahead intent pattern

### Success criteria

- Review approve/reject is concurrency-safe (409 on stale version)
- Shipping handoff is idempotent; UNKNOWN outcome reconcilable

---

## 10. Phase 7 — Pipeline Coordinator (blocked until Phase 6 approved)

### Scope

- Pipeline Coordinator (8009)
- Wires all services into end-to-end workflow
- Outbox, checkpointing, HITL pause/resume, retry, reconcile

### Success criteria

- POST prescription → full pipeline → SHIPPED (API-only, no UI)
- Validation failure halts pipeline
- Audit trail complete for every transition
- **This phase delivers the core success statement minus UI**

---

## 11. Phase 8 — Pharmacist UI (blocked until Phase 7 approved)

### Scope

- React SPA (Vite + TypeScript) on port 3000
- Login, Review Queue, Review Detail, History
- E2E: login → approve → pipeline completes → SHIPPED

### Success criteria

- Pharmacist approves prescription via browser
- Full end-to-end success statement achieved

---

## 12. Shared Standards (apply to every phase)

### Service template

```
services/{name}/
├── Dockerfile
├── app/
│   ├── main.py
│   ├── routes/v1.py
│   ├── services/{domain}.py
│   └── repositories/json_repo.py
└── tests/
```

### Code readability and comments (mandatory — Phase 3 onward)

**Enforcement starts with Phase 3 (Patient).** Phases 1–2 code is **grandfathered** — it does not require retroactive commenting unless a file is substantially rewritten during a later phase.

**Goal:** A stakeholder with **no programming background** should be able to open any source file and understand *what it does* and *why it exists* without asking a developer.

From Phase 3 onward, this is a **non-functional requirement** equal in priority to observability. Comments are not optional polish — they are part of the deliverable.

#### What to comment

| Location | Requirement |
|----------|-------------|
| **Every file** | Module-level docstring: purpose, role in the pipeline, inputs/outputs in plain English |
| **Every class** | One-line summary + what it represents in the business domain (e.g. "Stores validation results as JSON files") |
| **Every public function/method** | Docstring: what it does, parameters in plain language, return value, side effects (writes files, calls external service, etc.) |
| **Non-obvious logic** | Inline comment above the block explaining *why* (not *what* the syntax does) |
| **Business rules** | Comment linking to rule ID or phase spec when enforcing a stakeholder-approved rule |
| **Error paths** | Comment explaining what went wrong and what the caller/user should do next |
| **Configuration** | Comment on each env var / setting: what it controls and safe default |

#### Writing style

- Use **plain English** — avoid jargon; when a technical term is required, define it in parentheses on first use.
- Write for a **pharmacist, operations manager, or auditor** reading the code for the first time.
- Prefer full sentences over fragments.
- Use **step numbers** in multi-step flows (`# Step 1: Quarantine the file before parsing…`).
- Name **business concepts** explicitly (prescription, patient, prior auth, duplicate flag) not just variable names.

#### Examples

**Good — module docstring:**
```python
"""Prescription Validation Service — Phase 2.

When the pipeline receives a prescription, this service checks it against
approved JSON rules (prescription_validation_v1) and records whether it
passed, failed, or needs pharmacist attention for duplicates.

Results are saved to data/validation/ so later phases (Patient, Coordinator)
can read them without re-running rules.
"""
```

**Good — inline comment on business logic:**
```python
# REJECT rules fire when the condition describes a VALID state but evaluates
# to False (e.g. missing patient date of birth). FLAG rules fire when the
# condition is True (e.g. duplicate suspected). See RULE_SCHEMA.md.
```

**Avoid:**
- Restating the code (`# increment i by 1`)
- Comment-free public APIs
- Abbreviations without explanation (`# chk NPI` → `# Check prescriber NPI passes Luhn checksum`)

#### Enforcement policy

| Phase | Comment standard |
|-------|------------------|
| **1–2** (Intake, Validation) | **Grandfathered** — existing code exempt; no retroactive comment pass required |
| **3–9** (Patient onward) | **Mandatory** — all new and modified code must meet this standard before phase approval |

When later phases touch Phase 1–2 files for bug fixes, add comments only to the lines or functions being changed — not a full-file rewrite unless scope warrants it.

#### Definition of Done — comment checklist (Phase 3+)

- [ ] Every new/modified `.py` file has a module docstring
- [ ] Every new/modified public function has a docstring
- [ ] Complex branches and loops have inline *why* comments
- [ ] A non-developer walkthrough of the phase's main files is possible using comments alone
- [ ] Phase completion report confirms comment standard met for all Phase N deliverables

#### Definition of Done (every phase)

- [ ] Phase document published before coding
- [ ] Uses shared libs introduced in that phase (no ad-hoc duplicates)
- [ ] **Code meets maximum-explanation comment standard** *(Phase 3+ only; see above)*
- [ ] Structured logs, `/metrics`, correlation ID propagation
- [ ] `GET /health` and `GET /ready`
- [ ] Unit tests for business logic
- [ ] Integration test demonstrating phase success criteria
- [ ] Phase completion report published
- [ ] Docker service added to `docker-compose.yml` (incremental per phase)

### Docker Compose (grows per phase)

Phase 1 starts with intake only. Each approved phase adds its service(s) to `docker-compose.yml`. Full stack reached at Phase 7–8.

---

## 13. Documentation Structure

```
docs/implementation/
├── IMPLEMENTATION_PLAN.md          # This file — master plan
├── README.md
└── phases/
    ├── PHASE_1_INTAKE.md           # Published — ready to implement
    ├── PHASE_1_COMPLETION.md       # Published after Phase 1 done
    ├── PHASE_2_VALIDATION.md       # Created when Phase 2 starts
    ├── PHASE_2_COMPLETION.md
    └── ...
```

---

## 14. Timeline (gated)

| Phase | Est. Duration | Starts When |
|-------|---------------|-------------|
| 1 — Intake | 3 days | **Now** |
| 2 — Validation | 3 days | Phase 1 approved |
| 3 — Patient | 2 days | Phase 2 approved |
| 4 — Audit & Rules | 2 days | Phase 3 approved |
| 5 — Eligibility & PA | 4 days | Phase 4 approved |
| 6 — Review & Shipping | 4 days | Phase 5 approved |
| 7 — Coordinator | 5 days | Phase 6 approved |
| 8 — UI | 4 days | Phase 7 approved |
| 9 — MCP Agent Layer | 3 days | Phase 8 approved |

Timeline pauses at each approval gate — actual calendar time depends on review turnaround.

---

## 15. Current Status

| Phase | Status |
|-------|--------|
| 1 — Intake | **Complete** — [completion report](phases/PHASE_1_COMPLETION.md) |
| 2 — Validation | **Complete** — [completion report](phases/PHASE_2_COMPLETION.md) |
| 3 — Patient | **Complete** — [completion report](phases/PHASE_3_COMPLETION.md) |
| 4 — Audit & Rules | **Complete** — [completion report](phases/PHASE_4_COMPLETION.md) |
| 5 — Eligibility & PA | **Complete** — [completion report](phases/PHASE_5_COMPLETION.md) |
| 6 — Review & Shipping | **Complete** — [completion report](phases/PHASE_6_COMPLETION.md) |
| 7 — Coordinator | **Complete** — [completion report](phases/PHASE_7_COMPLETION.md) |
| 8 — Pharmacist UI | **Complete** — [completion report](phases/PHASE_8_COMPLETION.md) |
| 9 — MCP Agent Layer | **Complete** — [completion report](phases/PHASE_9_COMPLETION.md) |

---

## 16. Next Steps

All implementation phases are complete. Run `make up` for full stack or `make test` for automated verification.

---

## 17. Phase 9 — MCP Agent Layer

### Scope

- `services/pharmacy-mcp/` — MCP server (port 8011) wrapping REST APIs
- Read tools for chatbot (prescription status, validation results, pipeline state)
- Copilot tools for pharmacist (summarize, explain rules, draft notes — read-only)
- Gated write tools with audit logging
- MCP auth (service token + agent role)

### Success criteria

- Chatbot agent can query prescription status end-to-end via MCP tools
- Pharmacist copilot summarizes Rx + rule failures without auto-approving
- All MCP tool invocations audit-logged
- Core pipeline unchanged — MCP is facade only

### Depends on

Phases 1–8 complete (Coordinator, Review, Audit required for meaningful MCP tools).

---

*Revised 2026-08-01 — Added Phase 9 MCP; Phase 2 Validation complete; v2.2 code readability standard*
