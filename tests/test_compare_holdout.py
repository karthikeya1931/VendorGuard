"""Meter and scoring tests use isolated test doubles, never live Groq."""

import json
from urllib.error import HTTPError
import pytest
from evaluation.compare_holdout import (
    Meter,
    BenchmarkStop,
    percentile95,
    expected_action,
)


PAYLOAD = {
    "messages": [
        {"content": "test"},
        {"content": json.dumps({"type": "pan_document", "fields": ["pan"]})},
    ]
}


def test_meter_records_real_returned_usage_and_retry(tmp_path):
    response = {
        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
        "choices": [{"finish_reason": "stop"}],
    }
    meter = Meter(tmp_path / "requests.jsonl", provider=lambda p, t: response)
    meter.phase, meter.vendor = "unit_test", "independent"
    assert meter(PAYLOAD, 1) == response
    meter(PAYLOAD, 1)
    assert meter.rows[0]["prompt_tokens"] == 100
    assert meter.rows[1]["retry_index"] == 1
    assert meter.rows[0]["estimated_cost_usd"] == pytest.approx(0.0000242)


def test_meter_caps_requests_before_provider(tmp_path):
    meter = Meter(
        tmp_path / "requests.jsonl", provider=lambda p, t: pytest.fail("must not call")
    )
    meter.rows = [{}] * 48
    with pytest.raises(BenchmarkStop, match="48-request"):
        meter(PAYLOAD, 1)


def test_config_failure_stops_without_secret_response_body(tmp_path):
    def provider(p, t):
        raise HTTPError("https://synthetic.example", 401, "private detail", {}, None)

    meter = Meter(tmp_path / "requests.jsonl", provider=provider)
    with pytest.raises(BenchmarkStop, match="configuration"):
        meter(PAYLOAD, 1)
    assert meter.rows[0]["status"] == "http_401"
    assert "private detail" not in (tmp_path / "requests.jsonl").read_text()
    assert meter.rows[0]["prompt_tokens"] is None


def test_latency_and_owner_mapping():
    assert percentile95(list(range(1, 11))) == 10
    assert percentile95([]) is None
    assert expected_action(
        {"resolution_owner": "HUMAN_REVIEWER", "documents_requiring_replacement": []}
    ) == {"owner": "PROCUREMENT_REVIEWER", "replacements": []}
