import json
from pathlib import Path

from uuid import UUID

import pytest

from libs.rules_engine.enrichment import (
    dea_format_valid,
    enrich_prescription_context,
    ndc_format_valid,
    npi_luhn_valid,
)
from libs.rules_engine.evaluator import evaluate_condition, evaluate_rule_set
from libs.rules_engine.loader import load_rule_set

RULES_DIR = Path(__file__).resolve().parents[3] / "config" / "rules"
SAMPLES_PATH = RULES_DIR / "sample_prescriptions.json"


@pytest.fixture
def rule_set() -> dict:
    return load_rule_set(RULES_DIR, "prescription_validation_v1", "1.0.0")


def test_npi_luhn_valid():
    assert npi_luhn_valid("1234567893") is True
    assert npi_luhn_valid("1234567890") is False


def test_dea_and_ndc_validators():
    assert dea_format_valid("AB1234567") is True
    assert dea_format_valid("INVALID") is False
    assert ndc_format_valid("0074-3799-02") is True
    assert ndc_format_valid("123") is False


def test_evaluate_condition_and_or():
    context = {"patient": {"first_name": "Jane", "last_name": "Smith"}}
    assert evaluate_condition(
        context,
        {
            "operator": "and",
            "conditions": [
                {"field": "patient.first_name", "operator": "exists"},
                {"field": "patient.last_name", "operator": "exists"},
            ],
        },
    )


def test_sample_prescriptions_expected_outcomes(rule_set):
    samples = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))["samples"]
    for sample in samples:
        context = enrich_prescription_context(sample["prescription"])
        result = evaluate_rule_set(
            prescription_id=UUID("00000000-0000-0000-0000-000000000001"),
            rule_set=rule_set,
            context=context,
        )
        assert result.outcome.value == sample["expected_validation"], sample["label"]
