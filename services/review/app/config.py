"""Pharmacist Review Service — Phase 6 (port 8007).

Manages the review queue where pharmacists approve or reject prescriptions
before shipping. Uses If-Match versioning to prevent stale concurrent updates.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Review Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "review-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    provider_api_keys: str = "dev-provider-key"
    jwt_secret: str = "dev-jwt-secret-change-in-prod"
    coordinator_url: str = "http://localhost:8009"

    @property
    def review_dir(self) -> Path:
        return self.data_dir / "review"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
