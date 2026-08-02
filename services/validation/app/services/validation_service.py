from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from libs.rules_engine.enrichment import enrich_prescription_context
from libs.rules_engine.evaluator import evaluate_rule_set
from libs.rules_engine.loader import load_rule_set
from libs.schemas.prescription import PrescriptionRecord
from libs.schemas.validation import ValidationResult

from app.repositories.prescription_reader import PrescriptionReader
from app.repositories.validation_repo import ValidationRepository
from app.services.duplicate_detection import is_duplicate_suspected


class ValidationService:
    def __init__(
        self,
        rules_dir: Path,
        validation_repo: ValidationRepository,
        prescription_reader: PrescriptionReader,
        *,
        rule_set_id: str = "prescription_validation_v1",
        rule_set_version: str = "1.0.0",
    ) -> None:
        self.rules_dir = rules_dir
        self.validation_repo = validation_repo
        self.prescription_reader = prescription_reader
        self.rule_set_id = rule_set_id
        self.rule_set_version = rule_set_version
        self._rule_set = load_rule_set(rules_dir, rule_set_id, rule_set_version)

    def evaluate_context(
        self,
        context: dict[str, Any],
        *,
        prescription_id: UUID | None = None,
        persist: bool = True,
    ) -> ValidationResult:
        rx_id = prescription_id or uuid4()
        others = self.prescription_reader.list_all()
        duplicate = is_duplicate_suspected(
            context,
            others,
            exclude_prescription_id=rx_id,
        )
        enriched = enrich_prescription_context(context, is_duplicate_suspected=duplicate)
        result = evaluate_rule_set(
            prescription_id=rx_id,
            rule_set=self._rule_set,
            context=enriched,
        )
        if persist:
            self.validation_repo.save(result)
        return result

    def evaluate_prescription(
        self,
        prescription: PrescriptionRecord,
        *,
        persist: bool = True,
    ) -> ValidationResult:
        return self.evaluate_context(
            prescription.model_dump(mode="json"),
            prescription_id=prescription.prescription_id,
            persist=persist,
        )

    def validate_by_id(self, prescription_id: UUID) -> ValidationResult:
        existing = self.validation_repo.get(prescription_id)
        if existing is not None:
            return existing
        prescription = self.prescription_reader.get(prescription_id)
        if prescription is None:
            raise KeyError(str(prescription_id))
        return self.evaluate_prescription(prescription)

    def get_result(self, prescription_id: UUID) -> ValidationResult | None:
        return self.validation_repo.get(prescription_id)
