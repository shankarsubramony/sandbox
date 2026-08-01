# Independent Security Review
## Speciality Pharmacy Prescription Processing System — v1.0

**Reviewer:** GPT subagent (gpt-5.6-terra-medium)  
**Date:** 2026-08-01  
**Document Reviewed:** `SPECIALTY_PHARMACY_ARCHITECTURE.md` v1.0 (Security Section)  
**Verdict:** **REJECT** (for real PHI) — **APPROVE WITH CHANGES** (for MVP/demo with mitigations applied)

---

## Security Review Summary

The proposed MVP demonstrates sound security intentions — Pydantic validation, restricted CORS, human pharmacist review, and avoiding PHI in normal logs. However, it is **not safe for real PHI** in its current form because: (1) every service shares plaintext JSON on a common volume, (2) identity and authorization are underspecified, (3) audit hash chains are not independently tamper-evident, and (4) the intake folder creates an unauthenticated privileged write path. For an MVP/demo system handling synthetic data, the design is acceptable **with the mitigations incorporated in v1.1**. For future real-PHI deployment, encryption, network isolation, and stronger identity controls are mandatory.

---

## Critical Security Findings (must fix before implementation)

| # | Finding | Risk | Recommendation |
|---|---------|------|----------------|
| 1 | **Plain JSON PHI on shared Docker volume mounted by all services** | Compromise of one service exposes all PHI; Unix permissions ineffective when multiple services need access | Per-service subdirectories with OS-level isolation; encrypt sensitive fields at rest (field-level encryption with KMS key reference); avoid broad shared read/write |
| 2 | **Authentication design permits ambiguous trust models** | Stolen static keys enable impersonation; tokens replayable across services without audience/scope enforcement | Per-provider API keys with rotation; short-lived audience-bound service JWTs; centralize JWT validation; prefer mTLS for inter-service in production |
| 3 | **"Append-only hash chain" not tamper-evident if writer can alter files** | Attacker can delete/rewrite events and recompute hashes | Canonicalize signed event payloads; HMAC key held outside audit service; publish periodic chain roots to immutable storage; alert on verification failure |
| 4 | **Watched intake directory is unauthenticated privileged write interface** | Unauthorized drops, symlink races, malformed payloads, duplicate/replayed prescriptions | Dedicated intake service owns folder exclusively; write-only landing zone; atomic move to quarantine; no symlink following; authenticated manifests; strict schema checks; idempotency keys |

---

## Important Security Findings (should fix)

| # | Finding | Recommendation |
|---|---------|----------------|
| 1 | Authorization not defined beyond broad roles | Centralized RBAC/ABAC: provider org, patient relationship, prescription assignment, pharmacy location |
| 2 | Pharmacist JWT login lacks session controls | MFA (future), short idle/absolute session limits, secure HttpOnly/SameSite cookies, CSRF protection, reauthentication for approve/reject |
| 3 | HITL approve/reject vulnerable to workflow races | Server-side state transitions, optimistic concurrency/version checks, assignment verification, audit viewed artifact version |
| 4 | Pydantic validation alone insufficient | Allowlist validation per field; never construct paths/URLs from input; constrain outbound adapter requests |
| 5 | No API abuse protections | Per-identity rate limits, request/body/time limits, auth throttling, concurrency quotas |
| 6 | Mock PBM/CRM secrets unspecified | Secrets manager, runtime injection, rotation, secret scanning, redaction in exceptions |
| 7 | Full PHI in review queue without minimization | Minimum necessary in queue; full record only after authorization; cache-control headers, inactivity masking |
| 8 | HTTPS only described for production | TLS at ingress, mTLS internally, reject insecure config at startup, no real PHI in dev |
| 9 | Error/failure behavior unspecified | PHI-safe error responses/logging, encrypted quarantine, bounded retries, fail closed on auth/audit failure |
| 10 | Admin authorization too coarse | Separate operational/security/break-glass roles; MFA; log and alert privileged actions |

---

## Minor Security Findings

1. "No PHI in logs" not operationally defined — maintain PHI logging standard, structured allowlist logging, redaction tests
2. CORS treated as primary security control — rely on authN/authZ, CSRF, network policy
3. 1MB intake cap doesn't address decompression/parser attacks — limit JSON depth, fields, string lengths, parsing time
4. Backup, retention, deletion controls absent — define encrypted backup, retention schedules, secure deletion

---

## Security Controls Already Well-Designed

- Explicit recognition that PHI should not appear in ordinary application logs
- Pydantic validation as baseline for typed request validation
- Intake size/type restrictions as first control
- Restricting browser origins as defense in depth
- Human pharmacist approval/rejection as clinical workflow boundary
- Append-only audit semantics and hash linkage as foundation
- HTTPS production intent

---

## Compliance Notes (HIPAA-adjacent, not certification)

- HIPAA Security Rule requires administrative, physical, and technical safeguards; this architecture needs documented risk analysis, access controls, audit controls, integrity mechanisms, transmission security, and incident procedures
- "Filesystem owner read/write only" does not satisfy least privilege when every service shares the same PHI volume
- Minimum-necessary principle applies to queues, UI views, APIs, support access, logs, and exports
- Future real-PHI deployment needs BAAs and vendor due diligence
- Workforce access reviews, MFA, break-glass policy, audit review, breach response, retention, and secure disposal required
- This review is architectural guidance, not HIPAA certification or legal advice

---

## Recommended Security Additions to Architecture

- Data classification and PHI-flow diagram
- Envelope/field-level encryption design with KMS key hierarchy
- Identity architecture: OIDC, MFA, workload identities, mTLS, token issuer/audience/scope/TTL
- Authorization matrix by actor, action, patient/tenant scope, prescription state
- Intake threat model: quarantine, schema versions, signatures, anti-replay, failure disposition
- API security standard: gateway, rate limits, safe error contracts, idempotency
- Audit specification: canonical event format, HMAC key isolation, immutable checkpoints, verification jobs
- Pharmacist HITL policy: assignment, state-machine rules, concurrency control, session policy
- Docker isolation: per-service users/volumes, read-only rootfs, network segmentation, non-root containers
- Failure-mode requirements: fail closed on identity/auth/audit failures
