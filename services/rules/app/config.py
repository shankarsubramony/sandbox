"""Rules Engine Service — Phase 4 (port 8002).

Manages JSON rule sets used by validation and prior authorization. Rule files
are copied from config/rules to data/rules on startup and can be updated via API.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Rules Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "rules-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    config_rules_dir: Path = Path("config/rules")
    provider_api_keys: str = "dev-provider-key"

    @property
    def rules_dir(self) -> Path:
        return self.data_dir / "rules"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
