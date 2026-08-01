# Architecture Approval Package
## Speciality Pharmacy Prescription Processing System — Stage 1

**Date:** 2026-08-01  
**Status:** **APPROVED WITH CHANGES** — architecture v1.2 is the approved baseline

---

## Approval Record

| Field | Value |
|-------|-------|
| Decision | **Approved with changes** |
| Approved document | [SPECIALTY_PHARMACY_ARCHITECTURE_v1.1.md](SPECIALTY_PHARMACY_ARCHITECTURE_v1.1.md) (content version **v1.2**) |
| Change requested | **Observability elevated to critical NFR** (§11) |
| Approved architecture decisions | Sync HTTP + outbox, monorepo, React SPA, mock PA auto-approve, flag duplicates, insurance in Rx JSON, shipping address from patient profile |

---

## What Was Delivered

| Artifact | Location | Description |
|----------|----------|-------------|
| Architecture v1.0 (draft) | [SPECIALTY_PHARMACY_ARCHITECTURE.md](SPECIALTY_PHARMACY_ARCHITECTURE.md) | Initial straw-man design |
| Architecture v1.2 (approved) | [SPECIALTY_PHARMACY_ARCHITECTURE_v1.1.md](SPECIALTY_PHARMACY_ARCHITECTURE_v1.1.md) | **Approved architecture** |
| Architecture Review | [reviews/ARCHITECTURE_REVIEW.md](reviews/ARCHITECTURE_REVIEW.md) | Independent GPT review |
| Security Review | [reviews/SECURITY_REVIEW.md](reviews/SECURITY_REVIEW.md) | Independent GPT review |
| Changelog | [ARCHITECTURE_CHANGELOG.md](ARCHITECTURE_CHANGELOG.md) | v1.0 → v1.1 → v1.2 change log |

---

## Architecture at a Glance

### 10 Microservices + 4 Mocks + 1 Web UI + Observability Stack

```
Provider → Intake (folder + API) → Pipeline Coordinator
  → Validation → Patient → Eligibility (3 PBMs) → Prior Auth
  → Pharmacist Review (HITL) → Shipping/CRM → SHIPPED
  (Audit logged at every step; traces + metrics emitted throughout)
```

### Critical NFRs

| NFR | Requirement |
|-----|-------------|
| **Scalability** | 100 Rx/hour sustained, 200/hr peak burst |
| **Composability** | Independent microservices, API-first, swappable adapters |
| **Observability** | Structured logging, distributed tracing (OpenTelemetry), Prometheus metrics, Grafana dashboards, alerting — **mandatory on every service** |
| **Security** | Fail-closed, HMAC audit, PHI-safe logging, HITL concurrency control |
| **Reliability** | Outbox pattern, idempotency keys, checkpointed workflow, reconcile-before-retry |

### Key v1.2 Change: Observability (§11)

Stakeholder-approved addition. Every service must ship with:

1. **Structured JSON logging** via `libs/observability/` (PHI-safe, correlation ID on every entry)
2. **OpenTelemetry distributed tracing** with W3C Trace Context propagation
3. **Prometheus metrics** at `GET /metrics` (pipeline, domain, and HTTP metrics)
4. **Grafana dashboards** — pipeline overview, step performance, pharmacist queue, integrations, service health
5. **Alerting rules** — stuck pipelines, high error rates, queue SLA breaches, service down, audit integrity failures

---

## Approved Architecture Decisions

| # | Decision | Approved Choice |
|---|----------|-----------------|
| 1 | Pipeline orchestration | Sync HTTP + outbox |
| 2 | Monorepo layout | Yes (`services/` + `libs/`) |
| 3 | Pharmacist UI | React SPA |
| 4 | Mock PA auto-approve | Yes (30s delay, configurable) |
| 5 | Duplicate handling | Flag for pharmacist review |
| 6 | Insurance data source | In prescription JSON (MVP) |
| 7 | Shipping address | Patient profile + Rx override |
| 8 | Observability | **Critical NFR — mandatory (§11)** |

---

## Open Strategic Questions (still need input)

These do not block Stage 2 (rules authoring) but should be answered before implementation:

| # | Question |
|---|----------|
| 1 | Is "no database" permanent or a learning exercise? |
| 2 | Demo/MVP only, or eventual real PHI? |
| 3 | Peak burst expectation (2x, 5x, 10x of 100/hr)? |
| 4 | Pharmacist review SLA (time in queue before escalation)? |
| 5 | Regulatory scope (e-prescribing, DUR, controlled substances)? |

---

## Next Stages

| Stage | Status | Description |
|-------|--------|-------------|
| 1 — Architecture & HLD | **Complete (approved)** | This package |
| 2 — Rules Authoring | **Complete (approved)** | [docs/rules/](../rules/) |
| 3 — Implementation Plan | **Complete (approved)** | [docs/implementation/IMPLEMENTATION_PLAN.md](../implementation/IMPLEMENTATION_PLAN.md) |
| 4 — Testing Strategy | **Ready to begin** | Composable unit, integration, performance, security testing |
| 5 — Implementation | Blocked on Stage 4 | Build all services per approved plan |

---

*Architecture approved 2026-08-01 with Observability as critical NFR*
