"""Finish warm robustness cohort using the SAME authorization and ledger."""

import json
import os
from pathlib import Path
from time import monotonic
from vendorguard.config import load_local
from vendorguard.semantic import Settings
from vendorguard.parser import TYPES
from evaluation.final_development import Meter, OUT, copy_cache
from evaluation.compare_holdout import process, fixture_companions


def main():
    state = json.loads((OUT / "state.json").read_text())
    if len(state["phases"].get("warm", [])) != 10 or "warm" in state["robustness"]:
        raise ValueError("Primary warm run must be finished; do not replay challenges")
    ledger = json.loads((OUT / "persistent_ledger.json").read_text())
    load_local()
    os.environ.update(
        LLM_ENABLED="true",
        EMAIL_ENABLED="false",
        LLM_MODEL="openai/gpt-oss-20b",
        LLM_REASONING_EFFORT="low",
        LLM_MAX_INPUT_CHARS="8000",
        LLM_MAX_OUTPUT_TOKENS="1800",
        LLM_DOCUMENT_OUTPUT_TOKENS="2400",
        LLM_MAX_CALLS="6",
        LLM_TOTAL_SECONDS="1200",
        LLM_TOTAL_TOKENS="100000",
        LLM_MAX_COST_USD=".35",
        TAX_ANCHOR="gst",
    )
    meter = Meter.__new__(Meter)
    meter.rows = ledger["rows"]
    meter.blocked = ledger["blocked"]
    meter.phase = "warm"
    meter.vendor = ""
    meter.cfg = Settings()
    # Conservatively reserve the entire last token window on process continuation.
    meter.history = [(monotonic(), 8000)]
    meter.halted = any(
        r.get("rate", {}).get("category") == "DAILY_QUOTA"
        or r.get("rate", {}).get("headers", {}).get("x-ratelimit-remaining-requests")
        == "0"
        for r in meter.rows
    )
    challenges = json.loads((OUT / "challenge_inputs.json").read_text())
    companions = fixture_companions()
    root = Path("benchmarks/vendorguard_holdout_dataset")
    state["robustness"]["warm"] = []
    for c in challenges:
        path = OUT / ("warm-" + c["document_id"] + ".db")
        copy_cache(OUT / ("cold-" + c["document_id"] + ".db"), path)
        os.environ["DB_PATH"] = str(path)
        meter.vendor = c["document_id"]
        before = len(meter.blocked)
        pdfs = list(companions)
        pdfs[TYPES.index(c["slot"])] = (root / c["path"]).read_bytes()
        contact = dict(
            contact_person="Synthetic benchmark",
            email="benchmark@synthetic.example",
            phone_number="9000000001",
            product_category="Synthetic services",
            correspondence_address="",
        )
        r = process(c["document_id"], pdfs, contact, meter)
        r["slot"] = c["slot"]
        r["guard_blocks"] = meter.blocked[before:]
        state["robustness"]["warm"].append(r)
        (OUT / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        print("warm", c["document_id"], r["outcome"]["status"], flush=True)


if __name__ == "__main__":
    main()
