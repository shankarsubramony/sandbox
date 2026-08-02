"""Eligibility Service — Phase 5 (port 8005).

Fans out coverage checks to mock PBMs, aggregates responses, and stores results.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Eligibility Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "eligibility-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    provider_api_keys: str = "dev-provider-key"
    pbm_base_url: str = "http://localhost:8101"
    pbm_timeout_seconds: float = 5.0

    @property
    def eligibility_dir(self) -> Path:
        return self.data_dir / "eligibility"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
