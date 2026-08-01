from __future__ import annotations

import hashlib
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


class ApiKeyAuth:
    def __init__(self, valid_keys: set[str]) -> None:
        self.valid_keys = valid_keys
        self.key_hashes = {hash_api_key(key): key for key in valid_keys}

    def validate(self, api_key: str | None) -> str:
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "MISSING_API_KEY",
                    "error_category": "NON_RETRYABLE",
                    "message": "X-API-Key header is required",
                },
            )
        key_hash = hash_api_key(api_key)
        if key_hash not in self.key_hashes:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "INVALID_API_KEY",
                    "error_category": "NON_RETRYABLE",
                    "message": "Invalid API key",
                },
            )
        return key_hash

    async def dependency(self, request: Request) -> str:
        api_key = request.headers.get("X-API-Key")
        return self.validate(api_key)


class RateLimiter:
    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.time()
        bucket = self._requests[key]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error_code": "RATE_LIMIT_EXCEEDED",
                    "error_category": "RETRYABLE",
                    "message": "Rate limit exceeded",
                },
            )
        bucket.append(now)
