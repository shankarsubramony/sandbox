"""Shipping handoff with outbox and idempotent CRM submission."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx

from libs.outbox.outbox import OutboxIntent, OutboxWriter
from libs.schemas.shipping import ShippingHandoffRequest, ShippingLabel, ShippingRecord, ShippingStatus

from app.repositories.shipping_repo import ShippingRepository


class ShippingService:
    """Generates labels and submits to CRM with write-ahead outbox pattern."""

    def __init__(self, repository: ShippingRepository, outbox_dir, crm_base_url: str) -> None:
        self.repository = repository
        self.outbox = OutboxWriter(outbox_dir)
        self.crm_base_url = crm_base_url.rstrip("/")

    def _idempotency_key(self, prescription_id: UUID) -> str:
        return hashlib.sha256(f"{prescription_id}:ship".encode()).hexdigest()

    def handoff(self, request: ShippingHandoffRequest) -> ShippingRecord:
        """Execute idempotent shipping + CRM handoff."""
        key = request.idempotency_key or self._idempotency_key(request.prescription_id)
        existing = self.repository.get(str(request.prescription_id))
        if existing and existing.idempotency_key == key and existing.status == ShippingStatus.CONFIRMED:
            return existing

        now = datetime.now(timezone.utc)
        correlation_id = uuid4()
        if existing is None:
            record = ShippingRecord(
                command_id=uuid4(),
                prescription_id=request.prescription_id,
                idempotency_key=key,
                status=ShippingStatus.PENDING,
                external_correlation_id=correlation_id,
                attempts=0,
                created_at=now,
                updated_at=now,
            )
            existing = self.repository.save(record)

        intent = OutboxIntent(
            step="CRM_HANDOFF",
            idempotency_key=key,
            payload={
                "prescription_id": str(request.prescription_id),
                "patient_id": str(request.patient_id) if request.patient_id else None,
                "correlation_id": str(correlation_id),
            },
        )
        self.outbox.write(str(request.prescription_id), intent)

        label = ShippingLabel(tracking_number=f"1Z{str(request.prescription_id).replace('-', '')[:16].upper()}", carrier="UPS")
        existing.label = label
        existing.status = ShippingStatus.SENT
        existing.attempts += 1
        existing.last_attempt_at = now
        existing.updated_at = now
        self.repository.save(existing)

        try:
            resp = httpx.post(
                f"{self.crm_base_url}/v1/orders",
                json={
                    "prescription_id": str(request.prescription_id),
                    "patient_id": str(request.patient_id) if request.patient_id else None,
                    "tracking_number": label.tracking_number,
                    "carrier": label.carrier,
                    "correlation_id": str(correlation_id),
                },
                headers={"Idempotency-Key": key},
                timeout=10.0,
            )
            resp.raise_for_status()
            crm_data = resp.json()
            existing.crm_response = crm_data
            existing.status = ShippingStatus.CONFIRMED
            self.outbox.mark_completed(str(request.prescription_id), crm_data)
        except httpx.HTTPError:
            existing.status = ShippingStatus.UNKNOWN
        existing.updated_at = datetime.now(timezone.utc)
        return self.repository.save(existing)

    def get(self, prescription_id: UUID) -> ShippingRecord | None:
        return self.repository.get(str(prescription_id))

    def reconcile(self, prescription_id: UUID) -> ShippingRecord:
        """Re-query CRM for UNKNOWN status before retry."""
        record = self.repository.get(str(prescription_id))
        if record is None:
            raise KeyError(str(prescription_id))
        if record.status != ShippingStatus.UNKNOWN:
            return record
        try:
            resp = httpx.get(
                f"{self.crm_base_url}/v1/orders/by-correlation/{record.external_correlation_id}",
                timeout=10.0,
            )
            if resp.status_code == 200:
                record.crm_response = resp.json()
                record.status = ShippingStatus.CONFIRMED
            else:
                return self.handoff(
                    ShippingHandoffRequest(
                        prescription_id=prescription_id,
                        idempotency_key=record.idempotency_key,
                    )
                )
        except httpx.HTTPError:
            pass
        record.updated_at = datetime.now(timezone.utc)
        return self.repository.save(record)
