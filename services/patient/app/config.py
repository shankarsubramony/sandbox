"""Patient Service — Phase 3 (port 8004).

Finds or creates patient profiles when the pipeline needs to link a prescription
to a person. Matching uses last name + date of birth + sex, with fuzzy first name.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration for the Patient Service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "patient-service"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    provider_api_keys: str = "dev-provider-key"

    @property
    def patients_dir(self) -> Path:
        return self.data_dir / "patients"

    @property
    def api_keys(self) -> set[str]:
        return {key.strip() for key in self.provider_api_keys.split(",") if key.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
