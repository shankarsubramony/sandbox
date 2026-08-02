"""Prior Authorization Service — Phase 5 (port 8006).

Evaluates prior_auth_v1 rules and tracks PA cases. Pending cases auto-approve
after a configurable delay (30 seconds in production, shorter in tests).
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Prior Auth Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "prior-auth-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    rules_dir: Path = Path("config/rules")
    provider_api_keys: str = "dev-provider-key"
    pa_auto_approve_seconds: float = 30.0
    rule_set_id: str = "prior_auth_v1"
    rule_set_version: str = "1.0.0"

    @property
    def prior_auth_dir(self) -> Path:
        return self.data_dir / "prior_auth"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
