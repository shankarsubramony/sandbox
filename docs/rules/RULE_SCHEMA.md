# Rules Engine — JSON Schema Specification

**Version:** 1.0.0  
**Stage:** 2 — Rules Authoring

---

## Overview

Rule sets are JSON files stored at `config/rules/{rule_set_id}/v{version}.json` (deployed to `data/rules/` at runtime). The in-process Rules Engine library (`libs/rules_engine/`) evaluates them against a **context** payload.

## Rule Set Structure

```json
{
  "rule_set_id": "string",
  "version": "semver",
  "description": "string",
  "effective_date": "YYYY-MM-DD",
  "context_enrichment": ["list of derived fields computed before evaluation"],
  "rules": [ "array of Rule objects" ]
}
```

## Rule Object

```json
{
  "rule_id": "UNIQUE_ID",
  "description": "Human-readable description",
  "category": "completeness|format|clinical|temporal|duplicate|prior_auth",
  "condition": { "operator": "...", "...": "..." },
  "severity": "ERROR|WARNING|INFO",
  "action": "REJECT|FLAG|REQUIRE_PA|NOT_APPLICABLE",
  "message": "Message returned when rule fires"
}
```

## Supported Operators

| Operator | Args | Description |
|----------|------|-------------|
| `exists` | `field` | Field is present and non-null/non-empty |
| `equals` | `field`, `value` | Exact match |
| `not_equals` | `field`, `value` | Not equal |
| `matches_regex` | `field`, `pattern` | Regex match (Python re syntax) |
| `in_list` | `field`, `values` | Field value in list |
| `not_in_list` | `field`, `values` | Field value not in list |
| `greater_than` | `field`, `value` | Numeric/date comparison |
| `less_than` | `field`, `value` | Numeric/date comparison |
| `greater_than_or_equal` | `field`, `value` | Numeric/date comparison |
| `less_than_or_equal` | `field`, `value` | Numeric/date comparison |
| `and` | `conditions[]` | All conditions true |
| `or` | `conditions[]` | Any condition true |
| `not` | `condition` | Negation |

## Context Enrichment (Pre-Evaluation)

Some checks cannot be expressed purely in JSON operators. The Validation Service enriches the prescription context **before** passing it to the Rules Engine:

| Derived Field | Computed By | Used By Rules |
|---------------|-------------|---------------|
| `_derived.patient.age_from_dob` | Age from DOB vs today | Age sanity checks |
| `_derived.prescriber.npi_luhn_valid` | NPI Luhn algorithm | NPI authenticity |
| `_derived.prescriber.dea_format_valid` | DEA regex + checksum | DEA format |
| `_derived.drug.ndc_format_valid` | 11-digit NDC format | NDC format |
| `_derived.written_date_days_ago` | Days since written_date | Expiration check |
| `_derived.written_date_in_future` | written_date > today | Temporal check |
| `_derived.is_duplicate_suspected` | Duplicate detection lookup | Duplicate flag |
| `_derived.titration_schedule_valid` | Schedule non-empty if is_titration | Clinical sanity |

Prior Auth Service enriches:

| Derived Field | Computed By | Used By Rules |
|---------------|-------------|---------------|
| `_derived.drug.ndc_normalized` | Strip dashes from NDC | NDC prefix matching |
| `_derived.drug.therapeutic_class` | Lookup from NDC/drug name | Class-based PA rules |

## Evaluation Result

```json
{
  "rule_set_id": "prescription_validation_v1",
  "rule_set_version": "1.0.0",
  "passed": false,
  "outcome": "REJECTED|VALID|VALID_WITH_WARNINGS",
  "violations": [
    {
      "rule_id": "REQ_PATIENT_DOB",
      "severity": "ERROR",
      "action": "REJECT",
      "message": "Patient date of birth is required"
    }
  ],
  "warnings": [
    {
      "rule_id": "DUP_SUSPECTED",
      "severity": "WARNING",
      "action": "FLAG",
      "message": "Duplicate prescription suspected"
    }
  ],
  "rules_evaluated": 42,
  "evaluated_at": "ISO-8601"
}
```

## Outcome Logic

1. Any `ERROR` + `REJECT` violation → outcome `REJECTED`, `passed: false`
2. No rejections but `WARNING` + `FLAG` violations → outcome `VALID_WITH_WARNINGS`, `passed: true`
3. No violations → outcome `VALID`, `passed: true`
4. PA rules: any matching `REQUIRE_PA` → PA required for that prescription
