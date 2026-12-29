"""Independent frozen evaluation. Runtime process never opens ground truth."""

import argparse
import hashlib
import io
import json
import os
import sqlite3
from pathlib import Path
from time import monotonic, perf_counter, sleep
from urllib.error import HTTPError
from vendorguard.config import load_local
from vendorguard.semantic import Settings, groq
from vendorguard import execution
from evaluation.compare_holdout import process
from evaluation.release_evaluation import load_input_package
from evaluation.final_development import copy_cache

OUT = Path("benchmark_results/independent-holdout-decision-5-0")


class Meter:
    def __init__(self):
        self.rows = []
        self.blocked = []
        self.phase = "cold"
        self.vendor = ""
        self.history = []
        self.halted = False
        self.cfg = Settings()
        self.save()

    def save(self):
        count = sum(r["phase"] == "holdout" for r in self.rows)
        ledger = dict(
            rows=self.rows,
            blocked=self.blocked,
            global_used=len(self.rows),
            global_remaining=96 - len(self.rows),
            holdout_used=count,
            holdout_remaining=24 - count,
            development_cold_used=25,
            development_cold_unused=35,
            warm_used=12,
            warm_remaining=0,
            reserved_usd=sum(r["reservation_usd"] for r in self.rows),
            configuration_checks_used=2,
            configuration_checks_remaining=0,
        )
        (OUT / "persistent_ledger.json").write_text(
            json.dumps(ledger, indent=2), encoding="utf-8"
        )

    def __call__(self, payload, timeout):
        body = json.dumps(payload)
        size = len(body.encode())
        cap = payload["max_completion_tokens"]
        reservation = ((size + 256) * 0.17 + cap * 0.36) / 1e6
        source = json.loads(payload["messages"][1]["content"])
        digest = hashlib.sha256(
            json.dumps(source["pages"], sort_keys=True).encode()
        ).hexdigest()
        count = sum(r["phase"] == self.phase for r in self.rows)
        limit = 24 if self.phase == "holdout" else 0
        reason = None
        if self.halted:
            reason = "PROVIDER_STOP"
        elif count >= limit or len(self.rows) >= 96:
            reason = "PHASE_ATTEMPT_BUDGET"
        elif sum(r["reservation_usd"] for r in self.rows) + reservation > 0.35:
            reason = "SPEND_BUDGET"
        elif (
            sum(r["phase"] == self.phase and r["source"] == digest for r in self.rows)
            >= 4
        ):
            reason = "DOCUMENT_ATTEMPT_BUDGET"
        elif size > 16000 or size + cap + 256 > 8000:
            reason = "SINGLE_REQUEST_CONSERVATIVE_TOKEN_LIMIT"
        if reason:
            self.blocked.append(
                dict(phase=self.phase, vendor=self.vendor, reason=reason)
            )
            self.save()
            raise OSError("Evaluation guard blocked transport")
        estimate = size + cap + 256
        while True:
            now = monotonic()
            active = [x for x in self.history if now - x[0] < 60]
            if sum(x[1] for x in active) + estimate <= 8000:
                break
            sleep(min(10, max(0.1, 60 - (now - active[0][0]))))
        cooldown = execution.blocked_for(self.cfg, self)
        if cooldown:
            self.halted = True
            raise OSError("Provider deferred")
        if execution.pace(self.cfg):
            raise OSError("Pacing deferred")
        row = dict(
            index=len(self.rows) + 1,
            phase=self.phase,
            vendor=self.vendor,
            source=digest,
            reservation_usd=reservation,
            status="started",
            usage=None,
        )
        self.rows.append(row)
        self.save()
        (OUT / f"request_{row['index']}.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
        start = perf_counter()
        try:
            response = groq(payload, timeout)
            row.update(
                status="response_received",
                usage=response.get("usage"),
                rate=response.get("_provider_rate_limit"),
                finish=response["choices"][0].get("finish_reason"),
                content=response["choices"][0]["message"].get("content"),
            )
            remaining = (
                (row["rate"] or {})
                .get("headers", {})
                .get("x-ratelimit-remaining-requests")
            )
            if remaining == "0":
                self.halted = True
            return response
        except HTTPError as exc:
            raw = exc.read(8192)
            info = execution.metadata(
                HTTPError(exc.url, exc.code, "", exc.headers, io.BytesIO(raw))
            )
            row.update(status=f"HTTP_{exc.code}", rate=info)
            if info.get("category") == "DAILY_QUOTA":
                self.halted = True
            if (
                info.get("provider_error", {}).get("code") == "json_validate_failed"
                and sum(
                    r.get("rate", {}).get("provider_error", {}).get("code")
                    == "json_validate_failed"
                    for r in self.rows
                )
                >= 2
            ):
                self.halted = True
            raise HTTPError(
                exc.url, exc.code, "", exc.headers, io.BytesIO(raw)
            ) from None
        except OSError:
            row["status"] = "transport_error"
            raise
        finally:
            row["provider_ms"] = (perf_counter() - start) * 1000
            self.history.append(
                (
                    monotonic(),
                    (row["usage"]["prompt_tokens"] + row["usage"]["completion_tokens"])
                    if row.get("usage")
                    else estimate,
                )
            )
            self.save()
            print(
                "API", row["index"], self.phase, self.vendor, row["status"], flush=True
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-live", action="store_true")
    if not parser.parse_args().approved_live:
        parser.error("Approval required")
    if (OUT / "state.json").exists():
        raise ValueError("Refusing to replay evaluation")
    load_local()
    os.environ.update(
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
    frozen = json.loads(
        Path(
            "benchmark_results/release-readiness-offline/production_freeze.json"
        ).read_text()
    )
    assert all(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in frozen.items()
    )
    if not json.loads((OUT / "preflight.json").read_text())["available"]:
        raise ValueError("Model unavailable")
    inputs = load_input_package(Path("tests/fixtures/independent_holdout"))
    os.environ["LLM_ENABLED"] = "true"
    old = json.loads(
        Path(
            "benchmark_results/final-development-decision-5-0/persistent_ledger.json"
        ).read_text()
    )
    meter = Meter.__new__(Meter)
    meter.rows = old["rows"]
    meter.blocked = list(old["blocked"])
    meter.phase = "holdout"
    meter.vendor = ""
    meter.cfg = Settings()
    meter.halted = False
    meter.history = []
    meter.save()
    (OUT / "parent_ledger_sha256.txt").write_text(
        hashlib.sha256(
            Path(
                "benchmark_results/final-development-decision-5-0/persistent_ledger.json"
            ).read_bytes()
        ).hexdigest()
    )
    state = dict(
        phases={},
        reference_date="2026-12-28",
        policy="decision-5.0",
        prompt="semantic-3.3",
        extractor="layout-5.3.schema-7",
    )

    def save():
        (OUT / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")

    for phase in ["deterministic", "cold", "warm"]:
        path = OUT / (phase + ".db")
        if phase == "warm":
            copy_cache(OUT / "cold.db", path)
        os.environ.update(
            DB_PATH=str(path),
            LLM_ENABLED="false" if phase == "deterministic" else "true",
            LLM_MAX_CALLS="0" if phase == "deterministic" else "6",
        )
        meter.phase = "holdout" if phase == "cold" else "holdout_warm_no_inference"
        client = None if phase == "deterministic" else meter
        state["phases"][phase] = []
        save()
        for v in inputs:
            meter.vendor = v["vendor_id"]
            before = len(meter.blocked)
            r = process(v["vendor_id"], v["pdfs"], v["contact"], client)
            r["guard_blocks"] = meter.blocked[before:]
            with sqlite3.connect(path) as db:
                r["snapshot"] = json.loads(
                    db.execute(
                        "SELECT snapshot FROM runs WHERE run_id=?",
                        (r["outcome"]["run_id"],),
                    ).fetchone()[0]
                )
            state["phases"][phase].append(r)
            save()
            print(phase, v["vendor_id"], r["outcome"]["status"], flush=True)
    assert all(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in frozen.items()
    )
    state["freeze_verified_after"] = True
    save()


if __name__ == "__main__":
    main()
