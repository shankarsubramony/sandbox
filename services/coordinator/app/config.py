"""Pipeline Coordinator — Phase 7 (port 8009).

Orchestrates the end-to-end prescription pipeline by calling each microservice
in order, checkpointing progress, and pausing for pharmacist review.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Pipeline Coordinator."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "coordinator-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    provider_api_keys: str = "dev-provider-key"
    service_api_keys: str = "dev-service-key"
    services_config: Path = Path("config/services.json")
    pa_wait_timeout_seconds: float = 45.0

    @property
    def workflow_dir(self) -> Path:
        return self.data_dir / "workflow"

    @property
    def prescriptions_dir(self) -> Path:
        return self.data_dir / "prescriptions"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
