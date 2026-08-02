from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "validation-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    rules_dir: Path = Path("config/rules")
    provider_api_keys: str = "dev-provider-key"
    rule_set_id: str = "prescription_validation_v1"
    rule_set_version: str = "1.0.0"

    @property
    def prescriptions_dir(self) -> Path:
        return self.data_dir / "prescriptions"

    @property
    def validation_dir(self) -> Path:
        return self.data_dir / "validation"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
