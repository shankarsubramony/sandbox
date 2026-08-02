"""Eligibility verification — PBM fan-out and aggregation."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import httpx

from libs.schemas.eligibility import (
    CoverageStatus,
    EligibilityResult,
    EligibilityVerifyRequest,
    PbmResponse,
)

from app.repositories.eligibility_repo import EligibilityRepository

PBM_SLUGS = ["express-scripts", "cvs-caremark", "optumrx"]
PAYER_TO_PBM = {"ESRX": "express-scripts", "CVS": "cvs-caremark", "OPTUM": "optumrx"}


class EligibilityService:
    """Queries mock PBMs and picks a deterministic coverage outcome."""

    def __init__(self, repository: EligibilityRepository, pbm_base_url: str, timeout: float) -> None:
        self.repository = repository
        self.pbm_base_url = pbm_base_url.rstrip("/")
        self.timeout = timeout

    def _idempotency_key(self, request: EligibilityVerifyRequest) -> str:
        if request.idempotency_key:
            return request.idempotency_key
        raw = f"{request.prescription_id}:{request.patient_id}:{request.drug_ndc}"
        return hashlib.sha256(raw.encode()).hexdigest()

    async def verify(self, request: EligibilityVerifyRequest) -> EligibilityResult:
        """Fan out to PBMs, aggregate, and store (idempotent on same key)."""
        key = self._idempotency_key(request)
        existing = self.repository.get(str(request.prescription_id))
        if existing and existing.idempotency_key == key:
            return existing

        targets = [PAYER_TO_PBM[request.payer_id.upper()]] if request.payer_id and request.payer_id.upper() in PAYER_TO_PBM else PBM_SLUGS
        responses: list[PbmResponse] = []

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for slug in targets:
                url = f"{self.pbm_base_url}/{slug}/v1/eligibility/check"
                try:
                    resp = await client.post(
                        url,
                        json={
                            "member_id": request.member_id,
                            "payer_id": request.payer_id,
                            "drug_ndc": request.drug_ndc,
                        },
                    )
                    data = resp.json()
                    responses.append(
                        PbmResponse(
                            pbm_id=data.get("pbm_id", slug),
                            payer_id=request.payer_id,
                            status=CoverageStatus(data.get("status", "UNKNOWN")),
                            copay=data.get("copay"),
                            prior_auth_required=data.get("prior_auth_required", False),
                            message=data.get("message"),
                            raw=data,
                        )
                    )
                except httpx.HTTPError as exc:
                    responses.append(
                        PbmResponse(
                            pbm_id=slug,
                            status=CoverageStatus.UNKNOWN,
                            message=str(exc),
                        )
                    )

        status, selected = self._aggregate(request.payer_id, responses)
        result = EligibilityResult(
            prescription_id=request.prescription_id,
            patient_id=request.patient_id,
            status=status,
            selected_pbm=selected,
            pbm_responses=responses,
            idempotency_key=key,
            verified_at=datetime.now(timezone.utc),
        )
        return self.repository.save(result)

    def _aggregate(self, payer_id: str | None, responses: list[PbmResponse]) -> tuple[CoverageStatus, str | None]:
        """Apply deterministic payer-selection rules from architecture v1.1."""
        covered = [r for r in responses if r.status == CoverageStatus.COVERED]
        if payer_id and payer_id.upper() in PAYER_TO_PBM:
            mapped = PAYER_TO_PBM[payer_id.upper()]
            match = next((r for r in covered if r.pbm_id == mapped or mapped in r.pbm_id), None)
            if match:
                return CoverageStatus.COVERED, match.pbm_id
        if len(covered) == 1:
            return CoverageStatus.COVERED, covered[0].pbm_id
        if len(covered) > 1:
            return CoverageStatus.COVERAGE_CONFLICT, None
        pending = [r for r in responses if r.status == CoverageStatus.PENDING]
        if pending:
            return CoverageStatus.PENDING, None
        if responses and all(r.status == CoverageStatus.NOT_COVERED for r in responses):
            return CoverageStatus.NOT_COVERED, None
        return CoverageStatus.UNKNOWN, None

    def get_result(self, prescription_id: str) -> EligibilityResult | None:
        return self.repository.get(prescription_id)
