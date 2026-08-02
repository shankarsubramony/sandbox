from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class ValidationOutcome(str, Enum):
    VALID = "VALID"
    VALID_WITH_WARNINGS = "VALID_WITH_WARNINGS"
    REJECTED = "REJECTED"


class RuleHit(BaseModel):
    rule_id: str
    severity: str
    action: str
    message: str


class ValidationResult(BaseModel):
    prescription_id: UUID
    rule_set_id: str
    rule_set_version: str
    passed: bool
    outcome: ValidationOutcome
    violations: list[RuleHit] = Field(default_factory=list)
    warnings: list[RuleHit] = Field(default_factory=list)
    rules_evaluated: int
    evaluated_at: datetime
