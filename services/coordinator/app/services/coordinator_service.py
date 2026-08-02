"""End-to-end pipeline orchestration."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import httpx

from libs.schemas.audit import AuditLogRequest
from libs.schemas.eligibility import EligibilityVerifyRequest
from libs.schemas.prior_auth import PaEvaluateRequest, PaStatus
from libs.schemas.review import EnqueueReviewRequest, ReviewStatus
from libs.schemas.shipping import ShippingHandoffRequest, ShippingStatus
from libs.schemas.validation import ValidationOutcome
from libs.schemas.workflow import (
    OutboxEntry,
    PipelineStartRequest,
    WorkflowCheckpoint,
    WorkflowStatus,
    WorkflowStep,
)

from app.repositories.workflow_repo import WorkflowRepository


class CoordinatorService:
    """Runs the prescription pipeline step-by-step with checkpointing."""

    def __init__(
        self,
        repository: WorkflowRepository,
        prescriptions_dir: Path,
        services_config: Path,
        service_api_key: str,
        pa_wait_timeout: float,
    ) -> None:
        self.repository = repository
        self.prescriptions_dir = prescriptions_dir
        self.service_api_key = service_api_key
        self.pa_wait_timeout = pa_wait_timeout
        with services_config.open(encoding="utf-8") as handle:
            self.services: dict[str, str] = json.load(handle)

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": "dev-provider-key", "Content-Type": "application/json"}

    def _audit_headers(self) -> dict[str, str]:
        return {"X-API-Key": self.service_api_key, "Content-Type": "application/json"}

    def _load_prescription(self, prescription_id: UUID) -> dict:
        path = self.prescriptions_dir / f"{prescription_id}.json"
        if not path.exists():
            raise KeyError(f"Prescription {prescription_id} not found")
        return json.loads(path.read_text(encoding="utf-8"))

    def _audit(self, client: httpx.Client, prescription_id: UUID, event: str, **kwargs) -> None:
        url = self.services.get("audit")
        if not url:
            return
        try:
            client.post(
                f"{url}/v1/audit/log",
                json=AuditLogRequest(prescription_id=prescription_id, event=event, **kwargs).model_dump(mode="json"),
                headers=self._audit_headers(),
            )
        except httpx.HTTPError:
            pass

    def start(self, request: PipelineStartRequest) -> WorkflowCheckpoint:
        """Begin or resume idempotent pipeline execution."""
        existing = self.repository.get(str(request.prescription_id))
        if existing and existing.status == WorkflowStatus.COMPLETED:
            return existing
        if existing and existing.status == WorkflowStatus.WAITING:
            return existing

        now = datetime.now(timezone.utc)
        if existing is None:
            checkpoint = WorkflowCheckpoint(
                prescription_id=request.prescription_id,
                workflow_id=uuid4(),
                current_step=WorkflowStep.RECEIVED,
                status=WorkflowStatus.IN_PROGRESS,
                correlation_id=request.correlation_id,
                steps_completed=[],
                last_updated=now,
            )
            self.repository.save(checkpoint)
        else:
            checkpoint = existing

        return self._run_pipeline(checkpoint)

    def resume(self, prescription_id: UUID) -> WorkflowCheckpoint:
        """Continue pipeline after pharmacist approval."""
        checkpoint = self.repository.get(str(prescription_id))
        if checkpoint is None:
            raise KeyError(str(prescription_id))
        if checkpoint.status != WorkflowStatus.WAITING:
            return checkpoint
        checkpoint.status = WorkflowStatus.IN_PROGRESS
        checkpoint.current_step = WorkflowStep.PHARMACIST_APPROVED
        checkpoint.last_updated = datetime.now(timezone.utc)
        self.repository.save(checkpoint)
        return self._run_pipeline(checkpoint)

    def retry(self, prescription_id: UUID) -> WorkflowCheckpoint:
        """Retry a failed pipeline from the last checkpoint."""
        checkpoint = self.repository.get(str(prescription_id))
        if checkpoint is None:
            raise KeyError(str(prescription_id))
        checkpoint.status = WorkflowStatus.IN_PROGRESS
        checkpoint.retry_count += 1
        checkpoint.error_message = None
        checkpoint.last_updated = datetime.now(timezone.utc)
        self.repository.save(checkpoint)
        return self._run_pipeline(checkpoint)

    def get_status(self, prescription_id: UUID) -> WorkflowCheckpoint | None:
        return self.repository.get(str(prescription_id))

    def _run_pipeline(self, checkpoint: WorkflowCheckpoint) -> WorkflowCheckpoint:
        """Execute remaining pipeline steps synchronously."""
        prescription_id = checkpoint.prescription_id
        try:
            rx = self._load_prescription(prescription_id)
        except KeyError as exc:
            checkpoint.status = WorkflowStatus.FAILED
            checkpoint.error_message = str(exc)
            checkpoint.last_updated = datetime.now(timezone.utc)
            return self.repository.save(checkpoint)

        with httpx.Client(timeout=30.0) as client:
            self._audit(client, prescription_id, "PIPELINE_STARTED", new_status="IN_PROGRESS")

            if WorkflowStep.VALIDATED.value not in checkpoint.steps_completed:
                checkpoint = self._step_validate(client, checkpoint, rx)
                if checkpoint.status in (WorkflowStatus.FAILED, WorkflowStatus.REJECTED):
                    return checkpoint

            if WorkflowStep.PATIENT_RESOLVED.value not in checkpoint.steps_completed:
                checkpoint = self._step_patient(client, checkpoint, rx)
                if checkpoint.status == WorkflowStatus.FAILED:
                    return checkpoint

            if WorkflowStep.ELIGIBILITY_CHECK.value not in checkpoint.steps_completed:
                checkpoint = self._step_eligibility(client, checkpoint, rx)
                if checkpoint.status in (WorkflowStatus.FAILED, WorkflowStatus.REJECTED):
                    return checkpoint

            if WorkflowStep.PA_EVALUATED.value not in checkpoint.steps_completed:
                checkpoint = self._step_pa(client, checkpoint, rx)
                if checkpoint.status in (WorkflowStatus.FAILED, WorkflowStatus.REJECTED):
                    return checkpoint

            if WorkflowStep.PENDING_REVIEW.value not in checkpoint.steps_completed:
                checkpoint = self._step_review_enqueue(client, checkpoint, rx)
                if checkpoint.status == WorkflowStatus.WAITING:
                    return checkpoint

            if checkpoint.status == WorkflowStatus.WAITING:
                review = self._get_review(client, prescription_id)
                if review and review.get("status") == ReviewStatus.APPROVED.value:
                    checkpoint.status = WorkflowStatus.IN_PROGRESS
                    checkpoint.current_step = WorkflowStep.PHARMACIST_APPROVED
                    checkpoint.steps_completed.append(WorkflowStep.PHARMACIST_APPROVED.value)
                else:
                    return checkpoint

            if WorkflowStep.SHIPPED.value not in checkpoint.steps_completed:
                checkpoint = self._step_shipping(client, checkpoint)
                if checkpoint.status == WorkflowStatus.FAILED:
                    return checkpoint

            checkpoint.status = WorkflowStatus.COMPLETED
            checkpoint.current_step = WorkflowStep.SHIPPED
            checkpoint.last_updated = datetime.now(timezone.utc)
            self._audit(client, prescription_id, "PIPELINE_COMPLETED", new_status="SHIPPED")
            return self.repository.save(checkpoint)

    def _step_validate(self, client: httpx.Client, checkpoint: WorkflowCheckpoint, rx: dict) -> WorkflowCheckpoint:
        url = self.services["validation"]
        resp = client.post(f"{url}/v1/validation/validate", json={"prescription_id": str(checkpoint.prescription_id)}, headers=self._headers())
        if resp.status_code == 404:
            checkpoint.status = WorkflowStatus.FAILED
            checkpoint.error_message = "Prescription not found for validation"
            return self.repository.save(checkpoint)
        result = resp.json()
        checkpoint.context["validation"] = result
        if result.get("outcome") == ValidationOutcome.REJECTED.value:
            checkpoint.status = WorkflowStatus.REJECTED
            checkpoint.error_message = "Validation rejected"
            self._audit(client, checkpoint.prescription_id, "VALIDATION_REJECTED", details=result)
            return self.repository.save(checkpoint)
        checkpoint.steps_completed.extend([WorkflowStep.VALIDATING.value, WorkflowStep.VALIDATED.value])
        checkpoint.current_step = WorkflowStep.VALIDATED
        checkpoint.last_updated = datetime.now(timezone.utc)
        self._audit(client, checkpoint.prescription_id, "VALIDATION_COMPLETED", details={"outcome": result.get("outcome")})
        return self.repository.save(checkpoint)

    def _step_patient(self, client: httpx.Client, checkpoint: WorkflowCheckpoint, rx: dict) -> WorkflowCheckpoint:
        url = self.services["patient"]
        payload = {
            "patient": rx.get("patient"),
            "prescription_id": str(checkpoint.prescription_id),
        }
        resp = client.post(f"{url}/v1/patients/find-or-create", json=payload, headers=self._headers())
        resp.raise_for_status()
        patient = resp.json().get("patient", resp.json())
        checkpoint.context["patient_id"] = patient.get("patient_id")
        checkpoint.steps_completed.append(WorkflowStep.PATIENT_RESOLVED.value)
        checkpoint.current_step = WorkflowStep.PATIENT_RESOLVED
        checkpoint.last_updated = datetime.now(timezone.utc)
        return self.repository.save(checkpoint)

    def _step_eligibility(self, client: httpx.Client, checkpoint: WorkflowCheckpoint, rx: dict) -> WorkflowCheckpoint:
        url = self.services["eligibility"]
        drug = rx.get("drug", {})
        req = EligibilityVerifyRequest(
            prescription_id=checkpoint.prescription_id,
            patient_id=UUID(checkpoint.context["patient_id"]),
            drug_ndc=drug.get("ndc", ""),
            payer_id=checkpoint.context.get("payer_id"),
        )
        resp = client.post(f"{url}/v1/eligibility/verify", json=req.model_dump(mode="json"), headers=self._headers())
        resp.raise_for_status()
        result = resp.json()
        checkpoint.context["eligibility"] = result
        if result.get("status") == "NOT_COVERED":
            checkpoint.status = WorkflowStatus.REJECTED
            checkpoint.error_message = "Not covered"
            return self.repository.save(checkpoint)
        checkpoint.steps_completed.append(WorkflowStep.ELIGIBILITY_CHECK.value)
        checkpoint.current_step = WorkflowStep.ELIGIBILITY_CHECK
        checkpoint.last_updated = datetime.now(timezone.utc)
        return self.repository.save(checkpoint)

    def _step_pa(self, client: httpx.Client, checkpoint: WorkflowCheckpoint, rx: dict) -> WorkflowCheckpoint:
        url = self.services["prior_auth"]
        elig = checkpoint.context.get("eligibility", {})
        pbm_pa = False
        for pbm in elig.get("pbm_responses", []):
            if pbm.get("prior_auth_required"):
                pbm_pa = True
                break
        req = PaEvaluateRequest(
            prescription_id=checkpoint.prescription_id,
            patient_id=UUID(checkpoint.context["patient_id"]) if checkpoint.context.get("patient_id") else None,
            prescription_context=rx,
            pbm_prior_auth_required=pbm_pa,
        )
        resp = client.post(f"{url}/v1/prior-auth/evaluate", json=req.model_dump(mode="json"), headers=self._headers())
        resp.raise_for_status()
        case = resp.json()
        checkpoint.context["pa"] = case

        if case.get("status") == PaStatus.PENDING.value:
            deadline = time.time() + self.pa_wait_timeout
            while time.time() < deadline:
                poll = client.get(f"{url}/v1/prior-auth/{checkpoint.prescription_id}", headers=self._headers())
                case = poll.json()
                if case.get("status") != PaStatus.PENDING.value:
                    break
                time.sleep(0.2)
            checkpoint.context["pa"] = case

        if case.get("status") == PaStatus.DENIED.value:
            checkpoint.status = WorkflowStatus.REJECTED
            checkpoint.error_message = "PA denied"
            return self.repository.save(checkpoint)

        checkpoint.steps_completed.append(WorkflowStep.PA_EVALUATED.value)
        checkpoint.current_step = WorkflowStep.PA_EVALUATED
        checkpoint.last_updated = datetime.now(timezone.utc)
        return self.repository.save(checkpoint)

    def _step_review_enqueue(self, client: httpx.Client, checkpoint: WorkflowCheckpoint, rx: dict) -> WorkflowCheckpoint:
        url = self.services["review"]
        validation = checkpoint.context.get("validation", {})
        warnings = [w.get("rule_id") for w in validation.get("warnings", [])]
        snap = {
            "patient_last_name": rx.get("patient", {}).get("last_name"),
            "drug_name": rx.get("drug", {}).get("name"),
            "warnings": warnings,
            "validation_outcome": validation.get("outcome"),
            "eligibility_status": checkpoint.context.get("eligibility", {}).get("status"),
            "pa_status": checkpoint.context.get("pa", {}).get("status"),
        }
        req = EnqueueReviewRequest(prescription_id=checkpoint.prescription_id, evidence_snapshot=snap)
        resp = client.post(f"{url}/v1/review/enqueue", json=req.model_dump(mode="json"), headers=self._headers())
        resp.raise_for_status()
        review = resp.json()
        checkpoint.context["review"] = review
        checkpoint.steps_completed.append(WorkflowStep.PENDING_REVIEW.value)
        checkpoint.current_step = WorkflowStep.PENDING_REVIEW
        if review.get("status") == ReviewStatus.PENDING.value:
            checkpoint.status = WorkflowStatus.WAITING
        checkpoint.last_updated = datetime.now(timezone.utc)
        return self.repository.save(checkpoint)

    def _get_review(self, client: httpx.Client, prescription_id: UUID) -> dict | None:
        url = self.services["review"]
        try:
            resp = client.get(f"{url}/v1/review/{prescription_id}", headers=self._headers())
            if resp.status_code == 200:
                return resp.json()
        except httpx.HTTPError:
            pass
        return None

    def _step_shipping(self, client: httpx.Client, checkpoint: WorkflowCheckpoint) -> WorkflowCheckpoint:
        url = self.services["shipping"]
        patient_id = checkpoint.context.get("patient_id")
        req = ShippingHandoffRequest(
            prescription_id=checkpoint.prescription_id,
            patient_id=UUID(patient_id) if patient_id else None,
        )
        resp = client.post(f"{url}/v1/shipping/handoff", json=req.model_dump(mode="json"), headers=self._headers())
        resp.raise_for_status()
        shipping = resp.json()
        checkpoint.context["shipping"] = shipping
        if shipping.get("status") != ShippingStatus.CONFIRMED.value:
            checkpoint.status = WorkflowStatus.UNKNOWN_OUTCOME
            return self.repository.save(checkpoint)
        checkpoint.steps_completed.extend([WorkflowStep.SHIPPING.value, WorkflowStep.SHIPPED.value])
        checkpoint.current_step = WorkflowStep.SHIPPED
        checkpoint.last_updated = datetime.now(timezone.utc)
        self._audit(client, checkpoint.prescription_id, "SHIPPED", details=shipping)
        return self.repository.save(checkpoint)
