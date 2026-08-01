# Phase 1 Security Vulnerability Review
## Prescription Intake Module

**Date:** 2026-08-01  
**Scope:** `services/intake/`, `libs/{schemas,json_repository,observability,auth}/`, `docker-compose.yml`, `Dockerfile`  
**Reviewer:** Code audit (architecture security review cross-referenced)  
**Verdict:** **APPROVE WITH CHANGES** for MVP/demo · **REJECT** for real PHI / production

---

## Security Review Summary

Phase 1 Intake implements useful baseline controls (API key auth, Pydantic validation, quarantine workflow, filename hardening, rate limiting, PHI-minimized logging). However, several exploitable gaps remain: **unauthenticated filesystem intake**, **plaintext PHI storage**, **no authorization beyond a shared API key**, **hardcoded credentials in Docker**, and **unauthenticated `/metrics`**. The module is acceptable for local demo with synthetic data only. It must not handle real PHI until Critical and High findings are remediated.

---

## Findings (sorted by severity)

| Severity | Location | Finding | Recommendation |
|----------|----------|---------|----------------|
| **Critical** | `folder_watcher.py:23,79-122` | **Unauthenticated folder intake.** Any principal with write access to `data/intake/incoming/` can inject prescriptions. No signature, manifest, or API key required. Uses static `folder-intake` provider identity. | Disable folder intake in production, or require signed manifest/HMAC sidecar file; restrict directory permissions to intake service user only; network-isolate drop zone. |
| **Critical** | `json_repository/repository.py:38-57` | **Plaintext PHI at rest.** Full prescription JSON (patient name, DOB, drug, prescriber) written unencrypted to disk. | Implement field-level encryption before persist; use KMS-managed keys; encrypt failed/quarantine files too. |
| **Critical** | `routes/v1.py:72-88`, `routes/v1.py:91-115` | **No authorization — only authentication.** Any valid API key can `GET` full PHI for any prescription and `LIST` all records. No provider/tenant scoping. | Scope reads to `provider_api_key_id` on stored records; deny cross-provider access; minimum-necessary fields on list. |
| **High** | `docker-compose.yml:11`, `Dockerfile:19` | **Hardcoded API key `dev-provider-key`** in image and compose. Trivially guessable; committed to repo. | Load from secrets manager at runtime; rotate keys; never bake into image. |
| **High** | `main.py:85-88` | **`/metrics` unauthenticated.** Exposes request counts, paths, and operational patterns to anyone on the network. | Protect with auth, internal network only, or separate metrics port not published. |
| **High** | `Dockerfile:24`, `docker-compose.yml:6-7` | **Service binds `0.0.0.0:8001` with HTTP only.** No TLS; traffic including API keys and PHI in transit is plaintext. | Terminate TLS at ingress; enforce HTTPS; reject HTTP in non-dev environments. |
| **High** | `folder_watcher.py:123-130` | **Failed intake files may retain PHI.** Raw JSON moved to `failed/`; error sidecar may echo validation messages. Quarantine/processed files also contain full payloads on disk. | Encrypt at rest; redact failed copies; short retention + secure deletion. |
| **Medium** | `folder_watcher.py:61-67` | **TOCTOU race on folder intake.** File is globbed in `incoming/` then processed; attacker could swap file for symlink between detection and `os.replace` (symlink check is before move but race remains during concurrent writes). | Use `O_NOFOLLOW` open, write-to-temp-then-rename ingest contract, or inotify with exclusive create. |
| **Medium** | `folder_watcher.py:58-77` | **Partial file read race.** Watcher may read JSON while provider is still copying. No stability check (size/mtime unchanged). | Wait for file stability (e.g. unchanged mtime for 2s) before processing. |
| **Medium** | `main.py:60-72` | **422 responses include full Pydantic `exc.errors()`**, potentially leaking field names, input fragments, and internal validation structure. | Return generic validation message; log details server-side only. |
| **Medium** | `routes/v1.py:25-69` | **No explicit API request body size limit.** Folder path limits 1MB; REST API relies on default Starlette limits (may be larger or unbounded depending on config). | Add `Content-Length` middleware cap (1MB) on POST. |
| **Medium** | `auth/api_key.py:46-66` | **In-memory rate limiter only.** Not shared across replicas; no lock on bucket mutation under concurrency; no brute-force throttling on failed auth. | Use Redis/shared store for production; add failed-auth throttle (lockout after N failures). |
| **Medium** | `folder_watcher.py:99-100` | **Weak folder idempotency scope.** All folder drops share `folder-intake` provider ID — collision on `external_reference_id` across unrelated drop sources. | Per-source folder credentials or include source path hash in idempotency key. |
| **Medium** | `Dockerfile:12-13` | **Dev dependencies installed in production image** (`.[dev]` includes pytest). Expands attack surface unnecessarily. | Multi-stage build; production stage installs runtime deps only. |
| **Low** | `routes/v1.py:91-115` | **`list_prescriptions` loads all records into memory** via `find_all()` — DoS/scalability risk as volume grows. | Index/paginate at storage layer; stream results. |
| **Low** | `docker-compose.yml:13-14` | **Host `./data` volume mount** — host users with directory access can read/modify all PHI files directly, bypassing API controls. | Restrict host permissions; per-service subvolume; don't mount on shared dev machines with real PHI. |
| **Low** | `auth/api_key.py:15-17` | **Plaintext API keys retained in memory** (`valid_keys` set) though only hash is returned. | Store hashes only at startup; never map back to plaintext. |
| **Low** | `normalization.py:90-94` | **No JSON depth / nesting limit** on API or folder parse — potential CPU exhaustion via deeply nested JSON (billion-laughs style within Pydantic limits). | Enforce max depth and max field count before parse. |
| **Info** | `main.py:74-76` | **`/health` unauthenticated** — acceptable; reveals service presence only. | Keep minimal response; no version/build info. |
| **Info** | `observability/logging.py` | **Logging correctly avoids PHI fields** — uses `prescription_id`, `correlation_id`, `filename` only. | Add automated test asserting log output never contains patient/drug fields. |
| **Info** | `normalization.py:78-82` | **Filename allowlist** blocks path traversal in folder intake filenames. | Extend to reject hidden files (`.*.json`). |

