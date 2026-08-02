import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[3] / "test_fixtures"
HUMIRA_RX = json.loads((FIXTURES / "humira_rx.json").read_text(encoding="utf-8"))
HUMIRA_PATIENT_REQUEST = {
    "patient": HUMIRA_RX["patient"],
    "insurance": {"payer_id": "ESI", "member_id": "MEM123", "plan_name": "PPO"},
}
