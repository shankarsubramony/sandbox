# Architecture Revision Changelog
## v1.0 → v1.1

**Date:** 2026-08-01  
**Reviews incorporated:** [Architecture Review](reviews/ARCHITECTURE_REVIEW.md), [Security Review](reviews/SECURITY_REVIEW.md)

---

## Changes Incorporated

| # | Source | Change | Section(s) Updated |
|---|--------|--------|-------------------|
| 1 | Arch #1, #3 | Added **Outbox Pattern** for workflow steps — write intent JSON before external call, mark completed after; enables crash recovery within no-DB constraint | §5.9, §8.5 |
| 2 | Arch #1, #5 | Added **idempotency keys** on all external-facing operations (PBM, CRM, shipping) | §5.5, §5.8, §5.9 |
| 3 | Arch #2 | Added **UNKNOWN_OUTCOME** workflow state and reconciliation API for ambiguous timeout results | §5.9, §7 |
| 4 | Arch #4, Sec #3 | Added **HITL concurrency control** — review task versioning, compare-and-swap approve/reject, assignment tracking | §5.7 |
| 5 | Arch #5 | Added **shipping command ledger** with external correlation ID and reconcile-before-retry | §5.8 |
| 6 | Arch #2 | Added **canonical error taxonomy** (retryable, non-retryable, unknown, business rejection) | §5.9, §9.4 |
| 7 | Arch #6 | Changed Rules Engine to **in-process library** (`libs/rules_engine/`) with optional management API on service | §5.2 |
| 8 | Arch #7 | Added **Entity Write Authority** table defining single owner per entity | §8.6 |
| 9 | Arch #8 | Improved PBM aggregation: retain all responses, deterministic payer-selection rules, conflict → pharmacist review | §5.5 |
| 10 | Arch #9 | Expanded PA to **persistent case workflow** with states beyond drug-keyed rules | §5.6 |
| 11 | Sec #1 | Added **field-level encryption** option for PHI fields; per-service volume isolation in Docker | §8.7, §12.2 |
| 12 | Sec #3 | Upgraded audit to **HMAC-signed entries** with external verification key | §5.10, §12.4 |
| 13 | Sec #4 | Hardened intake: quarantine zone, no symlinks, idempotency via `external_reference_id`, intake service exclusive folder ownership | §5.1, §12.3 |
| 14 | Sec #2, #5 | Specified JWT claims (issuer, audience, scope, TTL); rate limiting on all public endpoints | §12.1, §12.6 |
| 15 | Sec #7 | Added pharmacist session policy, CSRF protection, version-checked approve/reject | §5.7, §12.1 |
| 16 | Sec #9 | Added **fail-closed** policy — halt pipeline if auth, audit, or integrity check fails | §12.7 |
| 17 | Both | Added **correlation ID** propagation across all inter-service calls | §9.1 |
| 18 | Arch #5 | Added peak/burst capacity assumptions and load-test targets | §10.1 |

---

## Changes Intentionally NOT Made (with Rationale)

| Reviewer Recommendation | Decision | Rationale |
|---------------------------|----------|-----------|
| Replace JSON storage with transactional database | **Declined** | Stakeholder explicitly mandated no database; JSON files are a hard constraint for this project. Mitigations (outbox pattern, idempotency keys, file locks, optimistic concurrency) added instead. DB migration flagged as mandatory trigger at >1,000 Rx/hr or production PHI deployment. |
| Replace sync HTTP chain with event-driven pub/sub | **Deferred** | At 100 Rx/hr (~1.6/min), sync chain with checkpoints is sufficient and simpler to implement/debug. Event-driven orchestration documented as Phase 2 trigger at >1,000/hr. Adding a message broker contradicts "minimal infra" intent. |
| Require mTLS for all inter-service communication in MVP | **Deferred to production** | Service JWT with audience/scope enforcement is sufficient for MVP/demo. mTLS documented as production requirement. |
| Require MFA for pharmacist login in MVP | **Deferred** | Username/password + JWT with short TTL for MVP. MFA documented as production requirement. |
| Replace shared Docker volume with per-service encrypted volumes | **Partially adopted** | Per-service subdirectories with OS user isolation adopted. Full envelope encryption with KMS deferred to production PHI deployment but architecture slot reserved. |

---

## Review Verdicts

| Review | Original Verdict | Post-v1.1 Status |
|--------|-----------------|------------------|
| Architecture | APPROVE WITH CHANGES | Changes incorporated; ready for stakeholder review |
| Security (real PHI) | REJECT | Mitigations added; acceptable for MVP/demo with synthetic data |
| Security (MVP/demo) | — | APPROVE WITH CHANGES after v1.1 mitigations |

---

## Remaining Items for Stakeholder Decision

See §16 of v1.2 architecture document plus these review-raised questions:

1. Is "no database" permanent or a learning exercise constraint?
2. Is this MVP/demo-only or targeting production PHI handling?
3. What are peak burst volumes and pharmacist review SLA?
4. What happens when PBM responses conflict?
5. Which pharmacy regulatory requirements (e-prescribing, DUR, controlled substances) are in scope?

---

## v1.1 → v1.2 (Stakeholder Approval)

| # | Source | Change |
|---|--------|--------|
| 19 | Stakeholder | **Observability elevated to critical NFR** — new §11 with structured logging (structlog), OpenTelemetry tracing, Prometheus metrics, Grafana dashboards, alerting rules, shared `libs/observability/` library, docker-compose observability stack |
| 20 | Stakeholder | Architecture **approved** with all v1.1 recommendations confirmed |
| 21 | Stakeholder | Added architectural principle #9: "Observable by default" |
| 22 | Stakeholder | All services must expose `GET /metrics`; observability verified in Stage 4 testing |

---

## v1.2 → v1.3 (Phase 9 MCP layer)

| # | Source | Change |
|---|--------|--------|
| 23 | Stakeholder | Added **Phase 9 MCP Agent Layer** — thin MCP facade (port 8011) for chatbot + pharmacist copilot over REST APIs |
| 24 | Stakeholder | MCP design principles: pipeline-first, read-heavy/write-gated, no LLM in rules, HITL authority on Review REST/UI |
| 25 | Stakeholder | New §19 in architecture document; component table updated with Pharmacy MCP Server |
