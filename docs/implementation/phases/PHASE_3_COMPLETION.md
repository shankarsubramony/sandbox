# Phase 3 — Patient (Complete)

**Status:** Complete  
**Port:** 8004

## Delivered

- Patient Service with find-or-create, search, get
- `libs/schemas/patient.py`, `libs/matching/patient_match.py`
- Tests in `services/patient/tests/`

## Success criteria

- [x] New patient created when no match
- [x] Existing patient returned on match
- [x] MATCH_CONFLICT on ambiguous first name
