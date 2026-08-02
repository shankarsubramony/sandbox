"""Rule set file storage under data/rules/{rule_set_id}/."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any


class RulesRepository:
    """Reads and writes rule set JSON files on disk."""

    def __init__(self, rules_dir: Path) -> None:
        self.rules_dir = rules_dir
        self.rules_dir.mkdir(parents=True, exist_ok=True)

    def _set_dir(self, rule_set_id: str) -> Path:
        return self.rules_dir / rule_set_id

    def list_versions(self, rule_set_id: str) -> list[str]:
        """Return available version filenames for a rule set."""
        directory = self._set_dir(rule_set_id)
        if not directory.exists():
            return []
        return sorted(path.name for path in directory.glob("*.json"))

    def get_rule_set(self, rule_set_id: str, version: str | None = None) -> dict[str, Any] | None:
        """Load a rule set; uses latest version if version is not specified."""
        versions = self.list_versions(rule_set_id)
        if not versions:
            return None
        filename = f"v{version}.json" if version and not version.startswith("v") else (version or versions[-1])
        if not filename.endswith(".json"):
            filename = f"{filename}.json"
        path = self._set_dir(rule_set_id) / filename
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def save_rule_set(self, rule_set_id: str, rule_set: dict[str, Any]) -> dict[str, Any]:
        """Persist a rule set under its version filename."""
        directory = self._set_dir(rule_set_id)
        directory.mkdir(parents=True, exist_ok=True)
        version = rule_set.get("version", "1.0.0")
        filename = f"v{version}.json" if not str(version).startswith("v") else f"{version}.json"
        path = directory / filename
        path.write_text(json.dumps(rule_set, indent=2), encoding="utf-8")
        return rule_set

    def copy_from_config(self, config_dir: Path) -> int:
        """Copy all rule sets from config/rules into data/rules. Returns count copied."""
        if not config_dir.exists():
            return 0
        count = 0
        for set_dir in config_dir.iterdir():
            if not set_dir.is_dir():
                continue
            dest = self._set_dir(set_dir.name)
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(set_dir, dest)
            count += 1
        return count
