"""Prior authorization evaluation and auto-approve workflow."""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from libs.rules_engine.enrichment import enrich_prescription_context
from libs.rules_engine.evaluator import evaluate_rule_set
from libs.rules_engine.loader import load_rule_set
from libs.schemas.prior_auth import PaCase, PaEvaluateRequest, PaStatus

from app.repositories.pa_repo import PriorAuthRepository


def _enrich_for_pa(context: dict) -> dict:
    """Add drug name normalization required by prior_auth_v1 rules."""
    enriched = enrich_prescription_context(context)
    drug = context.get("drug") or {}
    name = str(drug.get("name", "")).strip().lower()
    enriched.setdefault("_derived", {}).setdefault("drug", {})["name_normalized"] = name
    ndc = str(drug.get("ndc", "")).replace("-", "")
    enriched["_derived"]["drug"]["ndc_normalized"] = ndc
    return enriched


class PriorAuthService:
    """Evaluates PA rules and manages case lifecycle including mock auto-approve."""

    def __init__(
        self,
        repository: PriorAuthRepository,
        rules_dir: Path,
        rule_set_id: str,
        rule_set_version: str,
        auto_approve_seconds: float,
    ) -> None:
        self.repository = repository
        self.rules_dir = rules_dir
        self.rule_set_id = rule_set_id
        self.rule_set_version = rule_set_version
        self.auto_approve_seconds = auto_approve_seconds
        self._timers: dict[str, threading.Timer] = {}

    def evaluate(self, request: PaEvaluateRequest) -> PaCase:
        """Evaluate PA rules; create PENDING case and schedule auto-approve if required."""
        existing = self.repository.get(str(request.prescription_id))
        if existing:
            return existing

        context = _enrich_for_pa(request.prescription_context)
        rule_set = load_rule_set(self.rules_dir, self.rule_set_id, self.rule_set_version)
        result = evaluate_rule_set(
            prescription_id=request.prescription_id,
            rule_set=rule_set,
            context=context,
        )
        pa_hits = [h for h in result.violations + result.warnings if h.action == "REQUIRE_PA"]
        pa_required = len(pa_hits) > 0 or request.pbm_prior_auth_required
        now = datetime.now(timezone.utc)

        if not pa_required:
            case = PaCase(
                prescription_id=request.prescription_id,
                case_id=uuid4(),
                status=PaStatus.NOT_REQUIRED,
                required=False,
                rule_hits=[],
                created_at=now,
                updated_at=now,
            )
            return self.repository.save(case)

        case = PaCase(
            prescription_id=request.prescription_id,
            case_id=uuid4(),
            status=PaStatus.PENDING,
            required=True,
            rule_hits=[hit.model_dump() for hit in pa_hits],
            created_at=now,
            updated_at=now,
        )
        saved = self.repository.save(case)
        self._schedule_auto_approve(str(request.prescription_id))
        return saved

    def _schedule_auto_approve(self, prescription_id: str) -> None:
        """Background thread: auto-approve PENDING cases after configured delay."""

        def _approve() -> None:
            time.sleep(self.auto_approve_seconds)
            case = self.repository.get(prescription_id)
            if case and case.status == PaStatus.PENDING:
                case.status = PaStatus.APPROVED
                case.decision_notes = "Auto-approved by mock PA workflow"
                case.decided_at = datetime.now(timezone.utc)
                case.updated_at = case.decided_at
                self.repository.save(case)

        if prescription_id in self._timers:
            self._timers[prescription_id].cancel()
        timer = threading.Timer(self.auto_approve_seconds, _approve)
        timer.daemon = True
        timer.start()
        self._timers[prescription_id] = timer

    def get(self, prescription_id: UUID) -> PaCase | None:
        return self.repository.get(str(prescription_id))

    def approve(self, prescription_id: UUID, notes: str | None = None) -> PaCase:
        """Manually approve a PA case (admin override)."""
        case = self.repository.get(str(prescription_id))
        if case is None:
            raise KeyError(str(prescription_id))
        case.status = PaStatus.APPROVED
        case.decision_notes = notes or "Manually approved"
        case.decided_at = datetime.now(timezone.utc)
        case.updated_at = case.decided_at
        return self.repository.save(case)

    def deny(self, prescription_id: UUID, notes: str | None = None) -> PaCase:
        """Manually deny a PA case."""
        case = self.repository.get(str(prescription_id))
        if case is None:
            raise KeyError(str(prescription_id))
        case.status = PaStatus.DENIED
        case.decision_notes = notes or "Manually denied"
        case.decided_at = datetime.now(timezone.utc)
        case.updated_at = case.decided_at
        return self.repository.save(case)

    def wait_for_resolution(self, prescription_id: UUID, timeout: float = 60.0) -> PaCase | None:
        """Poll until PA is no longer PENDING (used in tests and coordinator)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            case = self.get(prescription_id)
            if case and case.status != PaStatus.PENDING:
                return case
            time.sleep(0.1)
        return self.get(prescription_id)
