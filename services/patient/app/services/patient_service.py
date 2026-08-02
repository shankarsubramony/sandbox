"""Patient find-or-create business logic — Phase 3."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from libs.matching.patient_match import first_name_matches, primary_key
from libs.schemas.patient import FindOrCreateRequest, FindOrCreateResponse, MatchStatus, PatientRecord

from app.repositories.patient_repo import PatientRepository


class PatientService:
    """Matches incoming prescription demographics to existing patients or creates new ones."""

    def __init__(self, repository: PatientRepository) -> None:
        self.repository = repository

    def find_or_create(self, request: FindOrCreateRequest) -> FindOrCreateResponse:
        """Find an existing patient or create a new profile.

        Step 1: Build primary key (last name + DOB + sex).
        Step 2: Collect all patients sharing that primary key.
        Step 3: If none, create new patient.
        Step 4: If one clear first-name match, return existing.
        Step 5: If ambiguous, create with MATCH_CONFLICT flag for pharmacist review.
        """
        key = primary_key(request.patient.last_name, request.patient.date_of_birth, request.patient.sex)
        candidates = [
            record
            for record in self.repository.list_all()
            if primary_key(record.last_name, record.date_of_birth, record.sex) == key
        ]

        if not candidates:
            return FindOrCreateResponse(
                patient=self._create_record(request, MatchStatus.CREATED),
                match_status=MatchStatus.CREATED,
            )

        # Exact first-name matches (including fuzzy distance <= 2)
        strong = [c for c in candidates if first_name_matches(c.first_name, request.patient.first_name)]
        if len(strong) == 1:
            return FindOrCreateResponse(patient=strong[0], match_status=MatchStatus.MATCHED)

        # Multiple possible matches — create new record but flag conflict
        return FindOrCreateResponse(
            patient=self._create_record(request, MatchStatus.MATCH_CONFLICT),
            match_status=MatchStatus.MATCH_CONFLICT,
        )

    def get(self, patient_id: UUID) -> PatientRecord | None:
        return self.repository.get(patient_id)

    def search(self, last_name: str | None = None) -> list[PatientRecord]:
        records = self.repository.list_all()
        if last_name:
            target = last_name.strip().lower()
            records = [r for r in records if r.last_name.strip().lower() == target]
        return records

    def _create_record(self, request: FindOrCreateRequest, status: MatchStatus) -> PatientRecord:
        now = datetime.now(timezone.utc)
        record = PatientRecord(
            patient_id=uuid4(),
            version=1,
            first_name=request.patient.first_name,
            last_name=request.patient.last_name,
            date_of_birth=request.patient.date_of_birth,
            sex=request.patient.sex,
            insurance=request.insurance,
            shipping_address=request.shipping_address,
            match_status=status,
            created_at=now,
            updated_at=now,
        )
        return self.repository.save(record)
