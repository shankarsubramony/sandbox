"""Mock CRM Service — Phase 5 (port 8104).

Accepts shipping order submissions idempotently for demo pipeline handoff.
"""

from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Mock CRM Service")

_orders: dict[str, dict] = {}


class CrmOrderRequest(BaseModel):
    prescription_id: str
    patient_id: str | None = None
    tracking_number: str | None = None
    carrier: str = "UPS"
    correlation_id: str | None = None


class CrmOrderResponse(BaseModel):
    order_id: str
    status: str = "CONFIRMED"
    prescription_id: str
    tracking_number: str | None = None


@app.post("/v1/orders", response_model=CrmOrderResponse)
async def create_order(
    payload: CrmOrderRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> CrmOrderResponse:
    """Create a CRM order; replays same idempotency key return stored result."""
    key = idempotency_key or payload.prescription_id
    if key in _orders:
        return CrmOrderResponse(**_orders[key])
    order_id = f"CRM-{payload.prescription_id[:8]}"
    response = CrmOrderResponse(
        order_id=order_id,
        status="CONFIRMED",
        prescription_id=payload.prescription_id,
        tracking_number=payload.tracking_number,
    )
    _orders[key] = response.model_dump()
    return response


@app.get("/v1/orders/by-correlation/{correlation_id}", response_model=CrmOrderResponse)
async def get_by_correlation(correlation_id: str) -> CrmOrderResponse:
    """Look up order by external correlation id for reconciliation."""
    for stored in _orders.values():
        if stored.get("correlation_id") == correlation_id:
            return CrmOrderResponse(**stored)
    raise HTTPException(status_code=404, detail="Order not found")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
