from typing import Any

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    error_code: str
    error_category: str
    message: str
    correlation_id: str | None = None
    details: dict[str, Any] = {}
