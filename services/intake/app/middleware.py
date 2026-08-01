from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

MAX_BODY_BYTES = 1_048_576


class MaxBodySizeMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES) -> None:
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.method in ("POST", "PUT", "PATCH"):
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    if int(content_length) > self.max_bytes:
                        correlation_id = getattr(request.state, "correlation_id", None)
                        return JSONResponse(
                            status_code=413,
                            content={
                                "error_code": "PAYLOAD_TOO_LARGE",
                                "error_category": "NON_RETRYABLE",
                                "message": "Request body exceeds maximum size of 1MB",
                                "correlation_id": correlation_id,
                            },
                        )
                except ValueError:
                    pass
        return await call_next(request)
