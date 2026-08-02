"""Rules Service HTTP routes."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.deps import get_rate_limiter, get_rules_service, require_api_key
from app.services.rules_service import RulesService

router = APIRouter(prefix="/v1/rules")


@router.get("/{rule_set_id}")
async def get_rule_set(
    rule_set_id: str,
    version: str | None = Query(default=None),
    _: str = Depends(require_api_key),
    service: RulesService = Depends(get_rules_service),
) -> dict[str, Any]:
    """Retrieve a rule set definition."""
    result = service.get(rule_set_id, version)
    if result is None:
        raise HTTPException(status_code=404, detail={"error_code": "RULE_SET_NOT_FOUND", "message": "Not found"})
    return result


@router.put("/{rule_set_id}")
async def update_rule_set(
    rule_set_id: str,
    payload: dict[str, Any],
    _: str = Depends(require_api_key),
    rate_limiter=Depends(get_rate_limiter),
    service: RulesService = Depends(get_rules_service),
) -> dict[str, Any]:
    """Update a rule set (admin only in production)."""
    rate_limiter.check("rules")
    return service.update(rule_set_id, payload)


@router.get("/{rule_set_id}/versions")
async def list_versions(
    rule_set_id: str,
    _: str = Depends(require_api_key),
    service: RulesService = Depends(get_rules_service),
) -> dict[str, list[str]]:
    """List available versions for a rule set."""
    return {"versions": service.list_versions(rule_set_id)}
