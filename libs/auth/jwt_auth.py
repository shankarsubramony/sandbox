"""JWT authentication — Phase 6.

Provides login tokens for pharmacists and service-to-service JWT validation.
In development, username pharmacist / password pharmacist yields a short-lived token.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import HTTPException, Request, status
from pydantic import BaseModel


class TokenResponse(BaseModel):
    """Returned after successful login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class JwtAuth:
    """Creates and validates JSON Web Tokens for pharmacists and internal services."""

    def __init__(
        self,
        secret: str,
        *,
        pharmacist_ttl_minutes: int = 15,
        service_ttl_minutes: int = 60,
    ) -> None:
        self.secret = secret
        self.pharmacist_ttl_minutes = pharmacist_ttl_minutes
        self.service_ttl_minutes = service_ttl_minutes
        self._dev_users = {"pharmacist": ("pharmacist", "pharmacist")}

    def authenticate_pharmacist(self, username: str, password: str) -> TokenResponse | None:
        """Check dev credentials and return a pharmacist JWT if valid."""
        expected = self._dev_users.get(username)
        if expected is None or expected[1] != password:
            return None
        return self.create_pharmacist_token(pharmacist_id=username)

    def create_pharmacist_token(self, pharmacist_id: str) -> TokenResponse:
        """Issue a JWT with role pharmacist for the given pharmacist id."""
        expires = datetime.now(timezone.utc) + timedelta(minutes=self.pharmacist_ttl_minutes)
        payload = {
            "sub": pharmacist_id,
            "role": "pharmacist",
            "exp": expires,
        }
        token = jwt.encode(payload, self.secret, algorithm="HS256")
        return TokenResponse(access_token=token, expires_in=self.pharmacist_ttl_minutes * 60)

    def create_service_token(self, service_name: str) -> str:
        """Issue a JWT for internal service-to-service calls."""
        expires = datetime.now(timezone.utc) + timedelta(minutes=self.service_ttl_minutes)
        payload = {"sub": service_name, "role": "service", "exp": expires}
        return jwt.encode(payload, self.secret, algorithm="HS256")

    def decode_token(self, token: str) -> dict[str, Any]:
        """Validate signature and expiry; raise HTTP 401 if invalid."""
        try:
            return jwt.decode(token, self.secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "INVALID_TOKEN",
                    "error_category": "NON_RETRYABLE",
                    "message": "Invalid or expired token",
                },
            ) from exc

    async def require_pharmacist(self, request: Request) -> str:
        """FastAPI dependency: require Bearer token with pharmacist role."""
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error_code": "MISSING_TOKEN", "message": "Bearer token required"},
            )
        claims = self.decode_token(auth_header[7:])
        if claims.get("role") != "pharmacist":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error_code": "FORBIDDEN", "message": "Pharmacist role required"},
            )
        return str(claims["sub"])

    async def require_service_or_pharmacist(self, request: Request) -> str:
        """FastAPI dependency: accept service JWT or pharmacist JWT."""
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            claims = self.decode_token(auth_header[7:])
            role = claims.get("role")
            if role in ("pharmacist", "service"):
                return str(claims["sub"])
        api_key = request.headers.get("X-API-Key")
        if api_key:
            return f"api_key:{api_key[:8]}"
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "UNAUTHORIZED", "message": "Authentication required"},
        )
