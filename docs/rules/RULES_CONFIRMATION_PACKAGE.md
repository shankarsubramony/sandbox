# Rules Confirmation Package — Stage 2
## Speciality Pharmacy Prescription Processing System

**Date:** 2026-08-01  
**Status:** Pending your confirmation before rules are finalized  
**Rule schema:** [RULE_SCHEMA.md](RULE_SCHEMA.md)

---

## Overview

Two JSON rule sets have been drafted for your review. Per your original requirement, **please confirm or request changes before these rules are considered final.**

| Rule Set | File | Rules | Purpose |
|----------|------|-------|---------|
| Prescription Validation | [config/rules/prescription_validation_v1/v1.0.0.json](../../config/rules/prescription_validation_v1/v1.0.0.json) | 36 | Authenticity, completeness, format, clinical sanity, temporal, duplicate flagging |
| Prior Authorization | [config/rules/prior_auth_v1/v1.0.0.json](../../config/rules/prior_auth_v1/v1.0.0.json) | 10 | Drug-keyed PA requirements for specialty therapies |

Sample test prescriptions: [config/rules/sample_prescriptions.json](../../config/rules/sample_prescriptions.json)

---

## Prescription Validation Rules (36 rules)

### By Category

| Category | Count | Action on Failure | Rules |
|----------|-------|-------------------|-------|
| **Completeness** | 16 | REJECT | Patient name/DOB/sex, therapy name/indication, drug name/NDC/strength/form/qty/days_supply/directions, prescriber NPI/DEA/name/phone/address, written_date |
| **Format** | 10 | REJECT | DOB format, sex values, NDC format, NPI (10-digit + Luhn), DEA format, phone, state code, ZIP, written_date format |
| **Clinical** | 5 | REJECT | Age 0–120, quantity > 0, days_supply 1–365, titration schedule when is_titration=true |
| **Temporal** | 2 | REJECT | Written date not in future, not older than 365 days |
| **Duplicate** | 1 | FLAG (warning) | Same patient + drug + prescriber + written_date within 30-day window → pharmacist review |

### Key Design Decisions (please confirm)

| # | Decision | Current Choice |
|---|----------|----------------|
| 1 | Prescription expiration | **365 days** from written_date |
| 2 | Duplicate window | **30 days** — flags for pharmacist, does not auto-reject |
| 3 | DEA required | **Always required** (all prescriptions in MVP) |
| 4 | Therapy indication | **Required** (speciality pharmacy context) |
| 5 | Days supply max | **365 days** |
| 6 | Titration schedule | Required when `is_titration=true`; must have ≥1 step |
| 7 | NPI validation | 10-digit format + **Luhn checksum** (via context enrichment) |
| 8 | Patient age range | 0–120 years (computed from DOB) |

### Rules That Use Context Enrichment

These checks are computed by the Validation Service before rule evaluation (see [RULE_SCHEMA.md](RULE_SCHEMA.md)):

- `_derived.prescriber.npi_luhn_valid` — NPI Luhn algorithm
- `_derived.prescriber.dea_format_valid` — DEA regex + checksum
- `_derived.drug.ndc_format_valid` — 11-digit NDC (with or without dashes)
- `_derived.written_date_days_ago` — days since written_date
- `_derived.written_date_in_future` — written_date > today
- `_derived.is_duplicate_suspected` — duplicate detection lookup (30-day window)
- `_derived.titration_schedule_valid` — non-empty schedule when is_titration=true

---

## Prior Authorization Rules (10 rules)

### Drug Categories Requiring PA

| Rule ID | Category | Example Drugs | Turnaround |
|---------|----------|---------------|------------|
| PA_BIOLOGIC_TNF_INHIBITOR | TNF inhibitors | Humira, Enbrel, Remicade, Cimzia, Simponi | 3 days |
| PA_BIOLOGIC_IL_INHIBITOR | IL inhibitors | Stelara, Cosentyx, Taltz, Skyrizi, Tremfya | 3 days |
| PA_BIOLOGIC_JAK_INHIBITOR | JAK inhibitors | Otezla, Xeljanz, Rinvoq | 5 days |
| PA_SPECIALTY_ONCOLOGY | Oncology | Keytruda, Opdivo, Revlimid | 5 days |
| PA_SPECIALTY_HEPATITIS_HIV | Antivirals | Epclusa, Mavyret, Biktarvy | 2 days |
| PA_SPECIALTY_MS | Multiple sclerosis | Ocrevus, Tecfidera, Kesimpta | 3 days |
| PA_HIGH_COST_NDC_PREFIX | NDC prefix match | Any drug with specialty formulary NDC prefix | 3 days |
| PA_TITRATION_DRUG | Titration therapy | Any drug with is_titration=true | 3 days |
| PA_DAYS_SUPPLY_OVER_90 | Extended supply | Any drug with days_supply > 90 | 2 days |
| PA_NOT_REQUIRED_DEFAULT | Fallback | All other drugs | N/A |

### PA Evaluation Logic

```
PA_REQUIRED = (any REQUIRE_PA rule matches) OR (PBM prior_auth_required == true)
```

If PA is required:
1. Create PA case with status `PENDING`
2. Mock auto-approves after **30 seconds** (configurable) for demo flow
3. Pipeline waits for PA resolution before proceeding to pharmacist review

### Key Design Decisions (please confirm)

| # | Decision | Current Choice |
|---|----------|----------------|
| 1 | PA matching | By **drug name** (brand + generic) OR **therapeutic class** OR **NDC prefix** |
| 2 | Titration drugs | **Always require PA** regardless of drug name |
| 3 | Days supply > 90 | **Requires PA** (extended supply authorization) |
| 4 | NDC prefix fallback | Specialty formulary prefixes catch drugs not in named list |
| 5 | PBM override | PBM `prior_auth_required=true` **OR-combined** with drug rules |
| 6 | Mock PA turnaround | Auto-approve after **30s** for demo |
| 7 | Documentation required | Listed per category (diagnosis, prior treatment, labs, etc.) — tracked but not enforced in MVP |

---

## Sample Test Cases

| Sample | Expected Validation | Expected PA | Description |
|--------|--------------------:|------------:|-------------|
| Valid Humira Rx | VALID | REQUIRED | Complete specialty biologic prescription |
| Missing patient DOB | REJECTED | — | Completeness failure |
| Titration Tecfidera | VALID | REQUIRED | Titration schedule present |
| Generic Lisinopril | VALID | NOT REQUIRED | Non-specialty drug |
| Expired Enbrel (2024) | REJECTED | — | Temporal failure (>365 days) |

---

## How to Confirm

Reply with one of:

- **"Rules approved"** — proceed to Stage 3 (implementation plan)
- **"Rules approved with changes:"** — list specific rule additions, removals, or threshold changes
- **"Rules not approved:"** — list concerns; I will revise to v1.0.1

### Common changes you might request

- Adjust expiration window (currently 365 days)
- Add/remove drugs from PA catalog
- Change duplicate window (currently 30 days)
- Make DEA optional for non-controlled drugs
- Change days_supply PA threshold (currently 90)
- Add/remove validation rules for specific fields
- Change mock PA auto-approve delay (currently 30s)

---

## Next Stage (after rules confirmed)

**Stage 3 — Implementation Plan:** Service build order, sprint breakdown, docker-compose with observability stack, shared libraries first.

---

*Drafted as part of Stage 2 — Rules Authoring*
