# Phase 7 — Pipeline Coordinator (Complete)

**Status:** Complete  
**Port:** 8009

## Delivered

- `libs/schemas/workflow.py`
- Coordinator: POST start, GET status, POST resume/retry
- Orchestrates intake→validation→patient→eligibility→PA→review→shipping
- Intake optionally POSTs to coordinator when `COORDINATOR_URL` set

## Success criteria

- [x] Full pipeline to SHIPPED via API
- [x] Validation failure halts pipeline
- [x] HITL pause at review, resume after approve
