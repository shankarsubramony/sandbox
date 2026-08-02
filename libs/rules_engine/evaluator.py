from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from libs.schemas.validation import RuleHit, ValidationOutcome, ValidationResult


def _get_field(context: dict[str, Any], field_path: str) -> Any:
    current: Any = context
    for part in field_path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def _is_empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _compare_values(left: Any, right: Any) -> int | None:
    if left is None or right is None:
        return None
    try:
        if isinstance(left, str) and isinstance(right, (int, float)):
            left = type(right)(left)
        if isinstance(right, str) and isinstance(left, (int, float)):
            right = type(left)(right)
        if left == right:
            return 0
        return -1 if left < right else 1
    except TypeError:
        return None


def evaluate_condition(context: dict[str, Any], condition: dict[str, Any]) -> bool:
    operator = condition.get("operator")
    if operator == "and":
        return all(evaluate_condition(context, item) for item in condition.get("conditions", []))
    if operator == "or":
        return any(evaluate_condition(context, item) for item in condition.get("conditions", []))
    if operator == "not":
        return not evaluate_condition(context, condition.get("condition", {}))

    field = condition.get("field")
    value = _get_field(context, field) if field else None

    if operator == "exists":
        return not _is_empty(value)
    if operator == "equals":
        return value == condition.get("value")
    if operator == "not_equals":
        return value != condition.get("value")
    if operator == "matches_regex":
        pattern = condition.get("pattern")
        if value is None or pattern is None:
            return False
        return re.search(pattern, str(value)) is not None
    if operator == "in_list":
        return value in condition.get("values", [])
    if operator == "not_in_list":
        return value not in condition.get("values", [])
    if operator in ("greater_than", "less_than", "greater_than_or_equal", "less_than_or_equal"):
        comparison = _compare_values(value, condition.get("value"))
        if comparison is None:
            return False
        if operator == "greater_than":
            return comparison > 0
        if operator == "less_than":
            return comparison < 0
        if operator == "greater_than_or_equal":
            return comparison >= 0
        if operator == "less_than_or_equal":
            return comparison <= 0

    raise ValueError(f"Unsupported operator: {operator}")


def _rule_triggered(condition: dict[str, Any], action: str, context: dict[str, Any]) -> bool:
    satisfied = evaluate_condition(context, condition)
    if action in ("FLAG", "REQUIRE_PA"):
        return satisfied
    if action in ("REJECT", "NOT_APPLICABLE"):
        return not satisfied
    return not satisfied


def evaluate_rule_set(
    *,
    prescription_id: Any,
    rule_set: dict[str, Any],
    context: dict[str, Any],
) -> ValidationResult:
    violations: list[RuleHit] = []
    warnings: list[RuleHit] = []
    rules = rule_set.get("rules", [])

    for rule in rules:
        action = rule.get("action", "REJECT")
        if not _rule_triggered(rule.get("condition", {}), action, context):
            continue
        hit = RuleHit(
            rule_id=rule["rule_id"],
            severity=rule.get("severity", "ERROR"),
            action=action,
            message=rule.get("message", rule.get("description", rule["rule_id"])),
        )
        if hit.severity == "WARNING" or action == "FLAG":
            warnings.append(hit)
        else:
            violations.append(hit)

    if violations:
        outcome = ValidationOutcome.REJECTED
        passed = False
    elif warnings:
        outcome = ValidationOutcome.VALID_WITH_WARNINGS
        passed = True
    else:
        outcome = ValidationOutcome.VALID
        passed = True

    return ValidationResult(
        prescription_id=prescription_id,
        rule_set_id=rule_set["rule_set_id"],
        rule_set_version=rule_set["version"],
        passed=passed,
        outcome=outcome,
        violations=violations,
        warnings=warnings,
        rules_evaluated=len(rules),
        evaluated_at=datetime.now(timezone.utc),
    )
