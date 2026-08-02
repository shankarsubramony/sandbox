"""Mock PBM Service — Phase 5 (port 8101).

Simulates three Pharmacy Benefit Managers (Express Scripts, CVS Caremark, OptumRx)
via URL path prefixes on a single FastAPI app.
"""

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

router = APIRouter()


class EligibilityRequest(BaseModel):
    member_id: str | None = None
    payer_id: str | None = None
    drug_ndc: str


class EligibilityResponse(BaseModel):
    pbm_id: str
    status: str
    copay: float | None = None
    prior_auth_required: bool = False
    message: str | None = None


PBM_CONFIG = {
    "express-scripts": {"payer_ids": ["ESRX", "EXPRESS"], "copay": 25.0},
    "cvs-caremark": {"payer_ids": ["CVS", "CAREMARK"], "copay": 30.0},
    "optumrx": {"payer_ids": ["OPTUM", "UHC"], "copay": 20.0},
}

SPECIALTY_NDC_PREFIXES = ("0074", "5840", "5789")


def _check_eligibility(pbm_id: str, payload: EligibilityRequest) -> EligibilityResponse:
    """Return COVERED for most drugs; Humira-like NDCs require prior auth."""
    ndc_digits = payload.drug_ndc.replace("-", "").replace(" ", "")
    pa_required = any(ndc_digits.startswith(prefix) for prefix in SPECIALTY_NDC_PREFIXES)
    config = PBM_CONFIG[pbm_id]
    if payload.payer_id and payload.payer_id.upper() not in config["payer_ids"]:
        return EligibilityResponse(
            pbm_id=pbm_id,
            status="NOT_COVERED",
            message="Member not found for this PBM",
        )
    return EligibilityResponse(
        pbm_id=pbm_id,
        status="COVERED",
        copay=config["copay"],
        prior_auth_required=pa_required,
        message="Coverage verified",
    )


for pbm_slug in PBM_CONFIG:

    @router.post(f"/{pbm_slug}/v1/eligibility/check", response_model=EligibilityResponse)
    async def check(payload: EligibilityRequest, pbm: str = pbm_slug) -> EligibilityResponse:
        return _check_eligibility(pbm, payload)


app = FastAPI(title="Mock PBM Service")
app.include_router(router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
