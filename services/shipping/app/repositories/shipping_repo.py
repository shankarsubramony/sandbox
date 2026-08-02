"""Shipping record persistence."""

from pathlib import Path

from libs.json_repository import JsonRepository
from libs.schemas.shipping import ShippingRecord


class ShippingRepository:
    """Stores shipping command records keyed by prescription id."""

    def __init__(self, directory: Path) -> None:
        self._repo = JsonRepository(directory, ShippingRecord)

    def get(self, prescription_id: str) -> ShippingRecord | None:
        return self._repo.get(prescription_id)

    def save(self, record: ShippingRecord) -> ShippingRecord:
        return self._repo.save(record, str(record.prescription_id))
