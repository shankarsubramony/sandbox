# Independent Architecture Review
## Speciality Pharmacy Prescription Processing System — v1.0

**Reviewer:** GPT subagent (gpt-5.6-terra-medium)  
**Date:** 2026-08-01  
**Document Reviewed:** `SPECIALTY_PHARMACY_ARCHITECTURE.md` v1.0  
**Verdict:** **APPROVE WITH CHANGES**

---

## Architecture Review Summary

The decomposition into bounded-context microservices with explicit workflow states is a sound foundation for a composable speciality pharmacy platform. However, the combination of JSON-per-service storage and synchronous HTTP orchestration does not yet provide the durable consistency, recovery, idempotency, and side-effect safety required for prescription fulfillment workflows. The low average rate (~100/hr) does not eliminate correctness risks from partial failures, duplicate delivery, or HITL race conditions. Material design changes are required before implementation — particularly around workflow durability, idempotent external integrations, and HITL concurrency control — while acknowledging the stakeholder's explicit **no-database constraint** (mitigations must work within JSON file storage or be flagged as future migration triggers).

---

## Critical Findings (must fix before implementation)

| # | Finding | Impact | Recommendation |
|---|---------|--------|----------------|
| 1 | **No durable workflow ledger with idempotency** | Coordinator crashes, duplicate messages, and lost callbacks can cause duplicate PBM/CRM/shipping actions or stranded prescriptions | Add immutable workflow transition log, unique workflow IDs, idempotency keys per step, outbox records in `data/workflow/`, and restart reconciliation job |
| 2 | **Synchronous chained orchestration lacks side-effect safety** | Availability and latency multiply across hops; timeout outcomes are ambiguous (did PBM respond? did CRM accept?) | Keep sync chain for MVP volume but add **unknown-outcome** state, reconciliation endpoints, and bounded retry with idempotency keys on every external call |
| 3 | **JSON directories cannot provide cross-service transactional consistency** | File locks/version fields cannot atomically coordinate external side effects across hosts | Within no-DB constraint: use **outbox pattern** (write intent to JSON before external call, mark completed after); flag DB migration at >1,000/hr |
| 4 | **HITL transition semantics underspecified** | Stale review screens, double-clicks, and coordinator failures can lead to duplicate or unauthorized fulfillment | Persist versioned review tasks with compare-and-swap disposition, assignee, evidence snapshot, and audit signature; resume via workflow ledger only |
| 5 | **Shipping handoff has no exactly-once/unknown-outcome strategy** | Retrying after timeout can produce duplicate labels, CRM orders, or shipments | Persist shipping command with external correlation ID; use idempotency keys; reconcile uncertain outcomes before retry |

---

## Important Findings (should fix)

| # | Finding | Recommendation |
|---|---------|----------------|
| 1 | Pipeline Coordinator is SPOF and high-coupling boundary | Make workers stateless over durable workflow state; partition by prescription ID; use lease/fencing tokens on workflow files |
| 2 | "First COVERED wins" is not a valid benefit-selection policy | Define deterministic payer-selection rules; retain all PBM responses; route conflicts to pharmacist review |
| 3 | Rules Engine role unclear (remote service vs library) | Use versioned **in-process library** for deterministic evaluation; expose service only for rule set management and audit |
| 4 | Service boundaries lack canonical entity write authority | Define single write owner per entity: intake artifact, prescription, patient, benefit case, PA case, review task, fulfillment order |
| 5 | Capacity assessment uses only average throughput | Define peak factor, p95/p99 latency, queue limits, retry budgets, in-flight caps, and load-test scenarios |
| 6 | PHI protections incomplete at architecture level | Document encryption, backup, secrets rotation, retention, and breach recovery requirements (see Security Review) |
| 7 | PA modeled too narrowly as drug-keyed rules | Model PA as persistent case workflow with payer-specific states, documentation requirements, and human work queues |

---

## Minor Findings / Suggestions

1. Define canonical error taxonomy: retryable, non-retryable, unknown outcome, business rejection, manual intervention
2. Add backoff with jitter, circuit breakers, bulkheads, DLQ/quarantine handling, and controlled replay
3. Build reconciliation jobs for PBM, PA, CRM, labels, and audit records; alert on aged/stuck workflows
4. Specify patient identity matching, duplicate merge, consent, and demographic-conflict handling
5. Add correlation IDs, distributed tracing, structured/redacted logging, metrics, and ops dashboards
6. Define backup/restore testing, JSON corruption handling, schema migrations, and disaster recovery
7. Validate pharmacy licensing, e-prescription authenticity, DUR, controlled-substance scope, and pharmacist sign-off requirements

---

## Strengths

- Explicit workflow states and checkpoint intent are sound starting points
- REST-only cross-service access avoids direct shared writes
- Pharmacist review and auditability treated as first-class concerns
- Parallel PBM calls and async HTTP clients are appropriate
- Monorepo supports contract tests, shared observability, and security libraries
- Mock integrations provide good test seams if they simulate duplicates, delay, errors, and unknown outcomes

---

## Additional Open Questions (from reviewer)

1. Is this a prototype or HIPAA-regulated production system? What audit, availability, and recovery obligations apply?
2. Is "no database" a hard constraint or temporary? Are durable queue/object store permitted?
3. What are peak/burst volumes, PBM/PA latency expectations, pharmacist-review SLA, and end-to-end SLO?
4. What is authoritative resolution when payer responses conflict or change after approval?
5. Do shipping and CRM vendors support idempotency, status lookup, cancellation, and reconciliation?
6. Which state pharmacy requirements, e-prescribing validation, DUR, and controlled-substance obligations are in scope?
7. What is the authoritative patient identity source and merge/correction procedures?
