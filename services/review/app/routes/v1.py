"""Review Service HTTP routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from libs.auth.jwt_auth import JwtAuth, TokenResponse
from libs.schemas.review import EnqueueReviewRequest, ReviewActionRequest, ReviewQueueItem, ReviewTask

from app.deps import get_jwt_auth, get_review_service, require_api_key
from app.services.review_service import ReviewService
from pydantic import BaseModel

router = APIRouter(prefix="/v1/review")


class LoginRequest(BaseModel):
    """Pharmacist login credentials (dev only)."""

    username: str
    password: str


async def require_pharmacist(request: Request, jwt_auth: JwtAuth = Depends(get_jwt_auth)) -> str:
    """Require valid pharmacist JWT from Authorization header."""
    return await jwt_auth.require_pharmacist(request)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, jwt_auth: JwtAuth = Depends(get_jwt_auth)) -> TokenResponse:
    """Authenticate pharmacist and return JWT (dev: pharmacist/pharmacist)."""
    token = jwt_auth.authenticate_pharmacist(payload.username, payload.password)
    if token is None:
        raise HTTPException(status_code=401, detail={"error_code": "INVALID_CREDENTIALS", "message": "Login failed"})
    return token


@router.post("/enqueue", response_model=ReviewTask)
async def enqueue(
    payload: EnqueueReviewRequest,
    _: str = Depends(require_api_key),
    service: ReviewService = Depends(get_review_service),
) -> ReviewTask:
    """Internal: add prescription to review queue."""
    return service.enqueue(payload)


@router.get("/queue", response_model=list[ReviewQueueItem])
async def get_queue(
    _: str = Depends(require_pharmacist),
    service: ReviewService = Depends(get_review_service),
) -> list[ReviewQueueItem]:
    """List prescriptions awaiting pharmacist review."""
    return service.get_queue()


@router.get("/{prescription_id}", response_model=ReviewTask)
async def get_review(
    prescription_id: UUID,
    _: str = Depends(require_api_key),
    service: ReviewService = Depends(get_review_service),
) -> ReviewTask:
    """Get full review context for a prescription."""
    task = service.get_task(prescription_id)
    if task is None:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "Review task not found"})
    return task


@router.post("/{prescription_id}/approve", response_model=ReviewTask)
async def approve(
    prescription_id: UUID,
    payload: ReviewActionRequest,
    if_match: int | None = Header(default=None, alias="If-Match"),
    pharmacist_id: str = Depends(require_pharmacist),
    service: ReviewService = Depends(get_review_service),
) -> ReviewTask:
    """Approve prescription for shipping (requires If-Match version header)."""
    if if_match is None:
        raise HTTPException(status_code=428, detail={"error_code": "PRECONDITION_REQUIRED", "message": "If-Match required"})
    try:
        return service.approve(prescription_id, if_match, pharmacist_id, payload.notes)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "Not found"}) from None
    except ValueError as exc:
        if str(exc) == "VERSION_CONFLICT":
            raise HTTPException(status_code=409, detail={"error_code": "VERSION_CONFLICT", "message": "Stale version"}) from None
        raise HTTPException(status_code=400, detail={"message": str(exc)}) from None


@router.post("/{prescription_id}/reject", response_model=ReviewTask)
async def reject(
    prescription_id: UUID,
    payload: ReviewActionRequest,
    if_match: int | None = Header(default=None, alias="If-Match"),
    pharmacist_id: str = Depends(require_pharmacist),
    service: ReviewService = Depends(get_review_service),
) -> ReviewTask:
    """Reject prescription with optional notes."""
    if if_match is None:
        raise HTTPException(status_code=428, detail={"error_code": "PRECONDITION_REQUIRED", "message": "If-Match required"})
    try:
        return service.reject(prescription_id, if_match, pharmacist_id, payload.notes)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": "Not found"}) from None
    except ValueError as exc:
        if str(exc) == "VERSION_CONFLICT":
            raise HTTPException(status_code=409, detail={"error_code": "VERSION_CONFLICT", "message": "Stale version"}) from None
        raise HTTPException(status_code=400, detail={"message": str(exc)}) from None
