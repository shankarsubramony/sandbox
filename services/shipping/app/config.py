"""Shipping Service — Phase 6 (port 8008).

Creates shipping labels and hands off orders to CRM using write-ahead outbox
for idempotent, exactly-once semantics.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Shipping Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "shipping-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    provider_api_keys: str = "dev-provider-key"
    crm_base_url: str = "http://localhost:8104"

    @property
    def shipping_dir(self) -> Path:
        return self.data_dir / "shipping"

    @property
    def outbox_dir(self) -> Path:
        return self.data_dir / "outbox" / "shipping"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
