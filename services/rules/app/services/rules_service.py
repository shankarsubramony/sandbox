"""Rule set management business logic."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.repositories.rules_repo import RulesRepository


class RulesService:
    """Loads, lists, and updates JSON rule sets on disk."""

    def __init__(self, repository: RulesRepository, config_rules_dir: Path) -> None:
        self.repository = repository
        self.config_rules_dir = config_rules_dir

    def bootstrap_from_config(self) -> int:
        """Copy bundled rule sets from config/rules to data/rules on startup."""
        return self.repository.copy_from_config(self.config_rules_dir)

    def get(self, rule_set_id: str, version: str | None = None) -> dict[str, Any] | None:
        """Retrieve a rule set by id and optional version."""
        return self.repository.get_rule_set(rule_set_id, version)

    def list_versions(self, rule_set_id: str) -> list[str]:
        """List all stored versions for a rule set."""
        return self.repository.list_versions(rule_set_id)

    def update(self, rule_set_id: str, rule_set: dict[str, Any]) -> dict[str, Any]:
        """Save an updated rule set (admin operation)."""
        rule_set["rule_set_id"] = rule_set_id
        return self.repository.save_rule_set(rule_set_id, rule_set)
