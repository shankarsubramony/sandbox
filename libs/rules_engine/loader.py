from __future__ import annotations

import json
from pathlib import Path


def load_rule_set(rules_dir: Path, rule_set_id: str, version: str) -> dict:
    path = rules_dir / rule_set_id / f"v{version}.json"
    if not path.exists():
        raise FileNotFoundError(f"Rule set not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))
