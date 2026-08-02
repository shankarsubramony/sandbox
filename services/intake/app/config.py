from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "intake-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    provider_api_keys: str = "dev-provider-key"
    rate_limit_per_minute: int = 60
    folder_poll_interval: float = 1.0
    coordinator_url: str | None = None

    @property
    def prescriptions_dir(self) -> Path:
        return self.data_dir / "prescriptions"

    @property
    def intake_dir(self) -> Path:
        return self.data_dir / "intake"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