---

## Controls Working as Intended

- API key required on all `/v1/prescriptions` endpoints (401 on missing/invalid)
- Rate limiting on POST (60 req/min per key hash)
- Pydantic schema validation before persist
- Quarantine → process/fail workflow for folder files
- Symlink rejection on intake path
- 1MB file size limit (folder only)
- Atomic JSON writes with file locking (`json_repository`)
- File mode 0600 on prescription files (where OS supports)
- Non-root container user (`appuser`)
- Standard error format without stack traces in HTTP responses
- Idempotent API resubmission via `external_reference_id`

---

## Exploit Scenarios (Phase 1)

| Scenario | Preconditions | Impact |
|----------|---------------|--------|
| **Inject fake prescription via folder** | Write access to `data/intake/incoming/` | Unauthorized prescription enters system with full synthetic PHI |
| **Harvest all PHI via API** | Knowledge of `dev-provider-key` | List + GET returns every stored prescription with patient demographics |
| **Replay API key on network** | Network access to port 8001 (HTTP) | Intercept `X-API-Key` and prescription payloads |
| **Metrics reconnaissance** | Network access to port 8001 | Enumerate endpoint usage patterns |
| **DoS via list endpoint** | Valid API key + many records | Memory pressure from `find_all()` |

---

## MVP Demo vs Production

| Finding | OK for MVP demo? | Required before production? |
|---------|------------------|----------------------------|
| Unauthenticated folder intake | Acceptable if folder dir is local/dev-only | **Yes — fix or disable** |
| Plaintext PHI at rest | Acceptable with synthetic data | **Yes — encrypt** |
| No authorization scoping | Acceptable with single demo key | **Yes — RBAC/ABAC** |
| Hardcoded dev API key | Acceptable locally | **Yes — secrets manager** |
| HTTP only | Acceptable localhost | **Yes — TLS** |
| Unauthenticated /metrics | Acceptable localhost | **Yes — restrict** |

---

## Recommended Fix Priority (Phase 1)

1. **P0:** Remove or authenticate folder intake for any shared environment
2. **P0:** Scope GET/LIST to provider identity; never return cross-tenant data
3. **P1:** Externalize API keys; remove from Dockerfile/compose
4. **P1:** Cap POST body size; sanitize 422 error responses
5. **P1:** Protect `/metrics` or bind to internal interface only
6. **P2:** Production Dockerfile without dev deps; TLS at ingress
7. **P2:** File stability check before folder parse; TOCTOU hardening

---

## Test Gaps (security)

Current tests (`test_api.py`, etc.) cover functional auth only. Missing security-specific tests:

- Log output never contains PHI substrings
- Folder path traversal rejection (`../evil.json`)
- Rate limit returns 429
- Cross-provider read denied (when authorization added)
- `/metrics` access policy
- Oversized POST body rejected

These should be added in Stage 4 testing strategy or as Phase 1 hardening.

---

*This review is vulnerability guidance, not HIPAA certification or legal advice.*
