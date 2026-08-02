"""Audit Service — Phase 4 (port 8010).

Maintains an append-only, HMAC-signed audit trail for every prescription.
Other services call POST /v1/audit/log; auditors can verify integrity via GET verify.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Audit Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "audit-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    service_api_keys: str = "dev-service-key"
    audit_signing_key: str = "dev-audit-signing-key-change-in-prod"

    @property
    def audit_dir(self) -> Path:
        return self.data_dir / "audit"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.service_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
