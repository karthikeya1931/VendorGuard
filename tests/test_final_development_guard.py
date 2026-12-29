import json
import pytest
from vendorguard.semantic import Settings
from evaluation import final_development as bench


@pytest.mark.parametrize(
    "phase,cold,warm,spent,reason",
    [
        ("cold", 60, 0, 0, "PHASE_ATTEMPT_BUDGET"),
        ("warm", 60, 12, 0, "PHASE_ATTEMPT_BUDGET"),
        ("cold", 1, 0, 0.35, "SPEND_BUDGET"),
    ],
)
def test_authorization_blocks_before_transport(
    tmp_path, monkeypatch, phase, cold, warm, spent, reason
):
    monkeypatch.setattr(bench, "OUT", tmp_path)
    monkeypatch.setattr(
        bench, "groq", lambda *_: pytest.fail("Transport must not execute")
    )
    meter = bench.Meter.__new__(bench.Meter)
    meter.rows = [
        dict(phase="cold", reservation_usd=spent if i == 0 else 0, source=str(i))
        for i in range(cold)
    ] + [dict(phase="warm", reservation_usd=0, source=str(i)) for i in range(warm)]
    meter.blocked = []
    meter.phase = phase
    meter.vendor = "Synthetic"
    meter.history = []
    meter.halted = False
    meter.cfg = Settings()
    payload = dict(
        model="openai/gpt-oss-20b",
        max_completion_tokens=1800,
        messages=[
            {},
            dict(content=json.dumps(dict(pages={"1": "Synthetic readable text"}))),
        ],
    )
    with pytest.raises(OSError):
        meter(payload, 1)
    ledger = json.loads((tmp_path / "persistent_ledger.json").read_text())
    assert ledger["blocked"][-1]["reason"] == reason
    assert ledger["holdout_reserved"] == 24
    assert ledger["global_remaining"] == 96 - cold - warm
