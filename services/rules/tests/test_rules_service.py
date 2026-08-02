"""Rules Service tests."""

import pytest


@pytest.fixture
def rules_service(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.repositories.rules_repo import RulesRepository
    from app.services.rules_service import RulesService

    config_rules = tmp_path / "config" / "rules" / "prescription_validation_v1"
    config_rules.mkdir(parents=True)
    (config_rules / "v1.0.0.json").write_text(
        '{"rule_set_id":"prescription_validation_v1","version":"1.0.0","rules":[]}',
        encoding="utf-8",
    )
    data_dir = tmp_path / "data"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("CONFIG_RULES_DIR", str(tmp_path / "config" / "rules"))
    get_settings.cache_clear()
    service = RulesService(RulesRepository(data_dir / "rules"), tmp_path / "config" / "rules")
    service.bootstrap_from_config()
    yield service
    get_settings.cache_clear()


def test_bootstrap_and_get(rules_service):
    result = rules_service.get("prescription_validation_v1")
    assert result is not None
    assert result["rule_set_id"] == "prescription_validation_v1"
    versions = rules_service.list_versions("prescription_validation_v1")
    assert "v1.0.0.json" in versions
