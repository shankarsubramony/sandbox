# Phase 6 — Review & Shipping (Complete)

**Status:** Complete  
**Ports:** 8007, 8008

## Delivered

- `libs/schemas/review.py`, `libs/schemas/shipping.py`, `libs/auth/jwt_auth.py`
- Review queue with If-Match concurrency (409 on stale)
- Shipping handoff with outbox + idempotent CRM submission

## Success criteria

- [x] Approve/reject concurrency-safe
- [x] Shipping handoff idempotent
